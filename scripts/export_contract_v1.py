#!/usr/bin/env python3
"""导出 contract v1 五文件到 `exports/ctdna_contract_v1/`（只读源数据，不改 results/）。

五文件（字段名/类型/顺序以本脚本常量为准）：
    contract.json              契约版本、三版本号、字段白名单、禁用键、结构指纹
    locus_context.jsonl        每 locus 一行（本轮 0 行：坐标由 consumer 传入）
    evidence_projection.csv    6 列台账投影（本轮 0 行：账本尚无 events 记录）
    prior_bundle.json          先验条目（本轮来自 phase4 可追踪性）
    manifest.json              逐文件 sha256 / 记录数 / 生成 run_id

确定性：所有版本号与 run_id 取常量或仓库现状，无时间戳；
`--check` 与磁盘逐字节比对，供 CI 漂移检测。
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXPORT_DIR = ROOT / "exports" / "ctdna_contract_v1"

CONTRACT_VERSION = "ctdna_contract_v1"
GENERATED_RUN_ID = "run:contract:export-2026-12-19"
PINS_PATH = ROOT / "scripts" / "consumer_pins.json"


def load_consumer_pins() -> dict:
    return json.loads(PINS_PATH.read_text(encoding="utf-8"))


def consumer_expected_head(consumer_id: str = "ctdna-modeling") -> str:
    pins = load_consumer_pins()
    pin = pins["consumers"].get(consumer_id)
    if pin is None:
        raise SystemExit(f"consumer_pins.json 缺 consumer_id={consumer_id!r}")
    return pin["expected_head_short"]


MIN_CONSUMER_COMMIT = consumer_expected_head()

LOCUS_FIELDS = [
    "locus_id",
    "taxon_id",
    "assembly_accession",
    "sequence_id",
    "position_1based",
    "ref",
    "alt",
    "mutation_class",
    "sbs96",
    "cpg_context",
    "gc_fraction",
    "repeat_status",
    "mappability_score",
    "schema_version",
    "schema_fingerprint",
]

LOCUS_TYPES = {
    "locus_id": "string",
    "taxon_id": "string",
    "assembly_accession": "string",
    "sequence_id": "string",
    "position_1based": "integer",
    "ref": "string",
    "alt": "string",
    "mutation_class": "string",
    "sbs96": "string",
    "cpg_context": "string",
    "gc_fraction": "number|null",
    "repeat_status": "string",
    "mappability_score": "number|null",
    "schema_version": "string",
    "schema_fingerprint": "string",
}

EVIDENCE_COLUMNS = ["id", "statement", "level", "anchor", "scope", "forbids"]

PRIOR_FIELDS = [
    "prior_id",
    "prior_kind",
    "subject",
    "value",
    "strength",
    "grade",
    "independence_group",
    "applies_to",
    "limitations",
    "not_valid_for",
    "provenance_ref",
]

FIELD_POLICY = [
    {
        "name": f,
        "source": "symbolizer" if f != "taxon_id" else "registry.taxa",
        "grade_cap": "computed",
        "echoed": False,
        "direction": "in",
    }
    for f in LOCUS_FIELDS
]

FORBIDDEN_KEYS = [
    "clone",
    "chip",
    "clonality",
    "copy_number",
    "multiplicity",
    "chromatin",
    "alt_reads",
    "depth",
    "vaf",
    "day",
    "patient",
    "patient_id",
]

FILES = [
    "contract.json",
    "locus_context.jsonl",
    "evidence_projection.csv",
    "prior_bundle.json",
    "manifest.json",
]


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def pkg_version() -> str:
    for line in (ROOT / "pyproject.toml").read_text(encoding="utf-8").splitlines():
        if line.startswith("version"):
            return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit("pyproject.toml 缺 version")


def schema_version() -> str:
    data = json.loads((ROOT / "schemas" / "SCHEMA_VERSIONS.json").read_text(encoding="utf-8"))
    return data["genome_evolution_schema"]


def release_id() -> str:
    data = json.loads((ROOT / "results" / "release.json").read_text(encoding="utf-8"))
    return data["release_id"]


def schema_fingerprint() -> str:
    sys.path.insert(0, str(ROOT / "scripts"))
    import schema_gate

    return schema_gate.schema_digest(schema_gate.schema_paths(ROOT))


def structure_fingerprint() -> str:
    payload = {
        "locus_fields": LOCUS_FIELDS,
        "locus_types": LOCUS_TYPES,
        "evidence_columns": EVIDENCE_COLUMNS,
        "prior_fields": PRIOR_FIELDS,
        "field_policy": FIELD_POLICY,
        "files": FILES,
    }
    return "sha256:" + sha256_bytes(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    )


def _load_event_independence_groups() -> dict[str, set[str]]:
    """从 events.jsonl 聚合 {gene_symbol → set[independence_group]}。

    排除测试记录（record_id/event_id 含 TEST），不破坏哈希链。
    返回空 dict 如果 events.jsonl 不存在或全为测试记录。
    """
    events_path = ROOT / "data" / "registry" / "events.jsonl"
    if not events_path.is_file():
        return {}
    groups: dict[str, set[str]] = {}
    for line in events_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            evt = json.loads(line)
        except json.JSONDecodeError:
            continue
        eid = evt.get("event_id", "")
        if "TEST" in eid.upper():
            continue
        # gene symbol: event:trackability:ensembl:{SYM} 或 event:trackability:{SYM}
        parts = eid.split(":")
        sym = parts[-1] if parts else ""
        if not sym:
            continue
        for ev in evt.get("evidence", []):
            ig = ev.get("independence_group", "")
            if ig:
                groups.setdefault(sym, set()).add(ig)
    return groups


def _grade_for_groups(groups: set[str]) -> str:
    """先验等级判定：

    规则（仓库审计门限 A）：
    - independence_group 去重后 ≥ 2 组 → supported
    - 只有 1 组 → computed
    - 0 组 → computed（保底）

    阈值出处：论文 §2.2 审计框架、§4.1 三组审计门限。
    externally_validated 需要独立实验/临床数据，当前全部先验均未达到，本函数不输出。
    """
    return "supported" if len(groups) >= 2 else "computed"


def build_priors() -> list[dict]:
    """从 phase4 可追踪性产物 + events.jsonl 独立证据聚合生成先验。

    grade 与 independence_group 按账本 events 记录动态重算（不再硬写 computed + oma）。
    重算规则见 _grade_for_groups()。
    """
    event_groups = _load_event_independence_groups()
    source = (
        ROOT
        / "results"
        / "phase4_driver_trackability"
        / "R-2026-12-17.1"
        / "artifacts"
        / "trackability.csv"
    )
    priors: list[dict] = []
    with source.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            gene = row["gene"]
            hits = int(row["n_model_species_hit"])
            trackable = row["trackable"] == "yes"

            groups = event_groups.get(gene, set())
            grade = _grade_for_groups(groups)
            ig_field = "+".join(sorted(groups)) if groups else "oma"

            priors.append(
                {
                    "prior_id": f"trackability:{gene}",
                    "prior_kind": "trackability",
                    "subject": {
                        "taxon_id": "ncbi:9606",
                        "family_id": f"uniprot:{row['uniprot']}",
                    },
                    "value": {
                        "categorical": "trackable" if trackable else "not_trackable",
                        "quantitative": {
                            "metric": "model_species_hit",
                            "value": hits,
                            "max": 9,
                        },
                    },
                    "strength": {
                        "value": int(row["n_species"]),
                        "scale": "ortholog_species_count",
                        "method": "oma_precomputed_orthology",
                        "source_release": release_id(),
                    },
                    "grade": grade,
                    "independence_group": ig_field,
                    "applies_to": {"lineage": "eutheria", "taxon_scope": "model_species"},
                    "limitations": [
                        "仅反映 OMA 预计算同源分组的存在性",
                        "未考虑组装质量与基因组注释差异",
                    ],
                    "not_valid_for": [
                        "detection_performance",
                        "patient_classification",
                        "clinical_causality",
                    ],
                    "provenance_ref": "provenance:oma:phase3:2026-12-17",
                }
            )
    return priors


def build(consumer_head_override: str | None = None) -> dict[str, bytes]:
    fingerprint = schema_fingerprint()
    priors = build_priors()
    contract = {
        "contract_version": CONTRACT_VERSION,
        "contract_structure_fingerprint": structure_fingerprint(),
        "pkg_version": pkg_version(),
        "schema_version": schema_version(),
        "release_id": release_id(),
        "generated_by": "scripts/export_contract_v1.py",
        "generated_run_id": GENERATED_RUN_ID,
        "min_consumer_id": "ctdna-modeling",
        "min_consumer_commit": consumer_head_override or MIN_CONSUMER_COMMIT,
        "consumer_pins_commit": MIN_CONSUMER_COMMIT,
        "schema_fingerprint": fingerprint,
        "locus_fields": LOCUS_FIELDS,
        "locus_types": LOCUS_TYPES,
        "evidence_columns": EVIDENCE_COLUMNS,
        "prior_fields": PRIOR_FIELDS,
        "field_policy": FIELD_POLICY,
        "forbidden_keys": FORBIDDEN_KEYS,
        "files": FILES,
        "status": {
            "locus_context": "empty_pending_consumer_input",
            "evidence_projection": "empty_pending_ledger_records",
            "prior_bundle": "populated_from_phase4_trackability",
        },
        "licenses": {
            "release_scope": "in_repo_only",
            "prior_bundle": "OMA research-use only (no redistribution)",
        },
    }
    contract_bytes = (json.dumps(contract, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    locus_bytes = b""  # 0 行
    # evidence_projection.csv：若 events 账本已实例化，从 events + prior_bundle 投影；
    # 否则只写表头（legacy 行为）。判断 events.jsonl 非空即可——即使只有 1 条也投影。
    events_jsonl_path = ROOT / "data" / "registry" / "events.jsonl"
    if events_jsonl_path.is_file():
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            from project_evidence_from_events import iterate_projections  # noqa: E402

            proj_rows = iterate_projections()
        except Exception as exc:
            msg = f"[export] event projection failed ({exc}); falling back to empty"
            print(msg, file=sys.stderr)
            proj_rows = []
    else:
        proj_rows = []
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(EVIDENCE_COLUMNS)
    for row in proj_rows:
        writer.writerow([row[c] for c in EVIDENCE_COLUMNS])
    evidence_bytes = buffer.getvalue().encode("utf-8")

    prior_bytes = (
        json.dumps(
            {"contract_version": CONTRACT_VERSION, "priors": priors},
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    ).encode("utf-8")

    manifest = {
        "contract_version": CONTRACT_VERSION,
        "generated_run_id": GENERATED_RUN_ID,
        "files": [
            {"path": "contract.json", "sha256": None, "records": 1},
            {
                "path": "locus_context.jsonl",
                "sha256": sha256_bytes(locus_bytes),
                "records": 0,
            },
            {
                "path": "evidence_projection.csv",
                "sha256": sha256_bytes(evidence_bytes),
                "records": len(proj_rows),
            },
            {
                "path": "prior_bundle.json",
                "sha256": sha256_bytes(prior_bytes),
                "records": len(priors),
            },
            {"path": "manifest.json", "sha256": None, "records": 1},
        ],
    }
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    return {
        "contract.json": contract_bytes,
        "locus_context.jsonl": locus_bytes,
        "evidence_projection.csv": evidence_bytes,
        "prior_bundle.json": prior_bytes,
        "manifest.json": manifest_bytes,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="导出 contract v1 五文件")
    parser.add_argument("--check", action="store_true", help="只校验，不写文件")
    parser.add_argument(
        "--consumer-head",
        help="覆盖 min_consumer_commit（用于重放历史 pin 或临时固定）",
    )
    args = parser.parse_args(argv)

    payload = build(getattr(args, "consumer_head", None))
    drift = []
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    for name, content in payload.items():
        target = EXPORT_DIR / name
        if args.check:
            if not target.is_file() or target.read_bytes() != content:
                drift.append(name)
        else:
            target.write_bytes(content)
    if args.check:
        if drift:
            print(f"FAIL: contract 导出漂移：{sorted(drift)}")
            return 1
        print(f"PASS: contract v1 五文件与生成结果一致（{EXPORT_DIR.relative_to(ROOT)}）")
        return 0
    print(f"WROTE: {len(payload)} files -> {EXPORT_DIR.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
