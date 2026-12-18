import pytest

from genome_evolution.registry import RegistryStore
from genome_evolution.registry.ledger import EventLedger, EvidenceLedger


def _event(status="candidate"):
    return {
        "event_id": "ev1",
        "event_type": "horizontal_gene_transfer",
        "taxon_scope": ["taxonA", "taxonB"],
        "time_scope": {"kind": "unknown"},
        "method": "candidate_screen",
        "status": status,
        "evidence_types": ["sequence_homology"],
        "evidence": [],
    }


def test_candidate_hgt_is_kept_as_candidate_with_warnings(tmp_path):
    s = RegistryStore(tmp_path)
    a = EventLedger(s).append(_event())
    assert not a["valid"]
    assert s.read("events")[0]["status"] == "candidate"


def test_validated_event_is_blocked_without_evidence(tmp_path):
    with pytest.raises(ValueError):
        EventLedger(RegistryStore(tmp_path)).append(_event("validated"))


def test_phenotype_assertions_need_context_and_provenance(tmp_path):
    a = {
        "assertion_id": "a1",
        "subject_id": "gene:x",
        "predicate": "expressed_in",
        "object_id": "tissue:y",
        "taxon_id": "9606",
        "evidence": [
            {
                "evidence_id": "e1",
                "evidence_type": "rna_seq",
                "source_uri": "https://example.org/data",
                "method": "RNA-seq",
                "date_accessed": "2026-12-17",
                "claim_scope": "expression in tissue",
                "level": "source_reported",
                "independence_group": "study_1",
            }
        ],
        "source_uri": "https://example.org",
        "environment": "not_reported",
        "tissue": "liver",
        "developmental_stage": "adult",
    }
    EvidenceLedger(RegistryStore(tmp_path)).append_phenotype_assertion(a)


def test_physical_interaction_requires_direct_assay(tmp_path):
    a = {
        "assertion_id": "ppi1",
        "subject_id": "gene:a",
        "predicate": "physically_interacts_with",
        "object_id": "protein:b",
        "taxon_id": "9606",
        "evidence": [
            {
                "evidence_id": "e1",
                "evidence_type": "expression_correlation",
                "source_uri": "https://example.org/data",
                "method": "correlation",
                "date_accessed": "2026-12-17",
                "claim_scope": "correlation",
                "level": "source_reported",
                "independence_group": "s1",
            }
        ],
        "source_uri": "https://example.org",
        "environment": "not_reported",
        "tissue": "not_applicable",
        "developmental_stage": "not_reported",
    }
    with pytest.raises(ValueError, match="direct interaction assay"):
        EvidenceLedger(RegistryStore(tmp_path)).append_phenotype_assertion(a)


def test_genetic_interaction_needs_epistasis_evidence(tmp_path):
    a = {
        "assertion_id": "gi1",
        "subject_id": "gene:a",
        "predicate": "genetically_interacts_with",
        "object_id": "gene:b",
        "taxon_id": "9606",
        "evidence": [
            {
                "evidence_id": "e1",
                "evidence_type": "coexpression",
                "source_uri": "https://example.org/data",
                "method": "RNA-seq",
                "date_accessed": "2026-12-17",
                "claim_scope": "coexpression",
                "level": "source_reported",
                "independence_group": "s1",
            }
        ],
        "source_uri": "https://example.org",
        "environment": "not_reported",
        "tissue": "not_applicable",
        "developmental_stage": "not_reported",
    }
    with pytest.raises(ValueError, match="epistasis"):
        EvidenceLedger(RegistryStore(tmp_path)).append_phenotype_assertion(a)


def test_causal_phenotype_claim_requires_independent_evidence(tmp_path):
    base = {
        "assertion_id": "causal1",
        "subject_id": "gene:x",
        "predicate": "causally_affects",
        "object_id": "phenotype:y",
        "taxon_id": "9606",
        "evidence": [
            {
                "evidence_id": "e1",
                "evidence_type": "controlled_perturbation",
                "source_uri": "https://example.org/data",
                "method": "CRISPR perturbation",
                "date_accessed": "2026-12-17",
                "claim_scope": "effect",
                "level": "source_reported",
                "independence_group": "study_1",
            }
        ],
        "source_uri": "https://example.org",
        "environment": "not_reported",
        "tissue": "not_applicable",
        "developmental_stage": "adult",
    }
    with pytest.raises(ValueError, match="two independent"):
        EvidenceLedger(RegistryStore(tmp_path)).append_phenotype_assertion(base)
