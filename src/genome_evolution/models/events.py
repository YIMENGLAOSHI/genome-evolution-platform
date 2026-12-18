"""Event ontology and evidence gates. Candidate inference is not a historical fact."""

from __future__ import annotations

from typing import Any

from ..evidence import validate_evidence

EVENT_TYPES = {
    "gene_duplication",
    "gene_loss",
    "gene_fusion",
    "gene_fission",
    "horizontal_gene_transfer",
    "hybridization",
    "introgression",
    "polyploidization",
    "endosymbiotic_gene_transfer",
    "viral_recombination",
    "viral_reassortment",
    "recombination",
    "translocation",
    "artificial_construct",
    "genome_edit",
    "transcript_fusion",
    "unknown_event",
}
REQUIRED_BY_EVENT = {
    "gene_duplication": {
        "gene_tree_evidence",
        "synteny_or_structure_evidence",
        "orthology_context",
    },
    "gene_loss": {
        "presence_absence_evidence",
        "assembly_completeness_assessment",
        "taxon_sampling_assessment",
    },
    "gene_fusion": {
        "breakpoint_or_junction_evidence",
        "transcript_or_structure_evidence",
        "genome_build",
    },
    "gene_fission": {"domain_or_structure_evidence", "gene_boundary_evidence", "orthology_context"},
    "horizontal_gene_transfer": {
        "sequence_homology",
        "gene_tree_or_profile_evidence",
        "contamination_assessment",
        "taxon_sampling_assessment",
    },
    "hybridization": {
        "parental_lineage_evidence",
        "admixture_or_network_evidence",
        "sampling_context",
    },
    "introgression": {
        "local_ancestry_or_tract_evidence",
        "population_sampling",
        "alternative_model_assessment",
    },
    "polyploidization": {
        "ploidy_or_karyotype_evidence",
        "genome_wide_duplication_evidence",
        "parental_or_ancestral_context",
    },
    "endosymbiotic_gene_transfer": {
        "organelle_or_endosymbiont_homology",
        "nuclear_integration_evidence",
        "contamination_assessment",
        "phylogenetic_placement",
    },
    "viral_recombination": {
        "recombination_breakpoint_evidence",
        "parental_sequence_evidence",
        "sample_linkage",
    },
    "viral_reassortment": {
        "segmented_genome_definition",
        "segment_parentage_evidence",
        "sample_linkage",
    },
    "recombination": {
        "recombination_breakpoint_evidence",
        "haplotype_or_mosaic_read_evidence",
        "sample_linkage",
    },
    "translocation": {"breakpoint_evidence", "structural_variant_assay", "genome_build"},
    "artificial_construct": {
        "construct_record_or_primary_source",
        "sequence_accession_or_hash",
        "provenance_chain",
    },
    "genome_edit": {
        "before_sequence_or_reference",
        "after_sequence",
        "edit_record_or_primary_source",
    },
    "transcript_fusion": {"junction_reads", "assay_or_library", "orthogonal_validation_status"},
}


def validate_event(event: dict[str, Any]) -> list[str]:
    problems = []
    if event.get("event_type") not in EVENT_TYPES:
        problems.append("unsupported event_type")
    for k in (
        "event_id",
        "event_type",
        "taxon_scope",
        "time_scope",
        "method",
        "status",
        "evidence",
    ):
        if not event.get(k):
            problems.append(f"missing {k}")
    evidence_items = event.get("evidence", []) or []
    observed_types = set(event.get("evidence_types", [])) | {
        e.get("evidence_type") for e in evidence_items if e.get("evidence_type")
    }
    independence_groups = set()
    for e in evidence_items:
        try:
            validate_evidence(e)
            independence_groups.add(e.get("independence_group"))
        except ValueError as ex:
            problems.append(str(ex))
    required = REQUIRED_BY_EVENT.get(event.get("event_type"), set())
    for req in sorted(required - observed_types):
        problems.append(f"missing event evidence type: {req}")
    status = event.get("status")
    if status in {"supported", "validated"}:
        if len(independence_groups) < 2:
            problems.append(
                "supported/validated event requires at least two independent evidence groups"
            )
        if event.get("event_type") in {"artificial_construct", "genome_edit"} and not event.get(
            "direct_documentary_provenance"
        ):
            problems.append("artificial origin cannot be confirmed from sequence similarity alone")
        if event.get("event_type") == "horizontal_gene_transfer" and not event.get(
            "independent_review"
        ):
            problems.append(
                "HGT confirmation requires independent review of alternative explanations"
            )
    allowed = {"candidate", "supported", "validated", "rejected", "uncertain"}
    if status not in allowed:
        problems.append("status must be candidate/supported/validated/rejected/uncertain")
    return problems


def assess_event(event: dict[str, Any]) -> dict[str, Any]:
    problems = validate_event(event)
    return {
        "event_id": event.get("event_id"),
        "valid": not problems,
        "problems": problems,
        "interpretation": "candidate_only"
        if event.get("status") == "candidate"
        else "requires_evidence_review",
        "warning": "inferred evolutionary events are hypotheses unless independently validated",
    }
