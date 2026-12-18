import pytest

from genome_evolution.ingestion.normalize import normalize_gene_record


def test_normalize_gene_coordinates():
    r = normalize_gene_record(
        {
            "taxon_id": "9606",
            "assembly_accession": "GRCh38",
            "source_namespace": "Ensembl",
            "source_gene_id": "ENSG0001",
            "seqid": "chr1",
            "start": "1",
            "end": "10",
            "strand": "+",
        }
    )
    assert r["start_1based"] == 1 and r["coordinates"] == "1-based-closed"


def test_invalid_coordinates_rejected():
    with pytest.raises(ValueError):
        normalize_gene_record(
            {
                "taxon_id": "9606",
                "assembly_accession": "x",
                "source_namespace": "x",
                "source_gene_id": "x",
                "seqid": "1",
                "start": "0",
                "end": "10",
                "strand": "+",
            }
        )
