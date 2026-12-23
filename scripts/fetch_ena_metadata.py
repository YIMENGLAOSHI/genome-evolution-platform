#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from genome_evolution.ingestion.ena import search_ena_metadata

p = argparse.ArgumentParser(
    description="Fetch ENA Portal metadata only; does not download FASTQ/FASTA"
)
p.add_argument("result", help="e.g. read_run")
p.add_argument("query", help="ENA query syntax, e.g. tax_tree(9606)")
p.add_argument("--out", required=True)
p.add_argument("--max-records", type=int, default=1000)
a = p.parse_args()
out = Path(a.out)
out.parent.mkdir(parents=True, exist_ok=True)
if out.exists():
    p.error(f"refusing to overwrite {out}")
rows = search_ena_metadata(
    a.result, a.query, max_records=None if a.max_records == 0 else a.max_records
)
with out.open("x", encoding="utf-8") as f:
    for row in rows:
        f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
manifest = {
    "source": "ENA Portal API",
    "result": a.result,
    "query": a.query,
    "retrieved_at": datetime.now(timezone.utc).isoformat(),
    "record_count": len(rows),
    "output": str(out),
    "content_sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
    "access_class": "mixed_by_record",
    "license_note": (
        "Check record-level controlled status and source/license before redistribution."
    ),
}
out.with_suffix(out.suffix + ".manifest.json").write_text(
    json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
)
print(json.dumps(manifest, ensure_ascii=False))
