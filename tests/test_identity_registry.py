import pytest

from genome_evolution.registry import GeneIdentityRegistry, RegistryStore


def test_gene_identity_is_assembly_and_namespace_scoped(tmp_path):
    reg = GeneIdentityRegistry(RegistryStore(tmp_path))
    row = {
        "taxon_id": "9606",
        "assembly_accession": "GCF_000001405.40",
        "source_namespace": "NCBI_GENE",
        "source_gene_id": "672",
        "seqid": "17",
        "start": 43044295,
        "end": 43170245,
        "strand": "-",
    }
    a = reg.append_gene_instance(row)
    b = reg.append_gene_instance({**row, "assembly_accession": "GCF_000001405.41"})
    assert a["record_id"] != b["record_id"]
    assert len(RegistryStore(tmp_path).read("genes")) == 2


def test_gene_family_id_is_provider_release_scoped(tmp_path):
    reg = GeneIdentityRegistry(RegistryStore(tmp_path))
    base = {
        "taxon_id": "9606",
        "assembly_accession": "GCF_000001405.40",
        "source_namespace": "NCBI_GENE",
        "seqid": "1",
        "start": 10,
        "end": 20,
        "strand": "+",
    }
    reg.append_gene_instance({**base, "source_gene_id": "1"})
    reg.append_gene_instance({**base, "source_gene_id": "2"})
    members = [x["record_id"] for x in reg.store.read("genes")]
    a = reg.append_gene_family(
        provider="OMA",
        provider_release="2026-05",
        provider_family_id="HOG:1",
        members=members,
        method="OMA",
        source_uri="https://oma.org",
    )
    b = reg.append_gene_family(
        provider="OMA",
        provider_release="2026-06",
        provider_family_id="HOG:1",
        members=members,
        method="OMA",
        source_uri="https://oma.org",
    )
    assert a["record_id"] != b["record_id"]
    with pytest.raises(ValueError, match="non-empty and unique"):
        reg.append_gene_family(
            provider="OMA",
            provider_release="2026-06",
            provider_family_id="HOG:2",
            members=members + [members[0]],
            method="OMA",
            source_uri="https://oma.org",
        )


def test_gene_family_rejects_unregistered_gene_member(tmp_path):
    reg = GeneIdentityRegistry(RegistryStore(tmp_path))
    with pytest.raises(ValueError, match="unregistered"):
        reg.append_gene_family(
            provider="OMA",
            provider_release="2026-05",
            provider_family_id="HOG:9",
            members=["gene:missing"],
            method="OMA",
            source_uri="https://oma.org",
        )
