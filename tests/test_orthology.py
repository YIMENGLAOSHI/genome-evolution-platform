import pytest

from genome_evolution.models.orthology import orthology_relation_warning


def test_relation_scope():
    assert "provenance" in orthology_relation_warning("one_to_one_ortholog")
    with pytest.raises(ValueError):
        orthology_relation_warning("same_name_means_same_gene")
