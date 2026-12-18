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

# ctdna-modeling 的五级量表：与本仓量表是不同轴，只能通过派生函数映射，不能直接写 level。
CONSUMER_LEVELS = (
    "generated",
    "executed",
    "machine_checked",
    "numerically_reproduced",
    "externally_validated",
)

# flag -> 允许声称的最小 GEP level（用于 LEVEL_BELOW_FLOOR 检查）
FLAG_LEVEL_FLOOR = {
    "gate_passed": "computed",
    "numerically_reproduced": "independently_reproduced",
    "externally_validated": "externally_validated",
}


def derive_consumer_level(
    level: str = "source_reported",
    provenance_origin: str | None = None,
    verification_flags: dict[str, bool] | None = None,
) -> str:
    """按 §4.3 的唯一口径把 GEP 等级 + origin + flags 派生为 ctdna 等级。

    顺序固定：externally_validated → numerically_reproduced → gate_passed →
    computed/local_run → generated。调用方不得手写 consumer_level_hint。
    """
    flags = verification_flags or {}
    if flags.get("externally_validated"):
        return "externally_validated"
    if flags.get("numerically_reproduced"):
        return "numerically_reproduced"
    if flags.get("gate_passed"):
        return "machine_checked"
    if level == "computed" or provenance_origin == "local_run":
        return "executed"
    return "generated"


def level_floor(verification_flags: dict[str, bool] | None = None) -> str | None:
    """由 flags 推出允许声称的最低 GEP level；没有 flag 为真时返回 None。"""
    flags = verification_flags or {}
    required = [floor for flag, floor in FLAG_LEVEL_FLOOR.items() if flags.get(flag) is True]
    if not required:
        return None
    return max(required, key=EVIDENCE_LEVELS.index)


def export_consumer_level(item: dict[str, Any]) -> str:
    """接口层导出：派生消费者等级，并拒绝超过 grade_cap 的声称。"""
    hint = derive_consumer_level(
        item.get("level", "source_reported"),
        item.get("provenance_origin"),
        item.get("verification_flags"),
    )
    cap = item.get("grade_cap")
    if cap and CONSUMER_LEVELS.index(hint) > _cap_position(cap):
        raise ValueError(f"HINT_OVER_CAP: {hint} > grade_cap {cap}")
    return hint


def _cap_position(cap: str) -> int:
    """把 GEP 等级的 grade_cap 折算到 ctdna 量表位置（实验级不外推）。"""
    mapping = {
        "source_reported": 0,
        "computed": 2,
        "independently_reproduced": 3,
        "experimentally_validated": 3,
        "externally_validated": 4,
    }
    if cap not in mapping:
        raise ValueError(f"unknown grade_cap: {cap}")
    return mapping[cap]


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
    level = item.get("level", "source_reported")
    if level not in EVIDENCE_LEVELS:
        raise ValueError("unknown evidence level")
    if item.get("independence_group") is None:
        raise ValueError("independence_group required to prevent duplicate evidence inflation")

    origin = item.get("provenance_origin")
    if origin is not None and origin not in {"upstream_provider", "local_run"}:
        raise ValueError(f"unknown provenance_origin: {origin}")
    flags = item.get("verification_flags") or {}
    unknown_flags = set(flags) - set(FLAG_LEVEL_FLOOR)
    if unknown_flags:
        raise ValueError(f"unknown verification flag: {sorted(unknown_flags)}")
    if any(not isinstance(value, bool) for value in flags.values()):
        raise ValueError("verification_flags values must be boolean")

    floor = level_floor(flags)
    if floor is not None and EVIDENCE_LEVELS.index(level) < EVIDENCE_LEVELS.index(floor):
        raise ValueError(f"LEVEL_BELOW_FLOOR: level={level} < floor={floor}")

    if any(flags.values()) and not item.get("flag_evidence_ref"):
        raised = sorted(flag for flag, value in flags.items() if value)
        raise ValueError(f"FLAG_UNBACKED: {raised} 缺少 flag_evidence_ref")

    hint = item.get("consumer_level_hint")
    if hint is not None:
        if hint not in CONSUMER_LEVELS:
            raise ValueError(f"unknown consumer_level_hint: {hint}")
        derived = derive_consumer_level(level, origin, flags)
        if hint != derived:
            raise ValueError(f"consumer_level_hint 必须由派生函数生成：{hint} != {derived}")
        cap = item.get("grade_cap")
        if cap is not None and CONSUMER_LEVELS.index(hint) > _cap_position(cap):
            raise ValueError(f"HINT_OVER_CAP: {hint} > grade_cap {cap}")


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
