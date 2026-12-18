"""Append-only JSONL registry with deterministic IDs and content-hash duplicate detection."""

from __future__ import annotations

import json
from pathlib import Path

from ..ids import canonical_json, content_hash


class RegistryStore:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def append(self, collection: str, record: dict) -> bool:
        if not collection.replace("_", "").isalnum():
            raise ValueError("unsafe collection name")
        if not record.get("record_id"):
            raise ValueError("record_id required")
        path = self.root / f"{collection}.jsonl"
        line = canonical_json(record)
        if path.exists():
            for old in path.read_text(encoding="utf-8").splitlines():
                try:
                    obj = json.loads(old)
                    if obj.get("record_id") == record["record_id"]:
                        if content_hash(canonical_json(obj)) == content_hash(line):
                            return False
                        raise ValueError(
                            f"record_id collision with changed content: {record['record_id']}"
                        )
                except json.JSONDecodeError as exc:
                    raise ValueError(f"corrupt JSONL: {path}") from exc
        with path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
        return True

    def read(self, collection: str) -> list[dict]:
        path = self.root / f"{collection}.jsonl"
        if not path.exists():
            return []
        return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
