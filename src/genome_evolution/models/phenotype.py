"""Phenotype and interaction assertions with context and causal-strength separation."""

from __future__ import annotations

from ..evidence import validate_evidence

ASSOCIATION_TYPES = {
    "correlated_with",
    "causally_affects",
    "increases_risk_of",
    "decreases_risk_of",
    "expressed_in",
    "regulates",
    "physically_interacts_with",
    "genetically_interacts_with",
    "co_localizes_with",
    "participates_in",
}
CAUSAL_EVIDENCE = {
    "controlled_perturbation",
    "allelic_series",
    "rescue_experiment",
    "mendelian_segregation",
    "randomized_intervention",
}
PHYSICAL_INTERACTION_EVIDENCE = {
    "co_immunoprecipitation",
    "yeast_two_hybrid",
    "affinity_purification_mass_spectrometry",
    "crosslinking_mass_spectrometry",
    "fret",
    "bimolecular_fluorescence_complementation",
    "structural_complex",
}
GENETIC_INTERACTION_EVIDENCE = {
    "epistasis_experiment",
    "synthetic_lethal_screen",
    "genetic_interaction_screen",
    "double_mutant_analysis",
}


def validate_association(a: dict) -> list[str]:
    p = []
    for k in (
        "assertion_id",
        "subject_id",
        "predicate",
        "object_id",
        "taxon_id",
        "evidence",
        "source_uri",
    ):
        if not a.get(k):
            p.append(f"missing {k}")
    if a.get("predicate") not in ASSOCIATION_TYPES:
        p.append("unsupported predicate")
    evidence_items = a.get("evidence", [])
    types = {e.get("evidence_type") for e in evidence_items}
    independent_groups = {
        e.get("independence_group") for e in evidence_items if e.get("independence_group")
    }
    if a.get("predicate") == "causally_affects":
        if not (types & CAUSAL_EVIDENCE):
            p.append("causal claim lacks perturbation/segregation/intervention evidence")
        if len(independent_groups) < 2:
            p.append("causal claim requires at least two independent evidence groups")
    if a.get("predicate") == "physically_interacts_with" and not (
        types & PHYSICAL_INTERACTION_EVIDENCE
    ):
        p.append("physical interaction claim lacks direct interaction assay evidence")
    if a.get("predicate") == "genetically_interacts_with" and not (
        types & GENETIC_INTERACTION_EVIDENCE
    ):
        p.append("genetic interaction claim lacks epistasis or genetic interaction evidence")
    for e in a.get("evidence", []):
        try:
            validate_evidence(e)
        except ValueError as ex:
            p.append(f"invalid evidence item: {ex}")
    if a.get("environment") is None:
        p.append("environment must be explicit or 'not_reported'")
    if a.get("tissue") is None:
        p.append("tissue must be explicit or 'not_applicable'")
    if a.get("developmental_stage") is None:
        p.append("developmental_stage must be explicit or 'not_reported'")
    return p
