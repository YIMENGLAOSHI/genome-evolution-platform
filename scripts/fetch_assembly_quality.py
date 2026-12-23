#!/usr/bin/env python3
"""Phase 2c: 装配质量 + 注释完整度定量评估。

用 NCBI E-utilities assembly REST（无 datasets CLI，纯 urllib）拉 Phase 面板代表物种的 assembly
metadata：
  - assembly_level (assemblystatus: Complete/Chromosome/Scaffold/Contig)
  - contig_N50 / scaffold_N50
  - coverage (测序深度)
  - contig_count / scaffold_count (从 meta XML 里正则提取)
  - total_length / full-genome-representation

设计：
  - 不对 checkM completeness/contamination 定量（NCBI Assembly 数据库不直接给 checkM 字段；
    走 RefSeq BUSCO 也需要额外 API，当前阶段无法在无 datasets CLI 下拿到——显式记 NOT_VERIFIED）
  - 能定量的就定量，不能的标 NOT_VERIFIED
  - 每个 taxon 单独 JSON 落盘，汇总 JSON 单独落盘

输入：taxon_id 列表（Phase 1 六种 + 近缘代表 + 远缘代表）
输出：
  results/phase2c_assembly_quality/
    assembly_{tid}.json            每个 taxon 的完整 assembly metadata
    assembly_quality_summary.json  汇总 + 分布统计 + 评估结论
    harvest_manifest.json         provenance
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Phase 面板代表物种 + 几个扩展（近缘/远缘）
# 9606 HUMAN 9598 CHIMP 10090 MOUSE 10116 RAT 9031 CHICK 7955 ZEBRAFISH 7227 DROME 8090 LAMPREY
DEFAULT_TIDS = [9606, 9598, 10090, 10116, 9031, 7955, 7227, 8090]


def http_get(url: str, timeout: int = 30) -> tuple[bytes, int]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "genome-evolution-platform/0.2.1 (academic; phase2c)",
            # NCBI E-utilities 建议加 tool/email
            "tool": "genome-evolution-platform",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.status


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def esearch_assembly(tid: int, retmax: int = 20) -> tuple[list[str], str]:
    """Assembly 数据库 esearch，返回 uid 列表 + source_url。"""
    url = (
        f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
        f"?db=assembly&term=txid{tid}%5BAssembly+taxonomy%5D&retmode=json&retmax={retmax}"
    )
    body, status = http_get(url)
    if status != 200:
        raise RuntimeError(f"esearch HTTP {status} for txid={tid}")
    d = json.loads(body)
    return d.get("esearchresult", {}).get("idlist", []), url


def esummary_assembly(uids: list[str]) -> tuple[dict, str]:
    """Assembly 数据库 esummary，uid 可以是逗号分隔。"""
    if not uids:
        return {}, ""
    ids = ",".join(uids)
    url = (
        f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
        f"?db=assembly&id={ids}&retmode=json"
    )
    body, status = http_get(url)
    if status != 200:
        raise RuntimeError(f"esummary HTTP {status} for uids={uids}")
    d = json.loads(body)
    return d.get("result", {}), url


def parse_meta_xml(meta: str) -> dict:
    """从 meta XML 字符串里正则提取 contig/scaffold/total_length。"""
    out = {}
    for stat in [
        "contig_count",
        "scaffold_count",
        "total_length",
        "chromosome_count",
        "contig_l50",
        "scaffold_l50",
    ]:
        m = re.findall(rf'category="{stat}"[^>]*>(\d+)', meta)
        if m:
            out[stat] = int(m[0])
    return out


def pick_best_assembly(summary: dict) -> dict | None:
    """从 esummary 返回的多个 assembly 里选代表：
    priority: Complete/Chromosome > Scaffold > Contig
    + full-genome-representation property > 没有
    + latest 优先
    """
    if not summary:
        return None
    rank = {"Complete": 4, "Chromosome": 3, "Scaffold": 2, "Contig": 1, "Haplotype": 0}
    best = None
    best_score = (-1, -1, -1)
    for uid, asm in summary.items():
        if uid == "uids":
            continue
        status = asm.get("assemblystatus", "") or ""
        prop = asm.get("propertylist") or []
        score = (
            rank.get(status, 0),
            1 if "full-genome-representation" in prop else 0,
            asm.get("contign50", 0) or 0,  # N50 越大越好
        )
        if score > best_score:
            best_score = score
            best = asm
    return best


def extract_metadata(asm: dict) -> dict:
    """从 esummary assembly 对象里提取关键字段。"""
    meta_xml = asm.get("meta") or ""
    parsed = parse_meta_xml(meta_xml)
    coverage_raw = asm.get("coverage")
    try:
        coverage = float(coverage_raw) if coverage_raw else None
    except (ValueError, TypeError):
        coverage = None
    return {
        "assemblyaccession": asm.get("assemblyaccession"),
        "assemblyname": asm.get("assemblyname"),
        "speciesname": asm.get("speciesname"),
        "taxid": asm.get("taxid"),
        "assemblytype": asm.get("assemblytype"),
        "assemblystatus": asm.get("assemblystatus"),
        "assemblylevel": asm.get("assemblystatus"),  # 同义字段
        "contign50": asm.get("contign50"),
        "scaffoldn50": asm.get("scaffoldn50"),
        "coverage": coverage,
        "propertylist": asm.get("propertylist") or [],
        "refseq_category": asm.get("refseq_category"),
        "full_genome_representation": "full-genome-representation"
        in (asm.get("propertylist") or []),
        "contig_count": parsed.get("contig_count"),
        "scaffold_count": parsed.get("scaffold_count"),
        "total_length": parsed.get("total_length"),
        "chromosome_count": parsed.get("chromosome_count"),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", default=str(ROOT / "data" / "assembly_quality_2026-12-17"))
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument(
        "--tids",
        default=None,
        help="Comma-separated NCBI taxon IDs (default: Phase panel 6 + representatives)",
    )
    a = ap.parse_args()

    out = Path(a.out_dir)
    if out.exists() and not a.overwrite:
        print(f"OUT_EXISTS: {out}  (re-run with --overwrite)", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)

    tids = DEFAULT_TIDS if not a.tids else [int(x) for x in a.tids.split(",")]
    retrieved_at = datetime.now(timezone.utc).isoformat()

    per_taxon = {}
    sha256s = {}

    for tid in tids:
        print(f"[E-utilities] txid={tid} ...")
        uids, search_url = esearch_assembly(tid, retmax=20)
        if not uids:
            print(f"  no assembly found for txid={tid}")
            per_taxon[tid] = {"error": "no_assemblies_found", "source_url": search_url}
            continue

        summary, summary_url = esummary_assembly(uids[:5])
        best = pick_best_assembly(summary)

        if best is None:
            print(f"  esummary failed for txid={tid} (uids={uids[:3]})")
            per_taxon[tid] = {
                "error": "esummary_failed",
                "uids": uids,
                "source_urls": [search_url, summary_url],
            }
            continue

        meta = extract_metadata(best)
        # 原始 response 留一份（压缩后）
        raw_path = out / f"assembly_{tid}.json"
        raw_path.write_text(
            json.dumps(
                {
                    "search_url": search_url,
                    "summary_url": summary_url,
                    "best_assembly": best,
                    "all_uids": uids[:5],
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
            newline="\n",
        )
        sha256s[str(tid)] = sha256_bytes(raw_path.read_bytes())

        per_taxon[tid] = meta
        print(
            f"  {meta.get('speciesname', '?')}: {meta.get('assemblystatus')} "
            f"N50={meta.get('scaffoldn50') or meta.get('contign50')} "
            f"coverage={meta.get('coverage')}"
        )

    # --- 汇总统计 ---
    valid = {k: v for k, v in per_taxon.items() if "error" not in v}

    status_dist = Counter(v.get("assemblystatus") for v in valid.values())
    full_rep = sum(1 for v in valid.values() if v.get("full_genome_representation"))
    coverages = [v["coverage"] for v in valid.values() if v.get("coverage") is not None]
    n50s = [v.get("scaffoldn50") or v.get("contign50", 0) for v in valid.values()]
    n50s = [n for n in n50s if n]

    summary_doc = {
        "run_id": f"fetchrun:assembly_quality_phase2c_{retrieved_at}",
        "run_type": "ncbi_eutils_assembly_metadata_harvest",
        "source_resource": "NCBI E-utilities (esearch + esummary, db=assembly)",
        "source_endpoints": [
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
            "?db=assembly&term=txid{tid}[Assembly taxonomy]",
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=assembly&id={uids}",
        ],
        "access_class": "open",
        "retrieved_at": retrieved_at,
        "python_version": sys.version.split()[0],
        "target_taxa": tids,
        "valid_assemblies": len(valid),
        "missing_assemblies": [k for k, v in per_taxon.items() if "error" in v],
        "distribution": {
            "assembly_status": dict(status_dist),
            "full_genome_representation_count": full_rep,
            "coverage": {
                "min": min(coverages) if coverages else None,
                "max": max(coverages) if coverages else None,
                "mean": round(sum(coverages) / len(coverages), 1) if coverages else None,
                "count": len(coverages),
            },
            "scaffold_or_contig_N50": {
                "min": min(n50s) if n50s else None,
                "max": max(n50s) if n50s else None,
                "count": len(n50s),
            },
        },
        "per_taxon_metadata": {str(k): v for k, v in valid.items()},
        "evidence_level_assessment": {
            "assembly_level": {
                "verification": "quantitative",
                "note": "来自 NCBI Assembly 数据库 assemblystatus 字段；通过 E-utilities REST "
                "抓取。字段可能滞后于 RefSeq/GenBank 最新提交。",
            },
            "N50_and_coverage": {
                "verification": "quantitative",
                "note": "contign50/scaffoldn50/coverage 来自 NCBI Assembly esummary "
                "顶层字段；contig_count/scaffold_count/total_length 从 meta XML 里正则提取。",
            },
            "checkM_completeness_contamination": {
                "verification": "not_verified",
                "note": "NCBI Assembly 数据库不直接存 checkM 值；RefSeq BUSCO 也需要 datasets CLI "
                "或 BioSample API。当前沙箱无 datasets CLI，无法定量。",
            },
            "functional_annotation_coverage": {
                "verification": "not_verified",
                "note": "注释完整度（有多少蛋白被 UniProt/Ensembl 覆盖、interpro "
                "注释比例等）需要额外 REST 查询，当前阶段未覆盖。",
            },
        },
    }
    (out / "assembly_quality_summary.json").write_text(
        json.dumps(summary_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    manifest = {
        "run_id": summary_doc["run_id"],
        "retrieved_at": retrieved_at,
        "python_version": sys.version.split()[0],
        "sha256_per_taxon": sha256s,
        "files": {
            "summary": {
                "path": "assembly_quality_summary.json",
                "sha256": sha256_bytes((out / "assembly_quality_summary.json").read_bytes()),
            },
        },
    }
    (out / "harvest_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    print("\n=== Phase 2c 输出摘要 ===")
    print(f"  out_dir: {out}")
    print(f"  taxa queried: {len(tids)}")
    print(f"  valid assemblies: {len(valid)}")
    print(f"  status dist: {dict(status_dist)}")
    print(f"  full-genome-representation: {full_rep}/{len(valid)}")
    if coverages:
        print(f"  coverage range: {min(coverages):.0f}x - {max(coverages):.0f}x")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
