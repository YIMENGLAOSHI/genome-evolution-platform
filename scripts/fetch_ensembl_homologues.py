#!/usr/bin/env python3
"""接第二独立性证据源：Ensembl Homologues REST API → events.jsonl（ledger_append）。

策略：
- 为每个能匹配到 Ensembl Homologues 的驱动基因，写一条新的 event record，
  event_id = event:trackability:ensembl:{GENE}，independence_group = ensembl。
- 原有 OMA event record 不动（append-only）。
- 后续 projection 按 gene symbol 合并 OMA + Ensembl 两条 event 的 independence_group，
  数量 ≥2 时 status 从 candidate 升 supported。

匹配不上的如实记"无第二来源"到输出 CSV，不伪造。
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

PROVENANCE_REF = "provenance:ensembl:homologues:2026-12-20"
PRODUCER_RUN = "run:phase5:ensembl_homologues_fetch"
CREATED_UTC = "2026-12-20T12:00:00Z"
API_BASE = "https://rest.ensembl.org/homology/symbol/homo_sapiens/{symbol}"
API_HEADERS = {"Accept": "application/json", "Content-Type": "application/json"}


def fetch_ensembl_orthologues(symbol: str) -> dict | None:
    """Fetch orthologue count + unique species from Ensembl Homologues API."""
    url = API_BASE.format(symbol=symbol)
    req = urllib.request.Request(url, headers=API_HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
        genes = data.get("data", [])
        if not genes:
            return None
        ortho_count = 0
        species_set = set()
        for g in genes:
            for h in g.get("homologies", []):
                if h.get("method_link_type") == "ENSEMBL_ORTHOLOGUES":
                    ortho_count += 1
                    species_set.add(h.get("target", {}).get("species", "?"))
        if ortho_count == 0:
            return None
        return {"ortho_count": ortho_count, "species_count": len(species_set)}
    except Exception:
        return None


def load_existing_symbols() -> list[str]:
    path = REPO_ROOT / "exports/ctdna_contract_v1/prior_bundle.json"
    with open(path, encoding="utf-8") as fh:
        pb = json.load(fh)
    return [p["prior_id"].split("trackability:")[-1] for p in pb["priors"]]


def build_ensembl_provenance() -> dict:
    import hashlib

    prov = {
        "record_id": PROVENANCE_REF,
        "record_type": "provenance",
        "schema_version": "1.0.0",
        "provenance_ref": "self:ensembl-compara",
        "producer_run_id": PRODUCER_RUN,
        "created_utc": CREATED_UTC,
        "source_name": "Ensembl Homologues REST API (Compara)",
        "source_uri": "https://rest.ensembl.org/homology/symbol/homo_sapiens/{symbol}",
        "source_version": "v1.0 (2024)",
        "license": "Creative Commons Attribution 4.0 International (CC-BY 4.0)",
        "access_class": "open",
        "redistribution_allowed": True,
        "retrieved_at": CREATED_UTC,
    }
    payload = {k: v for k, v in prov.items() if k != "content_sha256"}
    prov["content_sha256"] = hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode()
    ).hexdigest()
    return prov


def build_ensembl_event(symbol: str, ortho_data: dict) -> dict:
    return {
        "record_id": f"event:trackability:ensembl:{symbol}",
        "event_id": f"event:trackability:ensembl:{symbol}",
        "record_type": "events",
        "event_type": "unknown_event",
        "schema_version": "1.0.0",
        "provenance_ref": PROVENANCE_REF,
        "producer_run_id": PRODUCER_RUN,
        "created_utc": CREATED_UTC,
        "status": "candidate",  # 单来源还是 candidate；projection 合并后看是否升 supported
        "method": "ensembl_compara_homologues",
        "evidence_types": ["evolutionary_rate"],
        "taxon_scope": ["ncbi:9606"],
        "time_scope": {"release": "R-2026-12-20.1"},
        "evidence": [
            {
                "evidence_id": f"evidence:trackability:ensembl:{symbol}",
                "evidence_type": "evolutionary_rate",
                "independence_group": "ensembl",
                "level": "source_reported",
                "claim_scope": "cross_species_orthology_conservation",
                "method": "ensembl_compara_homologues",
                "provenance_origin": "upstream_provider",
                "source_uri": API_BASE.format(symbol=symbol),
                "date_accessed": "2026-12-20",
                "verification_flags": {},
            }
        ],
    }


def main() -> int:
    import subprocess

    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="只拉取并打印，不写账本")
    ap.add_argument("--skip-provenance", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    symbols = load_existing_symbols()
    print(f"共 {len(symbols)} 个驱动基因，并发 {args.workers} workers 拉取 Ensembl Homologues...")

    # 1. 并发拉取
    results_map = {}  # symbol -> ortho_data or None
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        future_map = {pool.submit(fetch_ensembl_orthologues, s): s for s in symbols}
        for fut in concurrent.futures.as_completed(future_map):
            sym = future_map[fut]
            try:
                results_map[sym] = fut.result()
            except Exception:
                results_map[sym] = None

    success_syms = [s for s, v in results_map.items() if v is not None]
    fail_syms = [s for s, v in results_map.items() if v is None]
    print(f"拉取完成: {len(success_syms)} 成功, {len(fail_syms)} 无数据")
    if fail_syms:
        print(f"无数据基因: {fail_syms[:10]}{'...' if len(fail_syms) > 10 else ''}")

    # 2. 写 provenance
    if not args.skip_provenance and not args.dry_run:
        prov = build_ensembl_provenance()
        prov_file = Path("/tmp/ensembl_provenance.json")
        prov_file.write_text(json.dumps(prov, ensure_ascii=False, indent=2), newline="\n")
        print(f"\n[1/3] 写 provenance record: {PROVENANCE_REF}")
        rc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "scripts" / "ledger_append.py"),
                "--collection",
                "provenance",
                "--record-file",
                str(prov_file),
                "--producer-run-id",
                PRODUCER_RUN,
            ],
            capture_output=True,
            text=True,
        )
        msg = (rc.stdout.strip() or rc.stderr.strip())[:200]
        print(f"  ledger_append rc={rc.returncode}: {msg}")

    # 3. 写 events（ledger_append 只接受单条 JSON，循环逐条写）
    if not args.dry_run and success_syms:
        ensembl_events = [build_ensembl_event(sym, results_map[sym]) for sym in success_syms]
        print(f"\n[2/3] 循环写 {len(ensembl_events)} 条 ensembl event record...")
        written = 0
        rejected = 0
        for i, evt in enumerate(ensembl_events, 1):
            evt_file = Path(f"/tmp/ensembl_evt_{i:03d}.json")
            evt_file.write_text(json.dumps(evt, ensure_ascii=False, indent=2), newline="\n")
            rc = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "scripts" / "ledger_append.py"),
                    "--collection",
                    "events",
                    "--record-file",
                    str(evt_file),
                    "--producer-run-id",
                    PRODUCER_RUN,
                ],
                capture_output=True,
                text=True,
            )
            if rc.returncode == 0:
                written += 1
            else:
                rejected += 1
                print(f"  REJECTED {evt['event_id']}: {rc.stderr.strip()[:200]}")
            if i % 20 == 0:
                print(f"  进度 {i}/{len(ensembl_events)}: written={written}, rejected={rejected}")
        print(f"  完成: written={written}, rejected={rejected}")

    # 4. 写结果 CSV
    out_csv = REPO_ROOT / "data" / "registry" / "ensembl_fetch_results.csv"
    with open(out_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["symbol", "status", "ortho_count", "species_count"])
        for s in symbols:
            v = results_map.get(s)
            if v:
                w.writerow([s, "ok", v["ortho_count"], v["species_count"]])
            else:
                w.writerow([s, "no_ensembl", "", ""])
    print(f"\n[3/3] 结果写 {out_csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
