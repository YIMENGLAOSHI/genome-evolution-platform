#!/usr/bin/env python3
"""Phase 4（方向①第一步）：~100 个癌症驱动基因的跨物种可追踪性面板。

输入：`config/driver_panel_100.csv`（基因符号 + 类别）
上游：UniProt REST（符号 → reviewed 人源 accession）、OMA browser API（预计算直系同源）
输出：`results/phase4_driver_trackability/`

    uniprot_map.json                 符号 → accession（含解析失败）
    oma_compact_<acc>.json           每个基因的紧凑同源记录（物种、rel_type、group、score）
    trackability.csv                 每基因汇总（可被 recompute_trackability.py 独立复算）
    presence_absence_panel.json      9 个模式物种 × 基因 的存在矩阵
    not_fetched.csv                  未解析/上游无数据的基因（明确标注，不猜）
    harvest_manifest.json            运行参数、端点、每基因 SHA-256

网络不可用或 OMA 返回空时，脚本**不编造数据**：该基因写入 not_fetched.csv 并在 manifest 记
`network_available=false`。已存在的 compact 文件默认复用（--resume 语义），便于断点续抓。

用法：
    python3 scripts/fetch_driver_panel.py                # 增量抓取（跳过已存在）
    python3 scripts/fetch_driver_panel.py --refresh      # 重抓全部
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import pathlib
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "phase4_driver_trackability"
PANEL = ROOT / "config" / "driver_panel_100.csv"

MODEL_SPECIES = {
    9606: "Homo sapiens",
    10090: "Mus musculus",
    10116: "Rattus norvegicus",
    7955: "Danio rerio",
    8364: "Xenopus tropicalis",
    7227: "Drosophila melanogaster",
    6239: "Caenorhabditis elegans",
    559292: "Saccharomyces cerevisiae",
    3702: "Arabidopsis thaliana",
}

UA = {"User-Agent": "genome-evolution-platform/0.2.1 (research; contact: repo owner)"}


def get_json(url: str, *, retries: int = 3, timeout: int = 30):
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(url)
        for k, v in UA.items():
            req.add_header(k, v)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read()), resp.status
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None, 404
            last = e
        except (urllib.error.URLError, TimeoutError) as e:  # 网络抖动
            last = e
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"GET failed: {url}: {last}")


def resolve_uniprot(symbol: str) -> tuple[str | None, str]:
    query = f"gene_exact:{symbol} AND organism_id:9606 AND reviewed:true"
    url = "https://rest.uniprot.org/uniprotkb/search?" + urllib.parse.urlencode(
        {"query": query, "fields": "accession", "size": 5, "format": "json"}
    )
    data, status = get_json(url)
    if not data:
        return None, f"uniprot_http_{status}"
    results = data.get("results") or []
    if not results:
        return None, "uniprot_no_reviewed_entry"
    return results[0]["primaryAccession"], "resolved"


def fetch_oma(acc: str) -> tuple[list[dict] | None, str]:
    data, status = get_json(f"https://omabrowser.org/api/protein/{acc}/orthologs/")
    if data is None:
        return None, f"oma_http_{status}"
    if not isinstance(data, list) or not data:
        return None, "oma_empty"
    compact = []
    for row in data:
        sp = row.get("species") or {}
        compact.append(
            {
                "taxon_id": sp.get("taxon_id"),
                "scientific_name": sp.get("species"),
                "oma_code": sp.get("oma_code"),
                "rel_type": row.get("rel_type"),
                "oma_group_id": row.get("oma_group"),
                "oma_hog_id": row.get("oma_hog"),
                "score": row.get("score"),
                "distance": row.get("distance"),
                "canonical_accession": (row.get("canonicalid") or row.get("entry_nr")),
            }
        )
    return compact, "ok"


def summarize(symbol: str, acc: str, rows: list[dict]) -> dict:
    species = {r["taxon_id"] for r in rows if r.get("taxon_id")}
    groups = {r["oma_group_id"] for r in rows if r.get("oma_group_id")}
    rel = {}
    for r in rows:
        key = r.get("rel_type") or "unknown"
        rel[key] = rel.get(key, 0) + 1
    model_hits = {tid: any(r.get("taxon_id") == tid for r in rows) for tid in MODEL_SPECIES}
    return {
        "gene": symbol,
        "uniprot": acc,
        "has_oma_data": True,
        "oma_group_ids": ";".join(str(g) for g in sorted(groups)),
        "n_ortholog_records": len(rows),
        "n_species": len(species),
        "n_model_species_hit": sum(model_hits.values()),
        "rel_type_counts": ";".join(f"{k}={v}" for k, v in sorted(rel.items())),
        "model_species_hits": ";".join(str(t) for t, hit in model_hits.items() if hit),
        "trackable": "yes" if species else "no",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--sleep", type=float, default=0.25)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    panel = list(csv.DictReader(PANEL.open(encoding="utf-8")))
    map_path = OUT / "uniprot_map.json"
    uni = json.loads(map_path.read_text(encoding="utf-8")) if map_path.exists() else {}

    rows: list[dict] = []
    failed: list[dict] = []

    def one(entry: dict) -> dict:
        """单基因：解析 accession + 抓 OMA（线程内执行，文件互不重叠）。"""
        symbol = entry["gene_symbol"]
        cached = uni.get(symbol)
        if cached and cached.get("status") == "resolved":
            acc, status = cached["accession"], "resolved"
        else:
            acc, status = resolve_uniprot(symbol)
            uni[symbol] = {"accession": acc, "status": status}
        if not acc:
            return {"ok": False, "symbol": symbol, "reason": status}
        compact_path = OUT / f"oma_compact_{acc}.json"
        if compact_path.exists() and not args.refresh:
            compact = json.loads(compact_path.read_text(encoding="utf-8"))["orthologs"]
            status = "cached"
        else:
            compact, status = fetch_oma(acc)
            if compact:
                payload = {
                    "gene": symbol,
                    "uniprot": acc,
                    "retrieved_at": datetime.now(timezone.utc).isoformat(),
                    "source": f"https://omabrowser.org/api/protein/{acc}/orthologs/",
                    "orthologs": compact,
                }
                compact_path.write_text(
                    json.dumps(payload, ensure_ascii=False, indent=1),
                    encoding="utf-8",
                    newline="\n",
                )
                time.sleep(args.sleep)
        if not compact:
            return {"ok": False, "symbol": symbol, "reason": status}
        out = summarize(symbol, acc, compact)
        out["category"] = entry["category"]
        return {"ok": True, "row": out, "network": status != "network_error"}

    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for res in ex.map(one, panel):
            results.append(res)

    network_ok = True
    for res in results:
        if res["ok"]:
            rows.append(res["row"])
        else:
            failed.append({"gene": res["symbol"], "reason": res["reason"]})
            if str(res["reason"]).startswith("network"):
                network_ok = False

    map_path.write_text(
        json.dumps(uni, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"
    )

    with (OUT / "trackability.csv").open("w", encoding="utf-8", newline="") as fh:
        fields = [
            "gene",
            "category",
            "uniprot",
            "has_oma_data",
            "oma_group_ids",
            "n_ortholog_records",
            "n_species",
            "n_model_species_hit",
            "rel_type_counts",
            "model_species_hits",
            "trackable",
        ]
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: r["gene"]))

    with (OUT / "not_fetched.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["gene", "reason"])
        w.writeheader()
        w.writerows(sorted(failed, key=lambda r: r["gene"]))

    presence = {
        str(tid): {"scientific_name": name, "genes": {}} for tid, name in MODEL_SPECIES.items()
    }
    for r in rows:
        hits = set(r["model_species_hits"].split(";")) if r["model_species_hits"] else set()
        for tid in MODEL_SPECIES:
            presence[str(tid)]["genes"][r["gene"]] = str(tid) in hits
    (OUT / "presence_absence_panel.json").write_text(
        json.dumps(
            {"model_species": list(MODEL_SPECIES), "matrix": presence}, ensure_ascii=False, indent=1
        ),
        encoding="utf-8",
        newline="\n",
    )

    sha = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(OUT.glob("oma_compact_*.json"))
    }
    manifest = {
        "run_type": "phase4_driver_panel_trackability",
        "panel_file": "config/driver_panel_100.csv",
        "panel_size": len(panel),
        "fetched_genes": len(rows),
        "not_fetched_genes": len(failed),
        "network_available": network_ok,
        "source_endpoints": [
            "https://rest.uniprot.org/uniprotkb/search",
            "https://omabrowser.org/api/protein/{acc}/orthologs/",
        ],
        "model_species": MODEL_SPECIES,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "python_version": ".".join(map(str, __import__("sys").version_info[:3])),
        "sha256_per_gene_file": sha,
        "coverage_note": (
            "OMA 预计算同源只覆盖 OMA 已建组的家族；未建组（如 KRAS/BRAF）"
            "记 not_fetched/oma_empty，不代表基因不可跨物种研究。"
        ),
    }
    (OUT / "harvest_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"
    )
    print(f"panel={len(panel)} fetched={len(rows)} failed={len(failed)} network={network_ok}")
    return 0 if rows else 1


if __name__ == "__main__":
    raise SystemExit(main())
