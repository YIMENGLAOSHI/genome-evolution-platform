"""Minimal evidence-aware graph views over append-only JSONL assertions."""

from __future__ import annotations

import json
from pathlib import Path


class EvidenceGraph:
    def __init__(self, root: str | Path | object):
        self.store = root if hasattr(root, "read") else None
        self.root = None if self.store is not None else Path(root)

    def _records(self, name: str):
        if self.store is not None:
            return self.store.read(name)
        p = self.root / f"{name}.jsonl"
        if not p.exists():
            return []
        return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]

    def outgoing(self, entity_id: str, collection: str = "assertions") -> list[dict]:
        source_fields = ("subject_id", "subject_gene_id", "regulator_gene_id", "gene_instance_id")
        return [
            r
            for r in self._records(collection)
            if any(r.get(k) == entity_id for k in source_fields)
        ]

    def incoming(self, entity_id: str, collection: str = "assertions") -> list[dict]:
        target_fields = ("object_id", "object_gene_id", "target_gene_id", "protein_id")
        return [
            r
            for r in self._records(collection)
            if any(r.get(k) == entity_id for k in target_fields)
        ]

    def event_participation(self, entity_id: str) -> list[dict]:
        out = []
        for ev in self._records("events"):
            participants = set(ev.get("gene_instance_ids", [])) | set(ev.get("participants", []))
            if entity_id in participants:
                out.append(ev)
        return out
