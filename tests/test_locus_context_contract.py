"""G2：跨仓统一的基因/进化上下文信封（producer 侧契约测试）。

三份来源必须逐字段一致（改其一必动其二）：
  1. src/genome_evolution/context.py 的 structural_selfcheck 约束集
  2. schemas/locus_context.schema.json 的 properties.context
  3. schemas/locus_symbol.schema.json（context 体不得与其漂移）
"""

from __future__ import annotations

import importlib.util
import json
import pathlib

import pytest
from jsonschema import Draft202012Validator, ValidationError

ROOT = pathlib.Path(__file__).resolve().parents[1]

ENVELOPE_PATH = ROOT / "schemas" / "locus_context.schema.json"
SYMBOL_PATH = ROOT / "schemas" / "locus_symbol.schema.json"
VERSIONS_PATH = ROOT / "schemas" / "SCHEMA_VERSIONS.json"
IDMAP_PATH = ROOT / "schemas" / "schema_id_map.json"


def _env():
    import sys

    sys.path.insert(0, str(ROOT / "src"))
    import genome_evolution.context as ctx

    return ctx


def _sym():
    import sys

    sys.path.insert(0, str(ROOT / "src"))
    from genome_evolution.symbolizer import LocusInput, symbolize_locus

    return symbolize_locus(
        LocusInput(
            "GRCh38",
            "GCF_000001405.40",
            "9606",
            "chr7",
            140753336,
            "A",
            "T",
            "AAT",
            gc_fraction=0.41,
            platform="ILM",
            umi_mode="duplex",
        )
    )


def _bridge():
    path = ROOT / "integration" / "ctdna_modeling" / "ctdna_bridge.py"
    spec = importlib.util.spec_from_file_location("ctdna_bridge_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _variant(**over):
    rec = {
        "genome_build": "GRCh38",
        "assembly_accession": "GCA_000001405.15",
        "chrom": "chr7",
        "pos": 140753336,
        "ref": "A",
        "alt": "T",
        "platform": "ILM",
        "umi_mode": "duplex",
    }
    rec.update(over)
    return rec


def test_envelope_validates_against_schema():
    env = _env().emit_locus_context(_sym())
    Draft202012Validator(json.loads(ENVELOPE_PATH.read_text("utf-8"))).validate(env)


def test_context_body_locked_to_locus_symbol():
    """防漂移锁：信封的 context 体必须与 locus_symbol.schema.json 逐字段相等。"""
    env_schema = json.loads(ENVELOPE_PATH.read_text("utf-8"))
    sym_schema = json.loads(SYMBOL_PATH.read_text("utf-8"))
    ctx = env_schema["properties"]["context"]
    assert ctx["required"] == sym_schema["required"]
    assert ctx["properties"] == sym_schema["properties"]
    assert ctx["additionalProperties"] is False


def test_dynamic_context_explicitly_rejected():
    """集成边界：clonality / chip_status / copy_number / chromatin_state
    不得进入永久 locus 属性 —— additionalProperties:false 必须真的拒绝。"""
    env = _env().emit_locus_context(_sym())
    for banned in ("clonality", "chip_status", "copy_number", "chromatin_state"):
        bad = json.loads(json.dumps(env))
        bad["context"][banned] = "high"
        with pytest.raises(ValidationError):
            Draft202012Validator(json.loads(ENVELOPE_PATH.read_text("utf-8"))).validate(bad)


def test_structural_selfcheck_zero_dep():
    ctx = _env()
    env = ctx.emit_locus_context(_sym())
    assert ctx.structural_selfcheck(env) == []

    broken = json.loads(json.dumps(env))
    broken["context"]["clonality"] = "high"  # 契约外字段
    msgs = ctx.structural_selfcheck(broken)
    assert any("契约外字段" in m for m in msgs)

    broken = json.loads(json.dumps(env))
    del broken["context"]["locus_id"]  # 缺必填
    assert any("缺契约必填字段" in m for m in ctx.structural_selfcheck(broken))

    broken = json.loads(json.dumps(env))
    broken["context"]["repeat_status"] = "low"  # 枚举外
    assert any("不在枚举" in m for m in ctx.structural_selfcheck(broken))

    broken = json.loads(json.dumps(env))
    broken["context"]["mappability_score"] = 1.5  # 越区间
    assert any("超出 [0,1]" in m for m in ctx.structural_selfcheck(broken))

    broken = json.loads(json.dumps(env))
    broken["schema_version"] = "9.9.9"
    assert any("schema_version" in m for m in ctx.structural_selfcheck(broken))


def test_registration_consistency():
    """镜像 schema_gate 的 C2/C3/C4：$id、schema_id_map、版本登记三处一致。"""
    schema = json.loads(ENVELOPE_PATH.read_text("utf-8"))
    versions = json.loads(VERSIONS_PATH.read_text("utf-8"))
    idmap = json.loads(IDMAP_PATH.read_text("utf-8"))

    name = ENVELOPE_PATH.name
    assert schema["$id"] == versions["schema_id_prefix"] + name  # C2
    assert idmap["entries"][schema["$id"]] == "schemas/" + name  # C3
    assert versions["schema_versions"][name] == _env().CONTEXT_SCHEMA_VERSION
    assert name in versions["records"]  # C1


def test_bundle_version_not_broken():
    """C5：单文件版本 ≤ bundle 版本（genome_evolution_schema 仍为 1.0.1）。"""
    versions = json.loads(VERSIONS_PATH.read_text("utf-8"))
    assert versions["schema_versions"]["locus_context.schema.json"] == "1.0.0"
    assert tuple(int(x) for x in versions["genome_evolution_schema"].split(".")) >= (1, 0, 0)


def test_bridge_emits_contract_envelope():
    out = _bridge().add_locus_context(_variant(trinucleotide_context="AAT"))
    env = out["locus_context_contract"]
    assert env["schema_version"] == _env().CONTEXT_SCHEMA_VERSION
    # 兼容视图与契约视图是同一份数据的两种投影，不得各自漂移
    assert {k: v for k, v in env["context"].items()} == out["locus_context"]
    Draft202012Validator(json.loads(ENVELOPE_PATH.read_text("utf-8"))).validate(env)


def test_emit_is_deterministic_and_does_not_mutate():
    sym = _sym()
    env1 = _env().emit_locus_context(sym)
    env2 = _env().emit_locus_context(sym)
    assert env1 == env2
    assert env1["context"]["schema_fingerprint"] == sym.schema_fingerprint
