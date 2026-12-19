"""G4 账本门：故意注入的违规必须被拦下，合法账本必须通过（无网络）。"""

from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "ledger_gate"


def run_gate(ledger_dir: pathlib.Path) -> tuple[int, dict]:
    proc = subprocess.run(
        [
            sys.executable,
            "scripts/ledger_gate.py",
            "--strict",
            "--json",
            "--ledger-dir",
            str(ledger_dir),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else {}


def stage(tmp_path: pathlib.Path, case: str) -> pathlib.Path:
    """违规样本 + 共享的 provenance 集合，避免每个 fixture 复制一份 provenance。"""
    target = tmp_path / case
    target.mkdir()
    for path in (FIXTURES / case).glob("*.jsonl"):
        shutil.copy(path, target / path.name)
    shutil.copy(FIXTURES / "valid" / "provenance.jsonl", target / "provenance.jsonl")
    return target


def test_valid_ledger_passes():
    code, result = run_gate(FIXTURES / "valid")
    assert code == 0, result
    assert result["status"] == "pass"
    assert result["codes"] == {}
    assert result["collections"] == {"assertions": 1, "events": 1, "provenance": 2}


def test_empty_ledger_is_skip_not_pass(tmp_path):
    code, result = run_gate(tmp_path)
    assert code == 0
    assert result["status"] == "skip"
    assert result["records"] == 0


@pytest.mark.parametrize(
    ("case", "expected"),
    [
        ("invalid_downgrade_overwrite", "DOWNGRADE_OVERWRITE"),
        ("invalid_duplicate_record_id", "DUPLICATE_RECORD_ID"),
        ("invalid_illegal_transition", "ILLEGAL_TRANSITION"),
        ("invalid_pseudo_independence", "PSEUDO_INDEPENDENCE"),
        ("invalid_dangling_provenance", "DANGLING_PROVENANCE"),
    ],
)
def test_injected_violation_is_blocked(tmp_path, case, expected):
    code, result = run_gate(stage(tmp_path, case))
    assert code == 1, result
    assert result["status"] == "fail"
    assert expected in result["codes"], result["codes"]
    assert expected in {v["code"] for v in result["violations"]}


def test_downgrade_fixture_only_reports_downgrade(tmp_path):
    """状态覆写降级是独立的违规类，不应被泛化成重复 ID 噪声。"""
    code, result = run_gate(stage(tmp_path, "invalid_downgrade_overwrite"))
    assert code == 1
    assert result["codes"] == {"DOWNGRADE_OVERWRITE": 1}


def test_duplicate_fixture_only_reports_duplicate(tmp_path):
    code, result = run_gate(stage(tmp_path, "invalid_duplicate_record_id"))
    assert code == 1
    assert result["codes"] == {"DUPLICATE_RECORD_ID": 1}


def test_repository_ledger_dir_is_present_and_green():
    """仓库默认账本目录存在（当前为空 → skip），保证 CI 的 G4 步骤不是空跑。"""
    code, result = run_gate(ROOT / "data" / "registry")
    assert code == 0, result
    assert result["status"] in {"pass", "skip"}
