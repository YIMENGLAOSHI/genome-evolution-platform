import pytest

from genome_evolution.ingestion.ncbi_taxonomy import iter_taxonomy_search


def test_ncbi_taxonomy_query_requires_term():
    with pytest.raises(ValueError, match="term"):
        list(iter_taxonomy_search("  "))


def test_ncbi_taxonomy_query_guards_page_and_batch_sizes():
    with pytest.raises(ValueError, match="page_size"):
        list(iter_taxonomy_search("bacteria", page_size=10001))
    with pytest.raises(ValueError, match="batch_size"):
        list(iter_taxonomy_search("bacteria", batch_size=501))


def test_ncbi_taxonomy_query_rejects_nonpositive_limit():
    with pytest.raises(ValueError, match="max_records"):
        list(iter_taxonomy_search("bacteria", max_records=0))
