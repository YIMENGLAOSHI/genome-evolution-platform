from genome_evolution.models.phenotype import validate_association


def test_causality_requires_experimental_support():
    a = {
        "assertion_id": "x",
        "subject_id": "gene:x",
        "predicate": "causally_affects",
        "object_id": "phenotype:y",
        "taxon_id": "9606",
        "evidence": [],
        "source_uri": "https://example.org",
        "environment": "not_reported",
        "tissue": "not_applicable",
        "developmental_stage": "not_reported",
    }
    assert any("causal claim" in x for x in validate_association(a))
