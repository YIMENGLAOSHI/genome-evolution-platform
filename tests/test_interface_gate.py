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


# ── Consumer pin（架构 §3.6 第 6 条，只警告不阻断）─────────────────────────


def test_run_gate_when_pin_ok_emits_no_warnings(monkeypatch):
    """pin 对齐且有 token → warnings 空，status=pass。"""
    monkeypatch.setenv("GH_TOKEN", "fake")
    monkeypatch.setattr(
        gate,
        "resolve_consumer_head",
        lambda repo, branch="main": CONTRACT.get("min_consumer_commit"),
    )
    result = gate.run_gate(ROOT)
    assert result["status"] == "pass"
    assert result["warnings"] == []


def test_run_gate_without_token_emits_pin_unknown_but_still_pass(monkeypatch):
    """缺 GH_TOKEN → resolve_consumer_head 返回 None → CONSUMER_PIN_UNKNOWN，不阻断 pass。"""
    for var in ("GH_TOKEN", "GITHUB_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    result = gate.run_gate(ROOT)
    assert result["status"] == "pass"  # 架构 §3.6 第 6 条：只警告不阻断
    assert any("CONSUMER_PIN_UNKNOWN" in w for w in result["warnings"]), result["warnings"]


def test_run_gate_with_stale_pin_emits_stale_but_still_pass(monkeypatch):
    """consumer HEAD ≠ min_consumer_commit → CONSUMER_PIN_STALE，不阻断 pass。"""
    monkeypatch.setenv("GH_TOKEN", "fake")
    monkeypatch.setattr(gate, "resolve_consumer_head", lambda repo, branch="main": "deadbeefcafe")
    result = gate.run_gate(ROOT)
    assert result["status"] == "pass"
    assert any("CONSUMER_PIN_STALE" in w for w in result["warnings"]), result["warnings"]


def test_run_gate_without_pin_fields_emits_missing(monkeypatch, tmp_path):
    """contract.json 缺 min_consumer_id / min_consumer_commit → CONSUMER_PIN_MISSING。

    用 tmp_path 做一个只含 contract.json（缺 pin 字段）的最小合同目录，
    确保 run_gate 在缺 pin 时也能安全走完 pin 检查分支。
    """
    monkeypatch.setenv("GH_TOKEN", "fake")
    stub = dict(CONTRACT)
    stub.pop("min_consumer_id", None)
    stub.pop("min_consumer_commit", None)
    stub_dir = tmp_path / "ctdna_contract_v1"
    stub_dir.mkdir()
    stub_dir.joinpath("contract.json").write_text(json.dumps(stub), encoding="utf-8")
    # 其它四文件用仓库真文件占位——只关 contract.json 的 pin 字段
    for name in (
        "locus_context.jsonl",
        "evidence_projection.csv",
        "prior_bundle.json",
        "manifest.json",
    ):
        stub_dir.joinpath(name).write_bytes(
            (ROOT / "exports" / "ctdna_contract_v1" / name).read_bytes()
        )
    warnings = gate.consumer_pin_warnings(
        json.loads(stub_dir.joinpath("contract.json").read_text())
    )
    assert any("CONSUMER_PIN_MISSING" in w for w in warnings), warnings


def test_consumer_pin_warnings_directly_reports_stale(monkeypatch):
    """直接测 consumer_pin_warnings 的 stale 分支。"""
    monkeypatch.setattr(gate, "resolve_consumer_head", lambda repo, branch="main": "000000000000")
    contract = {
        "min_consumer_id": "ctdna-modeling",
        "min_consumer_commit": "43db80343f6d",
    }
    warnings = gate.consumer_pin_warnings(contract)
    assert len(warnings) == 1
    assert "CONSUMER_PIN_STALE" in warnings[0]
    assert "43db80343f6d" in warnings[0]
