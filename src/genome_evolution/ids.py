"""Deterministic identifiers. A gene instance is assembly-scoped, never a universal gene name."""

from __future__ import annotations

import hashlib
import json
from typing import Any


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def stable_id(kind: str, namespace: str, payload: dict[str, Any], length: int = 24) -> str:
    if not kind or not namespace:
        raise ValueError("kind and namespace are required")
    digest = hashlib.sha256(
        canonical_json({"kind": kind, "namespace": namespace, "payload": payload}).encode()
    ).hexdigest()[:length]
    return f"{kind}:{namespace}:{digest}"


def gene_instance_id(
    taxon_id: str, assembly_accession: str, source_namespace: str, source_gene_id: str
) -> str:
    if not all((taxon_id, assembly_accession, source_namespace, source_gene_id)):
        raise ValueError("taxon, assembly, source namespace and source gene ID are required")
    return stable_id(
        "gene",
        source_namespace,
        {
            "taxon_id": taxon_id,
            "assembly_accession": assembly_accession,
            "source_gene_id": source_gene_id,
        },
    )


def gene_family_id(provider: str, release: str, family_id: str) -> str:
    return stable_id("family", provider, {"release": release, "family_id": family_id})


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
