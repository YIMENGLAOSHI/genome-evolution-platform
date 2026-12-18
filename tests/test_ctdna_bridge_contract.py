"""ctDNA consumer 契约测试（producer 侧）。

锁定 `integration/ctdna_modeling/ctdna_bridge.add_locus_context` 的输出字段，
避免下游（ctdna-modeling 的 locus_context_consumer）在字段层面被动破坏。
"""

from __future__ import annotations

import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]

CONTRACT_KEYS = (
    "locus_id",
    "genome_build",
    "assembly_accession",
    "taxon_id",
    "mutation_class",
    "sbs96",
    "cpg_context",
    "gc_fraction",
    "repeat_status",
    "mappability_score",
    "platform",
    "library_chemistry",
    "umi_mode",
    "read_orientation",
    "schema_version",
    "schema_fingerprint",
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


def test_contract_keys_present():
    out = _bridge().add_locus_context(_variant())
    assert set(CONTRACT_KEYS) <= set(out["locus_context"])
    assert out["locus_context"]["taxon_id"] == "9606"


def test_unknown_context_not_fabricated():
    out = _bridge().add_locus_context(_variant())
    ctx = out["locus_context"]
    assert ctx["sbs96"] is None
    assert ctx["mutation_class"].startswith("SBS_UNKNOWN")


def test_input_not_mutated():
    rec = _variant()
    _bridge().add_locus_context(rec)
    assert "locus_context" not in rec


def test_sbs96_when_context_given():
    # A>T 在 SBS96 中按嘧啶折叠为 T>A：上下文 AAT 的左侧为 A、右侧为 T
    out = _bridge().add_locus_context(_variant(trinucleotide_context="AAT"))
    assert out["locus_context"]["sbs96"] == "A[T>A]T"
