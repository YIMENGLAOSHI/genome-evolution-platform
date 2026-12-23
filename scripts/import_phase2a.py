#!/usr/bin/env python3
"""Import Phase 2a OMA orthology panel into SQLite registry (幂等).

输入: scripts/fetch_oma_orthology.py 的输出目录（默认 results/phase2a_oma_anchors/）
后端: genome-evolution-platform SQLiteRegistryStore（与 import_live_harvest / import_p53_panel
相同）
幂等策略: record_id 唯一；相同 record_id + 相同 payload → no-op；不同 payload → raise
契约层: 内部标准名 = fetch_oma_orthology.py 里 REQUIRED_NORMALIZED 常量。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from genome_evolution.registry.sqlite_store import SQLiteRegistryStore  # noqa: E402


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--phase2a-dir", default=str(ROOT / "data" / "p53_panel_2026-12-17_phase2a"))
    ap.add_argument("--db", default=str(ROOT / "data" / "registry_seed" / "phase2a_oma.sqlite"))
    a = ap.parse_args()

    ph2a = Path(a.phase2a_dir)
    db = Path(a.db)

    norm_path = ph2a / "orthologs_normalized.jsonl"
    manifest_path = ph2a / "harvest_manifest.json"
    if not norm_path.exists() or not manifest_path.exists():
        print(f"ERROR: missing files in {ph2a}", file=sys.stderr)
        return 2

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    norm = [
        json.loads(line)
        for line in norm_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    store = SQLiteRegistryStore(db)
    inserted = 0
    for r in norm:
        inserted += int(store.append("phase2a_oma_orthologs", r))

    # 另外把 presence-absence matrix 作为一个 collection 存进去
    # （record_id = PANEL:{anchor_accession}）
    pa = json.loads((ph2a / "presence_absence_matrix.json").read_text(encoding="utf-8"))
    pa_record = {
        "record_id": f"PANEL:{manifest['anchor_accession']}",
        "record_type": "presence_absence_matrix",
        "anchor_accession": manifest["anchor_accession"],
        "anchor_taxon_id": 9606,
        "source_resource": manifest["source_resource"],
        "matrix": pa,
        "confidence_distribution": manifest["records"]["orthology_confidence_distribution"],
        "phase1_target_coverage": manifest["records"]["phase1_target_coverage"],
        "retrieved_at": manifest["retrieved_at"],
        "response_sha256": manifest["response_sha256"],
    }
    pa_inserted = int(store.append("phase2a_presence_absence", pa_record))

    n_orth = len(store.read("phase2a_oma_orthologs"))
    n_pa = len(store.read("phase2a_presence_absence"))

    summary = {
        "run_id": f"importrun:phase2a_{datetime.now(timezone.utc).isoformat()}",
        "run_type": "idempotent_sqlite_import",
        "db_path": Path(db).as_posix(),
        "source_phase2a_dir": str(ph2a),
        "source_manifest_sha256": sha256_file(manifest_path),
        "source_retrieved_at": manifest.get("retrieved_at"),
        "anchor_accession": manifest.get("anchor_accession"),
        "inserted_this_run": {
            "phase2a_oma_orthologs": inserted,
            "phase2a_presence_absence": pa_inserted,
        },
        "collection_counts": {
            "phase2a_oma_orthologs": n_orth,
            "phase2a_presence_absence": n_pa,
        },
        "software_version": "genome-evolution-platform 0.2.1 + Phase 2a OMA orthology",
        "note": (
            "Precomputed orthology from OMA browser API. rel_type 1:1 → confident; "
            "1:n/n:1 → multiple_copies; anchor self row distance=0.0 (no OMA score "
            "concept for self); missing species marked NOT_FOUND (not constructed)."
        ),
    }
    (ph2a / "import_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
