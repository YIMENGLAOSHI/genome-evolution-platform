#!/usr/bin/env python3
"""Normalize live metadata pilot records into JSONL and a SQLite registry."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "live_harvest_2026-12-17"
OUT = ROOT / "data" / "normalized_live_harvest_2026-12-17"
DB = ROOT / "data" / "registry_seed" / "live_harvest.sqlite"
sys.path.insert(0, str(ROOT / "src"))
from genome_evolution.registry.sqlite_store import SQLiteRegistryStore  # noqa: E402


def jsonl(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in rows),
        encoding="utf-8",
        newline="\n",
    )


def main():
    taxa = jsonl(BASE / "ncbi_taxonomy" / "taxa_seed.jsonl")
    assembly_seed = jsonl(BASE / "ncbi_datasets" / "assembly_seed.jsonl")
    gene_metadata = jsonl(BASE / "ncbi_gene" / "gene_metadata_seed.jsonl")
    with (BASE / "uniprotkb" / "ecoli_reviewed_metadata_20.tsv").open(
        encoding="utf-8", newline=""
    ) as fh:
        protein_rows = list(csv.DictReader(fh, delimiter="\t"))
    assemblies = []
    for x in assembly_seed:
        canonical = x.get("paired_refseq") or x.get("accession")
        version = canonical.rsplit(".", 1)[-1] if "." in canonical else "unknown"
        lvl = {
            "Complete Genome": "complete_genome",
            "Chromosome": "chromosome",
            "Scaffold": "scaffold",
            "Contig": "contig",
        }.get(x.get("assembly_level"), "unknown")
        assemblies.append(
            {
                "record_id": f"NCBI_ASSEMBLY:{canonical}",
                "record_type": "assembly",
                "taxon_id": str(x["organism_taxon_id"]),
                "assembly_accession": canonical,
                "assembly_version": version,
                "assembly_level": lvl,
                "source_accession": x["accession"],
                "paired_accession": x.get("paired_refseq") or x.get("paired_genbank"),
                "genbank_accession": x.get("accession")
                if x.get("accession", "").startswith("GCA_")
                else None,
                "assembly_name": x.get("assembly_name"),
                "is_reference": x.get("refseq_category") == "reference genome",
                "source_uri": f"https://www.ncbi.nlm.nih.gov/datasets/genome/{canonical}/",
                "source_version": "NCBI Datasets v2 live capture 2026-12-17",
                "sequence_length_bp": x.get("total_length_bp"),
                "ungapped_length_bp": x.get("ungapped_length_bp"),
                "gc_percent": x.get("gc_percent"),
                "gene_count_total": x.get("gene_count_total"),
                "protein_coding_genes": x.get("protein_coding_genes"),
                "checkm_completeness": x.get("checkm_completeness"),
                "checkm_contamination": x.get("checkm_contamination"),
                "biosample": x.get("biosample"),
                "bioproject": x.get("bioproject"),
                "query_taxon_id": x.get("query_taxon_id"),
                "api_total_count": x.get("total_count"),
                "api_total_count_semantics": x.get("total_count_semantics"),
                "retrieved_at": "2026-12-17T00:00:00Z",
                "metadata_only": True,
            }
        )
    proteins = []
    for r in protein_rows:
        acc = r["accession"]
        proteins.append(
            {
                "record_id": f"UniProtKB:{acc}",
                "record_type": "protein_metadata_observation",
                "protein_namespace": "UniProtKB",
                "protein_id": acc,
                "uniprot_accession": acc,
                "entry_name": r["entry_name"] or None,
                "protein_name": r["protein_name"],
                "organism_taxon_id": r["organism_id"],
                "gene_primary": r["gene_primary"] or None,
                "length": int(r["length"]),
                "reviewed": r["reviewed"].lower() == "reviewed",
                "source_uri": f"https://www.uniprot.org/uniprotkb/{acc}/entry",
                "source_version": "UniProtKB REST API live capture 2026-12-17",
            }
        )
    OUT.mkdir(parents=True, exist_ok=True)
    write_jsonl(OUT / "taxa.jsonl", taxa)
    write_jsonl(OUT / "assemblies.jsonl", assemblies)
    write_jsonl(OUT / "protein_metadata.jsonl", proteins)
    write_jsonl(OUT / "gene_metadata.jsonl", gene_metadata)
    store = SQLiteRegistryStore(DB)
    inserted = {"taxa": 0, "assemblies": 0, "protein_metadata": 0, "gene_metadata": 0}
    for coll, rs in [
        ("taxa", taxa),
        ("assemblies", assemblies),
        ("protein_metadata", proteins),
        ("gene_metadata", gene_metadata),
    ]:
        for r in rs:
            inserted[coll] += int(store.append(coll, r))
    counts = {coll: len(store.read(coll)) for coll in inserted}
    summary = {
        "db_path": DB.relative_to(ROOT).as_posix(),
        "inserted_this_run": inserted,
        "collection_records": counts,
        "total_records": sum(counts.values()),
        "retrieved_at": "2026-12-17",
        "note": "Selected-field public metadata only; no sequence data or clinical data. Import is "
        "idempotent; inserted_this_run may be zero on a repeat run.",
    }
    (OUT / "import_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
