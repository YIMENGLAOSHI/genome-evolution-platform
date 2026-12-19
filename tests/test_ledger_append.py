"""M3 第二组：写入器信封 / 追加式 / hash 链 / NV 双向校验的四类失败路径。"""

from __future__ import annotations

import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import ledger_append  # noqa: E402  (scripts 不是包，测试里显式加路径)
import ledger_gate  # noqa: E402


def record(**overrides) -> dict:
    base = {
        "record_id": "assertion:test:001",
        "record_type": "assertions",
        "schema_version": "1.0.0",
        "provenance_ref": "provenance:test:001",
        "producer_run_id": "run:test",
        "created_utc": "2026-12-19T00:00:00Z",
        "status": "candidate",
        "assertion_id": "assertion:test:001",
        "subject_id": "gene:test:1",
        "predicate": "correlated_with",
        "object_id": "phenotype:test:1",
        "taxon_id": "taxon:9606",
        "evidence": [{"evidence_id": "evidence:test:001", "evidence_type": "curated_literature"}],
        "source_uri": "https://example.org/test",
        "environment": "fixture",
        "tissue": "fixture",
        "developmental_stage": "adult",
    }
    base.update(overrides)
    return base


def nv_record(nv_id: str, **overrides) -> dict:
    base = {
        "record_id": nv_id,
        "id": nv_id,
        "record_type": "not_verified",
        "schema_version": "1.0.0",
        "provenance_ref": "provenance:test:001",
        "producer_run_id": "run:test",
        "created_utc": "2026-12-19T00:00:00Z",
        "statement": f"statement {nv_id}",
        "reason": "reason",
        "owner": "phaseX",
    }
    base.update(overrides)
    return base


def write_release(root: pathlib.Path, ids: list[str]) -> pathlib.Path:
    path = root / "results" / "phaseX_panel" / "R-2026-12-17.1" / "release.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"release_id": "R-2026-12-17.1", "not_verified": [{"id": i} for i in ids]}),
        encoding="utf-8",
    )
    return path


# 1) 信封缺失：拒收
def test_missing_envelope_field_is_rejected(tmp_path):
    bad = record()
    bad.pop("provenance_ref")
    with pytest.raises(ledger_append.Rejected, match="missing provenance_ref"):
        ledger_append.append(tmp_path, "assertions", bad)
    assert not (tmp_path / "assertions.jsonl").exists()


def test_record_type_must_match_collection(tmp_path):
    with pytest.raises(ledger_append.Rejected, match="record_type"):
        ledger_append.append(tmp_path, "assertions", record(record_type="events"))


# 2) 追加式：同 ID 内容不同即拒，内容相同则幂等
def test_same_id_changed_content_is_rejected(tmp_path):
    assert ledger_append.append(tmp_path, "assertions", record()) == "appended"
    assert ledger_append.append(tmp_path, "assertions", record()) == "unchanged"
    with pytest.raises(ledger_append.Rejected, match="collision"):
        ledger_append.append(tmp_path, "assertions", record(status="supported"))


