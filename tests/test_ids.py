from genome_evolution.ids import gene_family_id, gene_instance_id


def test_gene_id_is_assembly_scoped():
    a = gene_instance_id("9606", "GCF_1.1", "Ensembl", "ENSG1")
    b = gene_instance_id("9606", "GCF_2.1", "Ensembl", "ENSG1")
    assert a != b


def test_family_provider_release_scoped():
    assert gene_family_id("OMA", "May2026", "HUMAN1") != gene_family_id("OMA", "May2027", "HUMAN1")
