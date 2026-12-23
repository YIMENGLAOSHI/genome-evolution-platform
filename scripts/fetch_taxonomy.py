#!/usr/bin/env python3
"""Fetch NCBI Taxonomy metadata only; write an immutable JSONL snapshot + manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from genome_evolution.ingestion.ncbi_taxonomy import iter_taxonomy_search

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("term", help="NCBI Taxonomy search term, e.g. bacteria[Superkingdom]")
p.add_argument("--out", default=None)
p.add_argument("--max-records", type=int, default=1000, help="Use 0 for uncapped/full retrieval")
p.add_argument("--email", default=os.environ.get("NCBI_EMAIL"))
a = p.parse_args()
if a.max_records < 0:
    p.error("--max-records must be >= 0")
slug = re.sub(r"[^A-Za-z0-9_-]+", "_", a.term).strip("_")[:50] or "taxonomy_query"
out = Path(a.out or f"data/raw/taxonomy_{slug}.jsonl")
out.parent.mkdir(parents=True, exist_ok=True)
if out.exists():
    p.error(f"refusing to overwrite existing snapshot: {out}; choose a new path")
limit = None if a.max_records == 0 else a.max_records
api_key = os.environ.get("NCBI_API_KEY")
records = []
for row in iter_taxonomy_search(a.term, email=a.email, api_key=api_key, max_records=limit):
    row["record_id"] = f"NCBI_TAXONOMY:{row['taxon_id']}"
    row["taxon_namespace"] = "NCBI_TAXONOMY"
    row["source_version"] = "live E-utilities response; see retrieval manifest"
    records.append(row)
with out.open("x", encoding="utf-8") as f:
    for row in records:
        f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
digest = hashlib.sha256(out.read_bytes()).hexdigest()
manifest = {
    "query": a.term,
    "retrieved_at": datetime.now(timezone.utc).isoformat(),
    "record_count": len(records),
    "max_records": limit,
    "source": "NCBI Taxonomy E-utilities",
    "access_class": "open",
    "license": "verify_source_terms_before_redistribution",
    "content_sha256": digest,
    "output": str(out),
}
man = out.with_suffix(out.suffix + ".manifest.json")
man.write_text(
    json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
)
print(json.dumps(manifest, ensure_ascii=False))
