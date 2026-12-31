"""G2：跨仓统一的基因/进化上下文信封。

桥接层（integration/ctdna_modeling/ctdna_bridge.py）此前直接输出
``sym.__dict__``——自述（schema_version / schema_fingerprint 字段）是有的，
但没有一份外部可校验的契约：消费方无法验证自己拿到的东西符合约定。

本模块输出 ``schemas/locus_context.schema.json``（v1.0.0）定义的信封::

    {"schema_version": "1.0.0", "context": {<SymbolizedLocus 字段>}}

运行时零第三方依赖：``structural_selfcheck`` 用纯 stdlib 复刻 Schema 的
required / additionalProperties / enum / 数值区间四类约束；jsonschema 的
正式校验在测试与 CI 中执行（见 tests/test_locus_context_contract.py）。
"""

from __future__ import annotations

import dataclasses

from .symbolizer import SymbolizedLocus

CONTEXT_SCHEMA_VERSION = "1.0.0"

# 与 schemas/locus_context.schema.json 的 properties.context 保持逐字段一致；
# tests/test_locus_context_contract.py 对三份来源（本文件、Schema 文件、
# locus_symbol.schema.json）做集合互检，改其一必动其二。
_ENUMS = {
    "mutation_class": {"SBS", "SBS_UNKNOWN_CONTEXT", "INDEL", "MNV_OR_COMPLEX", "UNKNOWN"},
    "repeat_status": {"repeat", "non_repeat", "unknown"},
    "umi_mode": {"none", "single_strand", "duplex", "unknown"},
}
_UNIT_INTERVAL = ("gc_fraction", "mappability_score")
_STRINGS = frozenset(
    {
        "locus_id",
        "genome_build",
        "assembly_accession",
        "taxon_id",
        "cpg_context",
        "platform",
        "library_chemistry",
        "read_orientation",
        "schema_version",
        "schema_fingerprint",
    }
)
_NULLABLE_NUMBERS = frozenset({"sbs96"})  # type: string|null
_FIELDS = frozenset(_ENUMS) | frozenset(_UNIT_INTERVAL) | _STRINGS | _NULLABLE_NUMBERS


def emit_locus_context(sym: SymbolizedLocus) -> dict:
    """从 SymbolizedLocus 产出契约信封。不做任何补值与改写。"""
    return {"schema_version": CONTEXT_SCHEMA_VERSION, "context": dataclasses.asdict(sym)}


def structural_selfcheck(envelope: dict) -> list[str]:
    """零依赖校验：返回违规列表（空 = 通过）。

    刻意不抛异常：调用方（桥接层）把违规列表附在审计输出里，由上游决定去留，
    避免校验器本身成为静默丢数据的另一个地方。
    """
    bad: list[str] = []
    if not isinstance(envelope, dict):
        return ["envelope 不是 object"]
    if set(envelope) != {"schema_version", "context"}:
        bad.append(f"envelope 字段集 != {{schema_version, context}}: {sorted(envelope)}")
        return bad
    if envelope["schema_version"] != CONTEXT_SCHEMA_VERSION:
        bad.append(f"schema_version={envelope['schema_version']!r} != {CONTEXT_SCHEMA_VERSION!r}")
    cx = envelope["context"]
    if not isinstance(cx, dict):
        bad.append("context 不是 object")
        return bad
    extra = sorted(set(cx) - _FIELDS)
    missing = sorted(_FIELDS - set(cx))
    if extra:
        bad.append(f"context 出现契约外字段（动态语境必须显式拒绝）: {extra}")
    if missing:
        bad.append(f"context 缺契约必填字段: {missing}")
    for f, allowed in _ENUMS.items():
        if f in cx and cx[f] not in allowed:
            bad.append(f"{f}={cx[f]!r} 不在枚举 {sorted(allowed)}")
    for f in _UNIT_INTERVAL:
        v = cx.get(f)
        if v is None:
            continue
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            bad.append(f"{f}={v!r} 不是数值")
        elif not 0.0 <= v <= 1.0:
            bad.append(f"{f}={v!r} 超出 [0,1]")
    for f in _STRINGS:
        if f in cx and not isinstance(cx[f], str):
            bad.append(f"{f}={cx[f]!r} 不是字符串")
    for f in _NULLABLE_NUMBERS:
        if f in cx and cx[f] is not None and not isinstance(cx[f], str):
            bad.append(f"{f}={cx[f]!r} 不是 string|null")
    return bad
