import pytest

from genome_evolution.evidence import validate_evidence, validate_provenance


def test_evidence_independence_required():
    x = {
        "evidence_id": "e1",
        "evidence_type": "gene_tree",
        "source_uri": "https://example.org",
        "method": "iqtree",
        "date_accessed": "2026-12-17",
        "claim_scope": "test",
        "level": "computed",
    }
    with pytest.raises(ValueError):
        validate_evidence(x)


def test_controlled_provenance_not_redistributable():
    x = {
        "record_id": "r1",
        "source_name": "db",
        "source_uri": "https://example.org",
        "source_version": "1",
        "retrieved_at": "2026-12-17T00:00:00Z",
        "content_sha256": "a" * 64,
        "license": "unknown",
        "access_class": "controlled",
    }
    validate_provenance(x)
    assert x["redistribution_allowed"] is False
