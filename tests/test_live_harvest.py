import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "live_harvest_2026-12-17"


def test_live_harvest_counts_and_corrected_taxonomy():
    taxa = [
        json.loads(x)
        for x in (BASE / "ncbi_taxonomy" / "taxa_seed.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    byid = {r["taxon_id"]: r["scientific_name"] for r in taxa}
    assert len(taxa) == 24
    assert byid["2246"] == "Haloferax volcanii"
    assert "407022" not in byid
    assert byid["243232"] == "Methanocaldococcus jannaschii DSM 2661"


def test_live_assembly_metadata_seed():
    rows = [
        json.loads(x)
        for x in (BASE / "ncbi_datasets" / "assembly_seed.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert len(rows) == 10
    assert len({r["accession"] for r in rows}) == 10
    ecoli = next(r for r in rows if r["query_taxon_id"] == "562")
    assert ecoli["organism_taxon_id"] == "511145"  # strain-level taxon from the API
    assert ecoli["total_count_semantics"].startswith("API total_count")


def test_uniprot_metadata_seed():
    with (BASE / "uniprotkb" / "ecoli_reviewed_metadata_20.tsv").open(
        encoding="utf-8", newline=""
    ) as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    assert len(rows) == 20
    assert all(r["reviewed"] == "reviewed" and r["organism_id"] == "562" for r in rows)


def test_live_harvest_import_and_quality_validator():
    import subprocess
    import sys

    cp = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "validate_live_harvest.py")],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert cp.returncode == 0, cp.stdout + "\n" + cp.stderr
    assert "taxonomy=24" in cp.stdout and "assemblies=10" in cp.stdout


def test_ncbi_gene_metadata_seed_is_cross_species_and_not_coordinate_normalized():
    rows = [
        json.loads(x)
        for x in (BASE / "ncbi_gene" / "gene_metadata_seed.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert len(rows) == 5
    assert {r["gene_symbol"] for r in rows} == {"lacZ", "TP53", "Trp53", "CDC28", "FLC"}
    assert len({r["taxon_id"] for r in rows}) == 5
    assert all("NOT normalized" not in r["raw_coordinate_system"] for r in rows)
    assert all("not normalized" in r["raw_coordinate_system"] for r in rows)


def test_gene_metadata_normalizes_to_append_only_registry():
    import subprocess
    import sys

    cp = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "import_live_harvest.py")],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert cp.returncode == 0, cp.stdout + "\n" + cp.stderr
    data = json.loads(
        (ROOT / "data" / "normalized_live_harvest_2026-12-17" / "import_summary.json").read_text(
            encoding="utf-8"
        )
    )
    assert data["total_records"] == 59
    assert len(data["collection_records"]) == 4