def test_append_writes_jsonl_and_sqlite_index(tmp_path):
    ledger_append.append(
        tmp_path,
        "provenance",
        {
            "record_id": "provenance:test:001",
            "record_type": "provenance",
            "schema_version": "1.0.0",
            "producer_run_id": "run:test",
            "created_utc": "2026-12-19T00:00:00Z",
            "source_name": "synthetic",
            "source_uri": "https://example.org/synthetic",
            "source_version": "2026-12-19",
            "retrieved_at": "2026-12-19T00:00:00Z",
            "content_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            "license": "CC0-1.0",
            "access_class": "open",
            "redistribution_allowed": True,
        },
    )
    ledger_append.append(tmp_path, "assertions", record())
    ledger_append.append(tmp_path, "assertions", record(record_id="assertion:test:002"))
    lines = [
        json.loads(line)
        for line in (tmp_path / "assertions.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert lines[0]["prev_sha256"] == ""
    assert lines[1]["prev_sha256"] == lines[0]["chain_sha256"]
    assert (tmp_path / "registry.sqlite").exists()
    assert ledger_append.verify_index(tmp_path) == []
    assert ledger_gate.run_gate(tmp_path, check_nv=False)["passed"] is True


# 3) 行级 hash 链：改写历史行被 BAD_CHAIN 抓住，删首行使后续行 BROKEN_CHAIN
def test_tampered_line_is_caught_by_chain(tmp_path):
    ledger_append.append(tmp_path, "assertions", record())
    ledger_append.append(tmp_path, "assertions", record(record_id="assertion:test:002"))
    path = tmp_path / "assertions.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    tampered = json.loads(lines[0])
    tampered["status"] = "supported"
    path.write_text(
        "\n".join([json.dumps(tampered, ensure_ascii=False)] + lines[1:]) + "\n", encoding="utf-8"
    )
    result = ledger_gate.run_gate(tmp_path, check_nv=False)
    assert result["passed"] is False
    assert "BAD_CHAIN" in result["codes"]


def test_deleting_first_line_breaks_chain(tmp_path):
    ledger_append.append(tmp_path, "assertions", record())
    ledger_append.append(tmp_path, "assertions", record(record_id="assertion:test:002"))
    path = tmp_path / "assertions.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text(lines[1] + "\n", encoding="utf-8")
    result = ledger_gate.run_gate(tmp_path, check_nv=False)
    assert result["passed"] is False
    assert "BROKEN_CHAIN" in result["codes"]


# 4) NV 双向校验：引用未登记、登记未引用都要拦
def test_nv_bidirectional_unregistered(tmp_path):
    root = tmp_path / "root"
    ledger_dir = root / "data" / "registry"
    ledger_append.append(ledger_dir, "not_verified", nv_record("NV-1"))
    write_release(root, ["NV-1", "NV-404"])
    result = ledger_gate.run_gate(ledger_dir, root=root)
    assert result["passed"] is False
    assert result["codes"] == {"NV_UNREGISTERED": 1}


def test_nv_bidirectional_unreferenced(tmp_path):
    root = tmp_path / "root"
    ledger_dir = root / "data" / "registry"
    ledger_append.append(ledger_dir, "not_verified", nv_record("NV-1"))
    write_release(root, [])
    result = ledger_gate.run_gate(ledger_dir, root=root)
    assert result["passed"] is False
    assert result["codes"] == {"NV_UNREFERENCED": 1}


def test_nv_consistency_passes_when_both_sides_agree(tmp_path):
    root = tmp_path / "root"
    ledger_dir = root / "data" / "registry"
    ledger_append.append(ledger_dir, "not_verified", nv_record("NV-1"))
    write_release(root, ["NV-1"])
    result = ledger_gate.run_gate(ledger_dir, root=root)
    assert result["passed"] is True, result


def test_repository_ledger_is_chain_and_index_consistent():
    """仓内真实账本：链自洽、索引同源（索引为本地索引，CI 里由门禁校验 JSONL）。"""
    ledger_dir = ROOT / "data" / "registry"
    for path in sorted(ledger_dir.glob("*.jsonl")):
        assert ledger_append.verify_chain(path) == []
    assert ledger_gate.run_gate(ledger_dir)["passed"] is True


# 5) schema 路由：整车记录校验，未知 record_type 直接拒收
def test_schema_routing_rejects_incomplete_record(tmp_path):
    bad = record()
    bad.pop("taxon_id")
    with pytest.raises(ledger_append.Rejected, match="schema routing"):
        ledger_append.append(tmp_path, "assertions", bad)
    assert not (tmp_path / "assertions.jsonl").exists()


def test_schema_routing_rejects_unknown_record_type(tmp_path):
    with pytest.raises(ledger_append.Rejected, match="no schema route"):
        ledger_append.append(
            tmp_path, "mystery_collection", record(record_type="mystery_collection")
        )


def test_schema_routing_accepts_real_repository_records():
    """仓内真实记录必须能过路由（回归：写入器与 schema 口径一致）。"""
    ledger_dir = ROOT / "data" / "registry"
    for path in sorted(ledger_dir.glob("*.jsonl")):
        for record in ledger_append.read_lines(path):
            assert ledger_append.schema_errors(record, path.stem) == []
