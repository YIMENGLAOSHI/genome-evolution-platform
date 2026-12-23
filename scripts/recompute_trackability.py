#!/usr/bin/env python3
"""独立复算 Phase 4 可追踪性汇总（与抓取脚本无共享代码）。

读取 `results/phase4_driver_trackability/R-2026-12-17.1/artifacts/oma_compact_*.json` 原始同源记录，
**重新实现**一遍计数逻辑，再与 `trackability.csv` / `presence_absence_panel.json` 逐格比对。
任何不一致写入 `recompute_diff.json` 并退出码 1。

用法：
    python3 scripts/recompute_trackability.py            # 复算并比对
    python3 scripts/recompute_trackability.py --check    # CI 用（同上，语义更明确）
"""

from __future__ import annotations

import argparse
import csv
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "phase4_driver_trackability" / "R-2026-12-17.1" / "artifacts"

MODEL_SPECIES = [9606, 10090, 10116, 7955, 8364, 7227, 6239, 559292, 3702]


def recompute_one(payload: dict) -> dict:
    orth = payload.get("orthologs") or []
    taxa = sorted({o["taxon_id"] for o in orth if o.get("taxon_id") is not None})
    rel = {}
    for o in orth:
        rel[o.get("rel_type") or "unknown"] = rel.get(o.get("rel_type") or "unknown", 0) + 1
    hits = [t for t in MODEL_SPECIES if t in taxa]
    return {
        "gene": payload["gene"],
        "uniprot": payload["uniprot"],
        "n_ortholog_records": len(orth),
        "n_species": len(taxa),
        "n_model_species_hit": len(hits),
        "model_species_hits": ";".join(str(t) for t in hits),
        "rel_type_counts": ";".join(f"{k}={v}" for k, v in sorted(rel.items())),
        "trackable": "yes" if taxa else "no",
        "taxa": taxa,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    ap.parse_args()

    files = sorted(OUT.glob("oma_compact_*.json"))
    recomputed = {}
    for p in files:
        payload = json.loads(p.read_text(encoding="utf-8"))
        recomputed[payload["gene"]] = recompute_one(payload)

    diffs = []
    with (OUT / "trackability.csv").open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            gene = row["gene"]
            mine = recomputed.get(gene)
            if not mine:
                diffs.append(
                    {"gene": gene, "field": "missing_compact", "expected": "row", "got": None}
                )
                continue
            for field in (
                "uniprot",
                "n_ortholog_records",
                "n_species",
                "n_model_species_hit",
                "model_species_hits",
                "rel_type_counts",
                "trackable",
            ):
                expected = row[field]
                got = str(mine[field])
                if expected != got:
                    diffs.append({"gene": gene, "field": field, "csv": expected, "recomputed": got})

    # 独立重建 presence-absence 矩阵并逐格比对
    matrix_path = OUT / "presence_absence_panel.json"
    matrix = json.loads(matrix_path.read_text(encoding="utf-8"))["matrix"]
    cell_diffs = 0
    for tid, block in matrix.items():
        for gene, value in block["genes"].items():
            mine = recomputed.get(gene)
            expect = bool(mine and int(tid) in set(mine["taxa"]))
            if bool(value) != expect:
                cell_diffs += 1
                diffs.append(
                    {"gene": gene, "field": f"matrix[{tid}]", "csv": value, "recomputed": expect}
                )

    report = {
        "status": "match" if not diffs else "mismatch",
        "genes_compared": len(recomputed),
        "fields_compared": len(recomputed) * 7,
        "matrix_cells_compared": sum(len(b["genes"]) for b in matrix.values()),
        "matrix_cell_diffs": cell_diffs,
        "diffs": diffs,
        "method": "从 oma_compact_*.json 原始记录独立重算（不复用抓取脚本代码）",
    }
    (OUT / "recompute_diff.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"
    )
    print(
        f"{report['status'].upper()}: genes={report['genes_compared']} "
        f"fields={report['fields_compared']} matrix_cells={report['matrix_cells_compared']} "
        f"diffs={len(diffs)}"
    )
    return 0 if not diffs else 1


if __name__ == "__main__":
    sys.exit(main())
