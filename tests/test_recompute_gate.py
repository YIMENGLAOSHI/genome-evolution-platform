"""G5 复算门：可复算相位 differences=0，不可复算必须写明原因，不得留空通过。"""

from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import recompute_gate as gate  # noqa: E402
import validate_release  # noqa: E402


def test_gate_passes_and_phase4_recomputes_to_zero():
    result = gate.run_gate(ROOT)
    assert result["status"] == "pass", result["problems"]
    assert result["counts"] == {}
    assert result["summary"]["recomputable"] == 1
    assert result["summary"]["not_recomputable"] == 5
    assert result["summary"]["differences"] == 0
    by_phase = {p["phase"]: p for p in result["phases"]}
    phase4 = by_phase["phase4_driver_trackability"]
    assert phase4["status"] == "recomputable"
    assert phase4["exit_code"] == 0
    assert phase4["differences"] == 0


def test_every_not_recomputable_phase_has_reason():
    result = gate.run_gate(ROOT)
    for phase in result["phases"]:
        if phase["status"] == "not_recomputable":
            assert phase.get("reason", "").strip(), phase["phase"]


def test_unclassified_phase_fails_gate(tmp_path):
    (tmp_path / "results" / "phase9_mystery" / "R-2026-12-17.1").mkdir(parents=True)
    result = gate.run_gate(tmp_path)
    assert result["status"] == "fail"
    assert "UNCLASSIFIED_PHASE" in result["counts"]


def test_declared_g5_fingerprint_is_verified():
    release = json.loads(
        (
            ROOT / "results" / "phase4_driver_trackability" / "R-2026-12-17.1" / "release.json"
        ).read_text(encoding="utf-8")
    )
    assert validate_release.g5_errors(ROOT, release) == []
    for gate_entry in release["gates"]:
        if gate_entry["gate_id"] == "G5_recompute":
            gate_entry["output_sha256"] = "0" * 64
    errors = validate_release.g5_errors(ROOT, release)
    assert errors and "G5 指纹漂移" in errors[0]


def test_missing_g5_gate_is_reported():
    release = {"gates": [{"gate_id": "G4_ledger", "output_sha256": "x"}]}
    errors = validate_release.g5_errors(ROOT, release)
    assert errors and "缺少 G5_recompute" in errors[0]
