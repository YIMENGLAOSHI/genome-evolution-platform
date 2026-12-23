#!/usr/bin/env python3
"""账本唯一写入入口（M3 第二组）：JSONL 权威 + SQLite 索引同源。

设计要点
--------
- **单一写入口**：所有账本记录都从这里写，禁止手写 `data/registry/*.jsonl`。
- **强制信封**：`record_id` / `record_type` / `schema_version` / `provenance_ref` /
  `producer_run_id` / `created_utc` 缺一即拒收（`provenance` 集合自身不需要
  `provenance_ref`，它是信任链的根）。
- **追加式 + 行级 hash 链**：每行写入 `chain_sha256`（载荷规范化后的 sha256；
  不复用 provenance 自己的 `content_sha256`）与 `prev_sha256`（上一行的 `chain_sha256`，
  首行为空串）。删改中间行会让后续行的 `prev_sha256` 对不上，由 `ledger_gate.py` 发现。
- **同源索引**：同一份记录同时写 `data/registry/<collection>.jsonl`（权威）与
  `data/registry/registry.sqlite`（查询索引，`.gitignore` 忽略）。

用法
----
    python3 scripts/ledger_append.py --collection not_verified \
        --record-file /tmp/nv.json --producer-run-id run:manual:2026-12-19
    python3 scripts/ledger_append.py --collection provenance --record-json '{...}' \
        --producer-run-id run:phase3:fetch --created-utc 2026-12-19T00:00:00Z
    python3 scripts/ledger_append.py --verify        # 索引与 JSONL 一致性自检

退出码：0 = 写入成功或幂等 no-op；1 = 被拒（信封不全 / 同 ID 内容不同）；2 = 用法或 IO 错误。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from jsonschema import Draft202012Validator  # noqa: E402

from genome_evolution.ids import canonical_json  # noqa: E402

LEDGER_DIR = REPO_ROOT / "data" / "registry"
INDEX_NAME = "registry.sqlite"
CHAIN_FIELDS = ("chain_sha256", "prev_sha256")
REQUIRED_ENVELOPE = (
    "record_id",
    "record_type",
    "schema_version",
    "provenance_ref",
    "producer_run_id",
    "created_utc",
)
# provenance 是信任链的根，不需要引用别的 provenance。
PROVENANCE_EXEMPT = {"provenance"}

# record_type -> schemas/<name>.schema.json（§2.6「schema 路由表」的最小落地）。
SCHEMA_ROUTING = {
    "events": "evolutionary_event",
    "assertions": "phenotype_association",
    "interactions": "interaction_assertion",
    "provenance": "provenance",
}
# 登记册不是 registry 实体，字段集合由 ledger_gate 的 NV_REQUIRED_KEYS 校验。
UNROUTED_COLLECTIONS = {"not_verified"}


class Rejected(ValueError):
    """写入被拒（记录不合格或破坏追加式）。"""


def payload_of(record: dict) -> dict:
    return {key: value for key, value in record.items() if key not in CHAIN_FIELDS}


def chain_digest(record: dict) -> str:
    return hashlib.sha256(canonical_json(payload_of(record)).encode("utf-8")).hexdigest()


def schema_errors(record: dict, collection: str) -> list[str]:
    """按 collection -> schema 路由做整车记录校验；未知 record_type 直接拒收。"""
    if collection in UNROUTED_COLLECTIONS:
        return []
    name = SCHEMA_ROUTING.get(collection)
    if name is None:
        raise Rejected(f"no schema route for record_type={collection}")
    path = REPO_ROOT / "schemas" / f"{name}.schema.json"
    if not path.is_file():
        raise Rejected(f"schema missing for {collection}: {path.name}")
    schema = json.loads(path.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    problems = []
    for error in sorted(validator.iter_errors(payload_of(record)), key=lambda e: list(e.path)):
        location = "/".join(str(part) for part in error.path) or "<root>"
        problems.append(f"{name}: {location}: {error.message}")
    return problems


def envelope_errors(record: dict, collection: str) -> list[str]:
    errors = []
    for key in REQUIRED_ENVELOPE:
        if not record.get(key):
            errors.append(f"missing {key}")
    if collection in PROVENANCE_EXEMPT:
        errors = [e for e in errors if e != "missing provenance_ref"]
    if record.get("record_type") != collection:
        errors.append(f"record_type 必须是集合名 {collection}")
    return errors


def read_lines(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def verify_chain(path: Path) -> list[str]:
    """返回链问题；空文件视为通过。"""
    problems = []
    previous = ""
    for lineno, record in enumerate(read_lines(path), start=1):
        if record.get("prev_sha256") != previous:
            problems.append(f"{path.name}:{lineno} prev_sha256 断裂")
        if record.get("chain_sha256") != chain_digest(record):
            problems.append(f"{path.name}:{lineno} chain_sha256 不一致")
        previous = record.get("chain_sha256", "")
    return problems


def write_index(index_path: Path, collection: str, record: dict) -> None:
    """SQLite 索引与 JSONL 同源：同一份载荷写入两个存储。"""
    connection = sqlite3.connect(index_path)
    try:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS records ("
            "collection TEXT NOT NULL, record_id TEXT NOT NULL, chain_sha256 TEXT NOT NULL, "
            "record_type TEXT, created_utc TEXT, payload TEXT NOT NULL, "
            "PRIMARY KEY (collection, record_id))"
        )
        connection.execute(
            "INSERT INTO records VALUES (?, ?, ?, ?, ?, ?)",
            (
                collection,
                record["record_id"],
                record["chain_sha256"],
                record.get("record_type"),
                record.get("created_utc"),
                canonical_json(payload_of(record)),
            ),
        )
        connection.commit()
    finally:
        connection.close()


def append(
    ledger_dir: Path,
    collection: str,
    record: dict,
    producer_run_id: str | None = None,
    created_utc: str | None = None,
) -> str:
    """写入一条记录；返回 `appended` / `unchanged`。违规抛 `Rejected`。"""
    record = dict(record)
    record.setdefault("record_type", collection)
    if producer_run_id:
        record.setdefault("producer_run_id", producer_run_id)
    if created_utc:
        record.setdefault("created_utc", created_utc)

    errors = envelope_errors(record, collection)
    if errors:
        raise Rejected("; ".join(errors))
    schema_problems = schema_errors(record, collection)
    if schema_problems:
        raise Rejected("schema routing: " + "; ".join(schema_problems))

    path = ledger_dir / f"{collection}.jsonl"
    existing = read_lines(path)
    for old in existing:
        if old.get("record_id") != record["record_id"]:
            continue
        if chain_digest(old) == chain_digest(record):
            return "unchanged"
        raise Rejected(f"record_id collision with changed content: {record['record_id']}")

    record["prev_sha256"] = existing[-1]["chain_sha256"] if existing else ""
    record["chain_sha256"] = chain_digest(record)
    ledger_dir.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(canonical_json(record) + "\n")
    write_index(ledger_dir / INDEX_NAME, collection, record)
    return "appended"


def verify_index(ledger_dir: Path) -> list[str]:
    """索引必须与 JSONL 逐条同源（数量、record_id、chain_sha256）。"""
    index_path = ledger_dir / INDEX_NAME
    if not index_path.exists():
        return [f"缺索引：{index_path.name}"]
    problems = []
    connection = sqlite3.connect(index_path)
    try:
        rows = connection.execute(
            "SELECT collection, record_id, chain_sha256 FROM records ORDER BY collection, record_id"
        ).fetchall()
    finally:
        connection.close()
    indexed = {(c, r, h) for c, r, h in rows}
    on_disk = set()
    for path in sorted(ledger_dir.glob("*.jsonl")):
        for record in read_lines(path):
            on_disk.add((path.stem, record.get("record_id"), record.get("chain_sha256")))
    for missing in sorted(on_disk - indexed):
        problems.append(f"JSONL 有但索引缺：{missing}")
    for extra in sorted(indexed - on_disk):
        problems.append(f"索引有但 JSONL 缺：{extra}")
    return problems


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger-dir", default=str(LEDGER_DIR))
    parser.add_argument("--collection")
    parser.add_argument("--record-json", help="单条记录的 JSON 字符串")
    parser.add_argument("--record-file", help="单条记录的 JSON 文件")
    parser.add_argument("--producer-run-id", default=None)
    parser.add_argument("--created-utc", default=None)
    parser.add_argument("--verify", action="store_true", help="只校验索引与 JSONL 同源")
    args = parser.parse_args(argv)

    ledger_dir = Path(args.ledger_dir)
    if args.verify:
        problems = []
        for path in sorted(ledger_dir.glob("*.jsonl")):
            problems.extend(verify_chain(path))
        problems.extend(verify_index(ledger_dir))
        if problems:
            print("FAIL\n" + "\n".join(problems))
            return 1
        print(f"PASS: 账本链与索引一致（{ledger_dir}）")
        return 0

    if not args.collection:
        print("--collection 必填（或用 --verify）", file=sys.stderr)
        return 2
    if bool(args.record_json) == bool(args.record_file):
        print("--record-json 与 --record-file 二选一", file=sys.stderr)
        return 2

    raw = args.record_json or Path(args.record_file).read_text(encoding="utf-8")
    try:
        record = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"记录不是合法 JSON：{exc}", file=sys.stderr)
        return 2
    try:
        result = append(
            ledger_dir,
            args.collection,
            record,
            producer_run_id=args.producer_run_id,
            created_utc=args.created_utc or now_utc(),
        )
    except Rejected as exc:
        print(f"REJECTED: {exc}", file=sys.stderr)
        return 1
    print(f"{result.upper()}: {args.collection}:{record.get('record_id')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
