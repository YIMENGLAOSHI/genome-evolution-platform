#!/usr/bin/env python3
"""Create a concise, reproducible quality summary from the live metadata pilot."""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "live_harvest_2026-12-17"
OUT = BASE / "quality"
OUT.mkdir(parents=True, exist_ok=True)
assemblies = [
    json.loads(x)
    for x in (BASE / "ncbi_datasets" / "assembly_seed.jsonl")
    .read_text(encoding="utf-8")
    .splitlines()
    if x.strip()
]
with (BASE / "uniprotkb" / "ecoli_reviewed_metadata_20.tsv").open(
    encoding="utf-8", newline=""
) as fh:
    proteins = list(csv.DictReader(fh, delimiter="\t"))
fields = [
    "organism",
    "query_taxon_id",
    "organism_taxon_id",
    "accession",
    "paired_refseq",
    "assembly_name",
    "assembly_level",
    "total_length_bp",
    "gc_percent",
    "gene_count_total",
    "protein_coding_genes",
    "checkm_completeness",
    "checkm_contamination",
    "biosample",
    "bioproject",
    "total_count",
    "source_uri",
]
with (OUT / "assembly_seed_summary.csv").open("w", encoding="utf-8-sig", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
    w.writeheader()
    w.writerows(assemblies)
counts = {
    "assembly_records": len(assemblies),
    "uniprot_reviewed_metadata_records": len(proteins),
    "taxon_records": sum(
        1 for _ in (BASE / "ncbi_taxonomy" / "taxa_seed.jsonl").open(encoding="utf-8")
    ),
    "assembly_records_with_gene_counts": sum("gene_count_total" in x for x in assemblies),
    "assembly_records_with_checkm": sum("checkm_completeness" in x for x in assemblies),
    "assembly_records_with_biosample": sum("biosample" in x for x in assemblies),
    "sequence_payloads_downloaded": 0,
    "raw_reads_downloaded": 0,
    "controlled_data_downloaded": 0,
}
(OUT / "pilot_audit.json").write_text(
    json.dumps(counts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
)
print(json.dumps(counts, ensure_ascii=False))
