"""Evidence and provenance policy shared by all domain modules."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

EVIDENCE_LEVELS = (
    "source_reported",
    "computed",
    "independently_reproduced",
    "experimentally_validated",
    "externally_validated",
)


def validate_evidence(item: dict[str, Any]) -> None:
    required = (
        "evidence_id",
        "evidence_type",
        "source_uri",
        "method",
        "date_accessed",
        "claim_scope",
    )
    missing = [k for k in required if not item.get(k)]
    if missing:
        raise ValueError(f"evidence missing fields: {missing}")
    if item.get("level", "source_reported") not in EVIDENCE_LEVELS:
        raise ValueError("unknown evidence level")
    if item.get("independence_group") is None:
        raise ValueError("independence_group required to prevent duplicate evidence inflation")


def validate_provenance(record: dict[str, Any]) -> None:
    required = (
        "record_id",
        "source_name",
        "source_uri",
        "source_version",
        "retrieved_at",
        "content_sha256",
        "license",
        "access_class",
    )
    missing = [k for k in required if not record.get(k)]
    if missing:
        raise ValueError(f"provenance missing fields: {missing}")
    if record["access_class"] not in {"open", "registered", "controlled", "restricted", "unknown"}:
        raise ValueError("invalid access_class")
    if record["license"] == "unknown" or record["access_class"] in {
        "controlled",
        "restricted",
        "unknown",
    }:
        record["redistribution_allowed"] = False
    elif record.get("redistribution_allowed") is not True:
        # Explicit legal review is required; public availability is not a redistribution grant.
        record["redistribution_allowed"] = False


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()
