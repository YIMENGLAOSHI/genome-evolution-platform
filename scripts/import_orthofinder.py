from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from genome_evolution.models.orthology import parse_orthogroups_tsv

p = argparse.ArgumentParser()
p.add_argument("orthogroups_tsv")
p.add_argument("gene_map_tsv", help="two columns: source_gene_id and gene_instance_id")
p.add_argument("--out", default="data/normalized/orthogroups.jsonl")
a = p.parse_args()
with open(a.gene_map_tsv, encoding="utf-8") as f:
    m = {r["source_gene_id"]: r["gene_instance_id"] for r in csv.DictReader(f, delimiter="\t")}
rows = parse_orthogroups_tsv(a.orthogroups_tsv, m)
out = Path(a.out)
out.parent.mkdir(parents=True, exist_ok=True)
with out.open("w", encoding="utf-8", newline="\n") as f:
    for i, r in enumerate(rows, 1):
        r["record_id"] = f"orthogroup-import:{i:08d}"
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print(
    f"Imported {len(rows)} provider-asserted orthogroups; these are not independently verified "
    "orthology facts."
)
