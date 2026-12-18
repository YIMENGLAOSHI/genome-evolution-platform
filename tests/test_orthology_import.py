import pytest

from genome_evolution.models.orthology import parse_orthogroups_tsv


def test_orthofinder_import_maps_gene_ids(tmp_path):
    p = tmp_path / "Orthogroups.tsv"
    p.write_text("Orthogroup\tSpeciesA\tSpeciesB\nOG0001\tgeneA, geneB\tgeneC\n", encoding="utf-8")
    out = parse_orthogroups_tsv(str(p), {"geneA": "g:A", "geneB": "g:B", "geneC": "g:C"})
    assert out[0]["members"] == ["g:A", "g:B", "g:C"]


def test_unmapped_orthofinder_id_fails(tmp_path):
    p = tmp_path / "Orthogroups.tsv"
    p.write_text("Orthogroup\tSpeciesA\nOG0001\tgeneA\n", encoding="utf-8")
    with pytest.raises(ValueError):
        parse_orthogroups_tsv(str(p), {})
