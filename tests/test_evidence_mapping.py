"""双轨证据映射：派生分支、下界、失败码与 fixture 校验。"""

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from genome_evolution.evidence import (
    CONSUMER_LEVELS,
    EVIDENCE_LEVELS,
    derive_consumer_level,
    export_consumer_level,
    level_floor,
    validate_evidence,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures/evidence_mapping"
MAPPING = ROOT / "integration/ctdna_modeling/evidence_mapping.json"
FLAG_OFF = {
    "gate_passed": False,
    "numerically_reproduced": False,
    "externally_validated": False,
}


def _fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_evidence_levels_unchanged():
    assert EVIDENCE_LEVELS == (
        "source_reported",
        "computed",
        "independently_reproduced",
        "experimentally_validated",
        "externally_validated",
    )
    assert CONSUMER_LEVELS == (
        "generated",
        "executed",
        "machine_checked",
        "numerically_reproduced",
        "externally_validated",
    )


def test_derivation_five_branches():
    assert derive_consumer_level("source_reported", "upstream_provider", FLAG_OFF) == "generated"
    assert derive_consumer_level("computed", "local_run", FLAG_OFF) == "executed"
    assert (
        derive_consumer_level("computed", "local_run", {**FLAG_OFF, "gate_passed": True})
        == "machine_checked"
    )
    assert (
        derive_consumer_level(
            "independently_reproduced",
            "upstream_provider",
            {**FLAG_OFF, "gate_passed": True, "numerically_reproduced": True},
        )
        == "numerically_reproduced"
    )
    assert (
        derive_consumer_level(
            "externally_validated",
            "upstream_provider",
            {**FLAG_OFF, "externally_validated": True},
        )
        == "externally_validated"
    )


def test_level_floor_table():
    assert level_floor(None) is None
    assert level_floor(FLAG_OFF) is None
    assert level_floor({**FLAG_OFF, "gate_passed": True}) == "computed"
    assert (
        level_floor({**FLAG_OFF, "gate_passed": True, "numerically_reproduced": True})
        == "independently_reproduced"
    )
    assert level_floor({**FLAG_OFF, "externally_validated": True}) == "externally_validated"


def test_fixtures_validate_against_schema_and_policy():
    schema = json.loads((ROOT / "schemas/evidence_item.schema.json").read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    for path in sorted(FIXTURES.glob("*.json")):
        item = json.loads(path.read_text(encoding="utf-8"))
        validator.validate(item)
        validate_evidence(item)


def test_fixtures_cover_every_derivation_branch():
    seen = set()
    for path in sorted(FIXTURES.glob("*.json")):
        item = json.loads(path.read_text(encoding="utf-8"))
        derived = derive_consumer_level(
            item["level"], item.get("provenance_origin"), item.get("verification_flags")
        )
        if "consumer_level_hint" in item:
            assert item["consumer_level_hint"] == derived
        seen.add(derived)
    assert seen == set(CONSUMER_LEVELS)


def test_level_below_floor_rejected():
    item = _fixture("03_machine_checked.json")
    item["level"] = "source_reported"
    item.pop("consumer_level_hint", None)
    with pytest.raises(ValueError, match="LEVEL_BELOW_FLOOR"):
        validate_evidence(item)


def test_flag_unbacked_rejected():
    item = _fixture("03_machine_checked.json")
    item.pop("flag_evidence_ref", None)
    item.pop("consumer_level_hint", None)
    with pytest.raises(ValueError, match="FLAG_UNBACKED"):
        validate_evidence(item)


def test_hint_over_cap_rejected_on_export():
    item = _fixture("05_externally_validated.json")
    with pytest.raises(ValueError, match="HINT_OVER_CAP"):
        export_consumer_level(item)


def test_hand_written_hint_rejected():
    item = _fixture("02_executed.json")
    item["consumer_level_hint"] = "machine_checked"
    with pytest.raises(ValueError, match="必须由派生函数生成"):
        validate_evidence(item)


def test_mapping_json_matches_code_order():
    mapping = json.loads(MAPPING.read_text(encoding="utf-8"))
    levels = [rule["consumer_level"] for rule in mapping["derivation"]]
    assert levels == [
        "externally_validated",
        "numerically_reproduced",
        "machine_checked",
        "executed",
        "generated",
    ]
    assert mapping["level_floor"] == {
        "gate_passed": "computed",
        "numerically_reproduced": "independently_reproduced",
        "externally_validated": "externally_validated",
    }
    assert len(mapping["fixtures"]) == 5
