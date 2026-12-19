"""G6 接口门：缺字段 / 类型错 / 禁用键 / 指纹不符 / manifest 篡改。"""

from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import interface_gate as gate  # noqa: E402

CONTRACT = json.loads(
    (ROOT / "exports" / "ctdna_contract_v1" / "contract.json").read_text(encoding="utf-8")
)


def test_repository_exports_pass():
    result = gate.run_gate(ROOT)
    assert result["status"] == "pass", result["problems"]
    assert result["counts"] == {}
    assert result["records"]["prior_bundle.json"] == 82


def test_missing_field_is_reported():
    problems: list[str] = []
    row = {name: "x" for name in CONTRACT["locus_fields"]}
    row.pop("locus_id")
    gate.check_locus(json.dumps(row).encode() + b"\n", CONTRACT, problems)
    assert any(p.startswith("MISSING_FIELD: locus_context:locus_id") for p in problems)


def test_type_mismatch_is_reported():
    problems: list[str] = []
    row = {name: "x" for name in CONTRACT["locus_fields"]}
    row["position_1based"] = "123"
    gate.check_locus(json.dumps(row).encode() + b"\n", CONTRACT, problems)
    assert any(p.startswith("TYPE_MISMATCH: locus_context:position_1based") for p in problems)


def test_forbidden_key_is_reported():
    problems: list[str] = []
    row = {name: "x" for name in CONTRACT["locus_fields"]}
    row["copy_number"] = 2
    gate.check_locus(json.dumps(row).encode() + b"\n", CONTRACT, problems)
    assert any("FORBIDDEN_FIELD" in p for p in problems)


def test_schema_fingerprint_drift_is_reported():
    problems: list[str] = []
    contract = dict(CONTRACT)
    contract["schema_fingerprint"] = "sha256:" + "0" * 64
    gate.check_contract(contract, problems)
    assert any(p.startswith("FINGERPRINT_DRIFT") for p in problems)


def test_structure_change_without_version_bump_is_reported():
    problems: list[str] = []
    contract = dict(CONTRACT)
    contract["contract_structure_fingerprint"] = "sha256:" + "1" * 64
    gate.check_contract(contract, problems)
    assert any(p.startswith("CONTRACT_VERSION_STALE") for p in problems)


def test_manifest_tampering_is_reported():
    files = {
        name: (ROOT / "exports" / "ctdna_contract_v1" / name).read_bytes()
        for name in (
            "contract.json",
            "locus_context.jsonl",
            "evidence_projection.csv",
            "prior_bundle.json",
            "manifest.json",
        )
    }
    files["evidence_projection.csv"] = files["evidence_projection.csv"] + b"extra\n"
    problems: list[str] = []
    gate.check_manifest(
        files,
        {"locus_context.jsonl": 0, "evidence_projection.csv": 0, "prior_bundle.json": 82},
        problems,
    )
    assert any("evidence_projection.csv sha256 不符" in p for p in problems)


def test_prior_without_not_valid_for_is_reported():
    problems: list[str] = []
    prior = {
        "prior_id": "trackability:TEST",
        "prior_kind": "trackability",
        "subject": {},
        "value": {},
        "strength": {"value": 1, "scale": "x", "method": "m", "source_release": "R"},
        "grade": "computed",
        "independence_group": "oma",
        "applies_to": {},
        "limitations": [],
        "not_valid_for": [],
        "provenance_ref": "provenance:oma:phase3:2026-12-17",
    }
    gate.check_priors(json.dumps({"priors": [prior]}).encode(), CONTRACT, problems)
    assert any(p.startswith("PRIOR_INCOMPLETE") for p in problems)
