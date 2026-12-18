"""C1–C5 的 pytest 镜像：与 scripts/schema_gate.py 共用同一套判定函数。"""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

_SPEC = importlib.util.spec_from_file_location("schema_gate", ROOT / "scripts/schema_gate.py")
schema_gate = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(schema_gate)


def _check(check_id):
    ctx = schema_gate.build_context(ROOT)
    for cid, func in schema_gate.CHECKS:
        if cid == check_id:
            return func(ctx)
    raise AssertionError(check_id)


def test_c1_records_match_disk():
    check = _check("C1")
    assert check["status"] == "pass", check["errors"]


def test_c2_ids_follow_prefix():
    check = _check("C2")
    assert check["status"] == "pass", check["errors"]


def test_c3_ids_unique_and_mapped():
    check = _check("C3")
    assert check["status"] == "pass", check["errors"]


def test_c4_version_coverage():
    check = _check("C4")
    assert check["status"] == "pass", check["errors"]


def test_c5_version_ceilings():
    check = _check("C5")
    assert check["status"] == "pass", check["errors"]


def test_gate_passes_strict():
    result = schema_gate.run_gate(ROOT, strict=True)
    assert result["passed"], result["failed"]
