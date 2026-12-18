"""Typed identity registration helpers; identity assertions remain source-scoped."""

from __future__ import annotations

from ..ids import gene_family_id
from ..ingestion.normalize import normalize_gene_record


class GeneIdentityRegistry:
    def __init__(self, store):
        self.store = store

    def append_gene_instance(self, source_row: dict) -> dict:
        record = normalize_gene_record(source_row)
        self.store.append("genes", record)
        return record

    def append_gene_family(
        self,
        *,
        provider: str,
        provider_release: str,
        provider_family_id: str,
        members: list[str],
        method: str,
        source_uri: str,
    ) -> dict:
        if not all((provider, provider_release, provider_family_id, method, source_uri)):
            raise ValueError("provider, release, family id, method and source URI are required")
        if not members or len(set(members)) != len(members):
            raise ValueError("gene family members must be non-empty and unique")
        registered = {g.get("record_id") for g in self.store.read("genes")}
        unresolved = sorted(set(members) - registered)
        if unresolved:
            raise ValueError(
                "gene family contains unregistered gene instance IDs: " + ", ".join(unresolved)
            )
        record_id = gene_family_id(provider, provider_release, provider_family_id)
        record = {
            "record_type": "gene_family",
            "record_id": record_id,
            "provider": provider,
            "provider_release": provider_release,
            "provider_family_id": provider_family_id,
            "members": sorted(members),
            "method": method,
            "source_uri": source_uri,
            "claim": "provider_asserted_gene_family",
        }
        self.store.append("gene_families", record)
        return record
