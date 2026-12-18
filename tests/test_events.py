from genome_evolution.models.events import assess_event


def test_hgt_is_candidate_not_confirmed_without_multiple_evidence():
    e = {
        "event_id": "x",
        "event_type": "horizontal_gene_transfer",
        "taxon_scope": ["A", "B"],
        "time_scope": {},
        "method": "test",
        "status": "candidate",
        "evidence": [],
        "evidence_types": ["sequence_homology"],
    }
    r = assess_event(e)
    assert not r["valid"]
    assert any("contamination_assessment" in x for x in r["problems"])


def test_artificial_origin_cannot_be_claimed_from_similarity():
    e = {
        "event_id": "x",
        "event_type": "artificial_construct",
        "taxon_scope": ["A"],
        "time_scope": {},
        "method": "test",
        "status": "validated",
        "evidence": [],
        "evidence_types": [
            "construct_record_or_primary_source",
            "sequence_accession_or_hash",
            "provenance_chain",
        ],
    }
    r = assess_event(e)
    assert any("sequence similarity" in x for x in r["problems"])


def test_supported_hgt_requires_multiple_independent_evidence_groups():
    ev_types = [
        "sequence_homology",
        "gene_tree_or_profile_evidence",
        "contamination_assessment",
        "taxon_sampling_assessment",
    ]
    evidence = [
        {
            "evidence_id": f"e{i}",
            "evidence_type": t,
            "source_uri": f"https://example.org/{i}",
            "method": "independent_review",
            "date_accessed": "2026-12-17",
            "claim_scope": t,
            "level": "source_reported",
            "independence_group": "study_A" if i < 3 else "study_B",
        }
        for i, t in enumerate(ev_types)
    ]
    event = {
        "event_id": "hgt1",
        "event_type": "horizontal_gene_transfer",
        "taxon_scope": ["A", "B"],
        "time_scope": {"kind": "unknown"},
        "method": "gene_tree_plus_profile",
        "status": "supported",
        "evidence": evidence,
        "evidence_types": ev_types,
        "independent_review": True,
    }
    assert assess_event(event)["valid"]
    event["evidence"][-1]["independence_group"] = "study_A"
    assert any("two independent" in p for p in assess_event(event)["problems"])


def test_gene_duplication_requires_tree_and_synteny_evidence():
    event = {
        "event_id": "dup1",
        "event_type": "gene_duplication",
        "taxon_scope": ["A"],
        "time_scope": {"kind": "unknown"},
        "method": "reconciliation",
        "status": "candidate",
        "evidence": [],
        "evidence_types": ["gene_tree_evidence"],
    }
    r = assess_event(event)
    assert not r["valid"]
    assert any("synteny_or_structure_evidence" in p for p in r["problems"])
