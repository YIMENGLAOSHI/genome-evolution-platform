from genome_evolution.ingestion.ena import parse_ena_tsv
from genome_evolution.ingestion.uniprot import _link_next, parse_uniprot_tsv


def test_uniprot_tsv_parser_and_next_link():
    rows = parse_uniprot_tsv("Entry\tGene Names (primary)\nP12345\tABC1\n")
    assert rows[0]["Entry"] == "P12345"
    assert (
        _link_next('<https://rest.uniprot.org/uniprotkb/search?cursor=abc>; rel="next"')
        == "https://rest.uniprot.org/uniprotkb/search?cursor=abc"
    )


def test_ena_tsv_parser():
    rows = parse_ena_tsv("run_accession\ttax_id\nERR1\t9606\n")
    assert rows[0] == {"run_accession": "ERR1", "tax_id": "9606"}
