"""Normalize cross-provider taxon-ID mappings as assertions; never collapse namespaces silently."""

from __future__ import annotations

from ..ids import stable_id

ALLOWED_RELATIONS = {
    "exact_match",
    "close_match",
    "broad_match",
    "narrow_match",
    "related_match",
    "not_equivalent",
}


def normalize_taxon_mapping(
    *,
    subject_namespace: str,
    subject_taxon_id: str,
    object_namespace: str,
    object_taxon_id: str,
    relation: str,
    provider: str,
    provider_release: str,
    method: str,
    source_uri: str,
) -> dict:
    required = (
        subject_namespace,
        subject_taxon_id,
        object_namespace,
        object_taxon_id,
        provider,
        provider_release,
        method,
        source_uri,
    )
    if not all(required):
        raise ValueError(
            "all namespace, taxon, provider, release, method and source fields are required"
        )
    if relation not in ALLOWED_RELATIONS:
        raise ValueError("unsupported taxon mapping relation")
    payload = {
        "subject_namespace": subject_namespace,
        "subject_taxon_id": subject_taxon_id,
        "object_namespace": object_namespace,
        "object_taxon_id": object_taxon_id,
        "provider_release": provider_release,
        "relation": relation,
    }
    return {
        "assertion_id": stable_id("taxon-map", provider, payload),
        **payload,
        "provider": provider,
        "method": method,
        "source_uri": source_uri,
        "claim": "provider_asserted_taxonomy_mapping",
    }
