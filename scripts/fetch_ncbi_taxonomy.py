from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from genome_evolution.ingestion.ncbi_taxonomy import taxonomy_search

p = argparse.ArgumentParser(description="NCBI Taxonomy metadata lookup; not a genome downloader")
p.add_argument("term")
p.add_argument("--email")
p.add_argument("--api-key")
p.add_argument("--out", default="data/raw/ncbi_taxonomy.jsonl")
a = p.parse_args()
rows = taxonomy_search(a.term, a.email, a.api_key)
out = Path(a.out)
out.parent.mkdir(parents=True, exist_ok=True)
with out.open("w", encoding="utf-8", newline="\n") as f:
    for row in rows:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
print(json.dumps({"records": len(rows), "output": str(out)}, ensure_ascii=False))
