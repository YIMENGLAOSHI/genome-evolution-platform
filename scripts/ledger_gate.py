#!/usr/bin/env python3
"""G4 账本门（M3 第一组）：只读校验 JSONL 账本的六类结构性违规。

覆盖 `ARCHITECTURE_cross_species_evidence_infra.md` §5.1 G4 的前六行，全部是
「同一批 JSONL 内部就能判死」的检查；NV 登记册双向校验、行 hash 链、
`record_type/schema_version` 必填等留给后续小组。

判据（每条违规都有稳定 code，供测试与 PR 报告引用）：

| code | 含义 |
|---|---|
| `DOWNGRADE_OVERWRITE` | 同 `record_id` 被改写成更低状态（降级须新增 `supersedes` 记录） |
| `DUPLICATE_RECORD_ID` | 同 `record_id` 内容不同（追加式被破坏） |
| `DUPLICATE_RECORD` | 同一记录被原样重复追加 |
| `ILLEGAL_TRANSITION` | `supersedes` 链上的状态迁移不在 §2.3 允许的边内 |
| `DANGLING_SUPERSEDES` | `supersedes` 指向不存在的记录 |
| `PSEUDO_INDEPENDENCE` | `supported+` 的多个独立组实际同源（`source_uri` 折叠后 < 2） |
| `EVENT_EVIDENCE_GATE` | `supported+` 事件未通过 `models.events` 的证据门槛 |
| `MISSING_PROVENANCE` | 断言类记录缺 `provenance_ref` |
| `DANGLING_PROVENANCE` | `provenance_ref` 指向不存在的 provenance |
| `BAD_PROVENANCE` | provenance 记录字段不合法 |
| `BAD_JSONL` / `MISSING_RECORD_ID` / `UNKNOWN_EVENT_TYPE` | 结构性问题 |
| `MISSING_CHAIN` / `BAD_CHAIN` / `BROKEN_CHAIN` | 行级 hash 链缺失、内容摘要不符、前向指针断裂 |
| `NV_INVALID` / `NV_UNREGISTERED` / `NV_UNREFERENCED` | NV 字段不全，或与 release.json 双向不一致 |

用法
----
    python3 scripts/ledger_gate.py --strict            # 默认扫 data/registry/
    python3 scripts/ledger_gate.py --strict --json     # CI：机器可读
    python3 scripts/ledger_gate.py --ledger-dir tests/fixtures/ledger_gate/valid

退出码：0 = 通过（含「账本为空」的 skip）；1 = 有违规；2 = 环境错误（目录缺失）。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from genome_evolution.evidence import validate_provenance  # noqa: E402
from genome_evolution.ids import canonical_json  # noqa: E402
from genome_evolution.models.events import EVENT_TYPES, assess_event  # noqa: E402

PROVENANCE_COLLECTION = "provenance"
NOT_VERIFIED_COLLECTION = "not_verified"
# 断言类集合必须有 provenance_ref（registry 快照类不在此列，留给后续小组）。
ASSERTION_COLLECTIONS = {"events", "assertions", "interactions", "observations"}
EVENT_COLLECTIONS = {"events"}
NV_REQUIRED_KEYS = ("id", "statement", "reason", "owner")

STATUS_RANK = {"candidate": 0, "uncertain": 1, "rejected": 1, "supported": 2, "validated": 3}
ALLOWED_TRANSITIONS = {
    "candidate": {"supported", "uncertain", "rejected"},
    "supported": {"validated", "rejected"},
    "validated": set(),
    "rejected": set(),
    "uncertain": set(),
}
REQUIRED_EVENT_KEYS = ("event_id", "event_type", "taxon_scope", "time_scope", "method", "status")


def load_collection(path: Path) -> tuple[list[dict], list[dict]]:
    """返回 (记录列表, 解析违规列表)；坏行不参与后续检查，但会让门失败。"""
    records, problems = [], []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            problems.append(
                violation("BAD_JSONL", path.stem, None, f"{path.name}:{lineno} {exc.msg}")
            )
            continue
        if not isinstance(obj, dict):
            problems.append(
                violation("BAD_JSONL", path.stem, None, f"{path.name}:{lineno} 不是 JSON 对象")
            )
            continue
        records.append(obj)
    return records, problems


def violation(code: str, collection: str, record_id: str | None, detail: str) -> dict:
    return {"code": code, "collection": collection, "record_id": record_id, "detail": detail}


def is_test_record(record: dict) -> bool:
    """测试记录判定：event_id / record_id 含 'TEST'（大小写）。
    测试记录写入了生产账本（append-only 不可删），在计数、门限、统计里一律排除，
    但哈希链不破坏（check_chain 仍包含）。"""
    rid = record.get("record_id", "") or record.get("event_id", "")
    return "TEST" in rid.upper()


def check_duplicates(collection: str, records: list[dict]) -> list[dict]:
    """同 record_id 重复：原样重复 ≠ 内容改写；状态下降单独记降级覆写。"""
    problems = []
    seen: dict[str, dict] = {}
    for record in records:
        record_id = record.get("record_id")
        if not record_id:
            problems.append(violation("MISSING_RECORD_ID", collection, None, "记录缺少 record_id"))
            continue
        if record_id not in seen:
            seen[record_id] = record
            continue
        previous = seen[record_id]
        if canonical_json(previous) == canonical_json(record):
            problems.append(
                violation("DUPLICATE_RECORD", collection, record_id, "同一记录被重复追加")
            )
            continue
        old_status, new_status = previous.get("status"), record.get("status")
        if (
            old_status in STATUS_RANK
            and new_status in STATUS_RANK
            and STATUS_RANK[new_status] < STATUS_RANK[old_status]
        ):
            problems.append(
                violation(
                    "DOWNGRADE_OVERWRITE",
                    collection,
                    record_id,
                    f"状态被覆写降级 {old_status} -> {new_status}；降级须新增 supersedes 记录",
                )
            )
        else:
            problems.append(
                violation("DUPLICATE_RECORD_ID", collection, record_id, "同 record_id 内容不同")
            )
    return problems


def check_supersedes(collection: str, records: list[dict]) -> list[dict]:
    problems = []
    by_id = {r["record_id"]: r for r in records if r.get("record_id")}
    for record in records:
        old_id = record.get("supersedes")
        if not old_id:
            continue
        old = by_id.get(old_id)
        if old is None:
            problems.append(
                violation(
                    "DANGLING_SUPERSEDES",
                    collection,
                    record.get("record_id"),
                    f"supersedes 指向 {old_id}",
                )
            )
            continue
        old_status, new_status = old.get("status"), record.get("status")
        if old_status not in STATUS_RANK or new_status not in STATUS_RANK:
            continue
        if new_status not in ALLOWED_TRANSITIONS.get(old_status, set()):
            problems.append(
                violation(
                    "ILLEGAL_TRANSITION",
                    collection,
                    record.get("record_id"),
                    f"{old_id}: {old_status} -> {new_status} 不在允许边内",
                )
            )
    return problems


def independence_signature(evidence: dict) -> str:
    """独立性指纹取「原始数据来源」，不看 independence_group 的自称。"""
    source = (
        str(evidence.get("source_uri") or evidence.get("independence_group") or "").strip().lower()
    )
    return source.rstrip("/")


def check_event(record: dict, collection: str) -> list[dict]:
    problems = []
    record_id = record.get("record_id")
    if record.get("event_type") not in EVENT_TYPES:
        problems.append(
            violation(
                "UNKNOWN_EVENT_TYPE",
                collection,
                record_id,
                f"未知 event_type: {record.get('event_type')}",
            )
        )
    missing = [k for k in REQUIRED_EVENT_KEYS if not record.get(k)]
    if missing:
        problems.append(
            violation("EVENT_EVIDENCE_GATE", collection, record_id, f"缺少字段 {missing}")
        )
        return problems

    status = record.get("status")
    if status not in {"supported", "validated"}:
        return problems

    for detail in assess_event(record)["problems"]:
        problems.append(violation("EVENT_EVIDENCE_GATE", collection, record_id, detail))

    groups = {
        e.get("independence_group")
        for e in record.get("evidence") or []
        if e.get("independence_group")
    }
    sources = {
        independence_signature(e) for e in record.get("evidence") or [] if independence_signature(e)
    }
    if len(groups) >= 2 and len(sources) < 2:
        problems.append(
            violation(
                "PSEUDO_INDEPENDENCE",
                collection,
                record_id,
                f"独立组 {len(groups)} 个但数据源只有 {len(sources)} 个：同一数据集的镜像不算两组",
            )
        )
    return problems


def check_provenance_refs(
    records: list[dict], collection: str, provenance_ids: set[str]
) -> list[dict]:
    problems = []
    if collection not in ASSERTION_COLLECTIONS:
        return problems
    for record in records:
        ref = record.get("provenance_ref")
        if not ref:
            problems.append(
                violation(
                    "MISSING_PROVENANCE",
                    collection,
                    record.get("record_id"),
                    "断言类记录必须有 provenance_ref",
                )
            )
        elif ref not in provenance_ids:
            problems.append(
                violation(
                    "DANGLING_PROVENANCE",
                    collection,
                    record.get("record_id"),
                    f"provenance_ref 指向 {ref}",
                )
            )
    return problems


def check_chain(collection: str, records: list[dict]) -> list[dict]:
    """行级 hash 链：`content_sha256` 覆盖载荷，`prev_sha256` 指向前一行的内容摘要。"""
    problems = []
    previous = ""
    for lineno, record in enumerate(records, start=1):
        record_id = record.get("record_id")
        if not record.get("chain_sha256") or record.get("prev_sha256") is None:
            problems.append(
                violation("MISSING_CHAIN", collection, record_id, f"第 {lineno} 行缺少链字段")
            )
        else:
            if payload_sha256(record) != record["chain_sha256"]:
                problems.append(
                    violation(
                        "BAD_CHAIN", collection, record_id, f"第 {lineno} 行 chain_sha256 不一致"
                    )
                )
            if record["prev_sha256"] != previous:
                problems.append(
                    violation(
                        "BROKEN_CHAIN", collection, record_id, f"第 {lineno} 行 prev_sha256 断裂"
                    )
                )
        previous = record.get("chain_sha256", "")
    return problems


def payload_sha256(record: dict) -> str:
    payload = {k: v for k, v in record.items() if k not in {"chain_sha256", "prev_sha256"}}
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def check_not_verified(records: list[dict], root: Path) -> list[dict]:
    """NV 登记册 ↔ 各 release.json 的 `not_verified` 双向校验。"""
    problems = []
    registered: set[str] = set()
    for record in records:
        missing = [key for key in NV_REQUIRED_KEYS if not record.get(key)]
        if missing:
            problems.append(
                violation(
                    "NV_INVALID",
                    NOT_VERIFIED_COLLECTION,
                    record.get("record_id"),
                    f"缺少 {missing}",
                )
            )
        if record.get("id"):
            registered.add(record["id"])

    referenced: set[str] = set()
    for path in sorted((root / "results").glob("phase*/**/release.json")):
        try:
            release = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(violation("BAD_JSONL", "release", None, f"{path}: {exc.msg}"))
            continue
        for item in release.get("not_verified") or []:
            nv_id = item.get("id") if isinstance(item, dict) else item
            if nv_id:
                referenced.add(nv_id)

    for nv_id in sorted(referenced - registered):
        problems.append(
            violation(
                "NV_UNREGISTERED", NOT_VERIFIED_COLLECTION, nv_id, "release 引用了未登记的 NV"
            )
        )
    for nv_id in sorted(registered - referenced):
        problems.append(
            violation(
                "NV_UNREFERENCED", NOT_VERIFIED_COLLECTION, nv_id, "NV 已登记但没有 release 引用"
            )
        )
    return problems


def check_provenance_records(records: list[dict]) -> list[dict]:
    problems = []
    for record in records:
        record_id = record.get("record_id")
        try:
            validate_provenance(dict(record))
        except ValueError as exc:
            problems.append(violation("BAD_PROVENANCE", PROVENANCE_COLLECTION, record_id, str(exc)))
            continue
        # REDISTRIBUTION_OVERCLAIM 已迁至 G7（data_policy_gate），按产物级判定。
    return problems


def run_gate(ledger_dir: Path, root: Path | None = None, check_nv: bool = True) -> dict:
    root = root or REPO_ROOT
    collections = (
        {path.stem: path for path in sorted(ledger_dir.glob("*.jsonl")) if path.is_file()}
        if ledger_dir.is_dir()
        else {}
    )
    parsed: dict[str, list[dict]] = {}
    problems: list[dict] = []
    for name, path in collections.items():
        records, line_problems = load_collection(path)
        parsed[name] = records
        problems.extend(line_problems)

    provenance_ids = {
        r["record_id"] for r in parsed.get(PROVENANCE_COLLECTION, []) if r.get("record_id")
    }
    for name, records in parsed.items():
        problems.extend(check_duplicates(name, records))
        problems.extend(check_supersedes(name, records))
        problems.extend(check_chain(name, records))
        problems.extend(check_provenance_refs(records, name, provenance_ids))
        if name in EVENT_COLLECTIONS:
            for record in records:
                problems.extend(check_event(record, name))
        if name == PROVENANCE_COLLECTION:
            problems.extend(check_provenance_records(records))
    # NV 双向校验只在账本目录本身带 NV 集合时执行；局部 fixture 不扫仓库 release。
    if check_nv and NOT_VERIFIED_COLLECTION in parsed:
        problems.extend(check_not_verified(parsed[NOT_VERIFIED_COLLECTION], root))

    total = sum(len(records) for records in parsed.values())
    codes: dict[str, int] = {}
    for problem in problems:
        codes[problem["code"]] = codes.get(problem["code"], 0) + 1
    status = "fail" if problems else ("skip" if total == 0 else "pass")
    try:
        # 必须 as_posix()：这个字段被 ledger_gate.fingerprint() 连同整个载荷一起
        # 哈希写进 results/**/release.json 的 gates[]，`str()` 在 Windows 上给出
        # `data\registry`、Linux 给出 `data/registry`，指纹因此被平台钉死——
        # 实测后果：CI(run #66) 的 G1b 对全部六个 phase 报 DRIFT。
        shown = ledger_dir.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        shown = ledger_dir.as_posix()
    return {
        "gate_id": "G4_ledger",
        "ledger_dir": shown,
        "status": status,
        "passed": status != "fail",
        "collections": {
            name: sum(1 for r in records if not is_test_record(r))
            for name, records in parsed.items()
        },
        "records": total,
        "codes": codes,
        "violations": problems,
        "note": "账本为空时记为 skip，不伪装成 pass" if status == "skip" else None,
    }


def fingerprint(result: dict) -> str:
    """G4 契约指纹：生成器写进 release.json.gates，validate_release 复算比对。"""
    payload = json.dumps(result, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger-dir", default=str(REPO_ROOT / "data" / "registry"))
    parser.add_argument("--strict", action="store_true", help="任何违规即退出码 1（默认行为）")
    parser.add_argument("--json", action="store_true", help="输出机器可读结果")
    args = parser.parse_args()

    ledger_dir = Path(args.ledger_dir)
    if not ledger_dir.is_dir():
        print(f"missing ledger dir: {ledger_dir}", file=sys.stderr)
        return 2
    result = run_gate(ledger_dir)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(
            f"{result['status'].upper()}: G4 账本门 {result['ledger_dir']} "
            f"collections={result['collections']} records={result['records']} "
            f"codes={result['codes']}"
        )
        for problem in result["violations"]:
            print(
                f"  {problem['code']} {problem['collection']}:{problem['record_id']} "
                f"{problem['detail']}"
            )
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
