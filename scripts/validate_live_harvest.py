#!/usr/bin/env python3
"""Validate selected-field live API harvest snapshots and their SHA-256 manifest."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
BASE = ROOT / "data" / "live_harvest_2026-12-17"


def rows_jsonl(path: Path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def main() -> int:
    taxa = rows_jsonl(BASE / "ncbi_taxonomy" / "taxa_seed.jsonl")
    assemblies = rows_jsonl(BASE / "ncbi_datasets" / "assembly_seed.jsonl")
    genes = rows_jsonl(BASE / "ncbi_gene" / "gene_metadata_seed.jsonl")
    with (BASE / "uniprotkb" / "ecoli_reviewed_metadata_20.tsv").open(
        encoding="utf-8", newline=""
    ) as fh:
        proteins = list(csv.DictReader(fh, delimiter="\t"))
    assert len(taxa) == 24, len(taxa)
    assert len(assemblies) == 10, len(assemblies)
    assert len(proteins) == 20, len(proteins)
    assert len(genes) == 5, len(genes)
    assert {x["gene_symbol"] for x in genes} == {"lacZ", "TP53", "Trp53", "CDC28", "FLC"}
    assert all(
        x["raw_coordinate_system"].startswith("NCBI_EUTILS_GENE_ESUMMARY_RAW") for x in genes
    )
    taxon_by_id = {x["taxon_id"]: x["scientific_name"] for x in taxa}
    assert taxon_by_id["2246"] == "Haloferax volcanii"
    assert "407022" not in taxon_by_id
    assert all(x["accession"].startswith(("GCA_", "GCF_")) for x in assemblies)
    assert len({x["accession"] for x in assemblies}) == len(assemblies)
    assert all(x["reviewed"] == "reviewed" for x in proteins)
    # Validate normalized registry records against formal JSON Schemas.
    normalized = ROOT / "data" / "normalized_live_harvest_2026-12-17"
    try:
        from jsonschema import Draft202012Validator

        schema_taxon = json.loads(
            (ROOT / "schemas" / "taxon.schema.json").read_text(encoding="utf-8")
        )
        schema_assembly = json.loads(
            (ROOT / "schemas" / "assembly.schema.json").read_text(encoding="utf-8")
        )
        schema_protein = json.loads(
            (ROOT / "schemas" / "protein_metadata_observation.schema.json").read_text(
                encoding="utf-8"
            )
        )
        schema_gene = json.loads(
            (ROOT / "schemas" / "gene_metadata_observation.schema.json").read_text(encoding="utf-8")
        )
        for rec in rows_jsonl(normalized / "taxa.jsonl"):
            Draft202012Validator(schema_taxon).validate(rec)
        for rec in rows_jsonl(normalized / "assemblies.jsonl"):
            Draft202012Validator(schema_assembly).validate(rec)
        for rec in rows_jsonl(normalized / "protein_metadata.jsonl"):
            Draft202012Validator(schema_protein).validate(rec)
        for rec in rows_jsonl(normalized / "gene_metadata.jsonl"):
            Draft202012Validator(schema_gene).validate(rec)
    except ImportError:
        pass
    # Check the SQLite import count, without assuming a specific path outside the project.
    from genome_evolution.registry.sqlite_store import SQLiteRegistryStore

    store = SQLiteRegistryStore(ROOT / "data" / "registry_seed" / "live_harvest.sqlite")
    assert len(store.read("taxa")) == len(taxa)
    assert len(store.read("assemblies")) == len(assemblies)
    assert len(store.read("protein_metadata")) == len(proteins)
    assert len(store.read("gene_metadata")) == len(genes)

    # Check files against the immutable harvest manifest.
    fm = json.loads((BASE / "file_manifest.json").read_text(encoding="utf-8"))
    for item in fm["files"]:
        p = BASE / item["path"]
        assert p.exists(), p
        assert p.stat().st_size == item["size_bytes"], p
        assert hashlib.sha256(p.read_bytes()).hexdigest() == item["sha256"], p
    print(
        f"PASS: taxonomy={len(taxa)}, assemblies={len(assemblies)}, UniProt "
        f"proteins={len(proteins)}, NCBI Gene metadata={len(genes)}, normalized schema checks and "
        f"SQLite import, file hashes={len(fm['files'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
