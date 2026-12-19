"""G4/G6 联动：release.json.gates 里的 G4 指纹必须能被复算出来。"""

from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import ledger_gate  # noqa: E402
import validate_release  # noqa: E402


def real_release() -> dict:
    return json.loads(
        (ROOT / "results" / "phase3_ctdna_panel" / "R-2026-12-17.1" / "release.json").read_text(
            encoding="utf-8"
        )
    )


def test_declared_g4_matches_recomputation():
    assert validate_release.g4_errors(ROOT, real_release()) == []


def test_tampered_g4_fingerprint_is_detected():
    release = real_release()
    for gate in release["gates"]:
        if gate["gate_id"] == "G4_ledger":
            gate["output_sha256"] = "0" * 64
    errors = validate_release.g4_errors(ROOT, release)
    assert errors and "G4 指纹漂移" in errors[0]


def test_missing_g4_gate_is_detected():
    release = real_release()
    release["gates"] = [g for g in release["gates"] if g["gate_id"] != "G4_ledger"]
    errors = validate_release.g4_errors(ROOT, release)
    assert errors and "缺少 G4_ledger" in errors[0]


def test_fingerprint_is_stable_for_same_ledger():
    first = ledger_gate.run_gate(ROOT / "data" / "registry", check_nv=False)
    second = ledger_gate.run_gate(ROOT / "data" / "registry", check_nv=False)
    assert ledger_gate.fingerprint(first) == ledger_gate.fingerprint(second)
