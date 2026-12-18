import pytest

from genome_evolution.ingestion.taxonomy_crosswalk import normalize_taxon_mapping


def test_taxon_mapping_keeps_namespaces_and_relation():
    r = normalize_taxon_mapping(
        subject_namespace="GTDB",
        subject_taxon_id="s__Escherichia coli",
        object_namespace="NCBI_TAXONOMY",
        object_taxon_id="562",
        relation="close_match",
        provider="GTDB crosswalk",
        provider_release="RS232",
        method="provider mapping",
        source_uri="https://gtdb.ecogenomic.org/",
    )
    assert r["subject_namespace"] == "GTDB"
    assert r["object_namespace"] == "NCBI_TAXONOMY"
    assert r["relation"] == "close_match"


def test_taxon_mapping_does_not_accept_untyped_identity_collapse():
    with pytest.raises(ValueError, match="relation"):
        normalize_taxon_mapping(
            subject_namespace="A",
            subject_taxon_id="1",
            object_namespace="B",
            object_taxon_id="1",
            relation="same",
            provider="p",
            provider_release="1",
            method="m",
            source_uri="https://example.org",
        )
