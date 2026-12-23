#!/usr/bin/env python3
"""账本读取入口（P1 落地）：顺着 `provenance_ref` 反查完整溯源链。

G4 账本门只做"链不悬空"的结构性校验（DANGLING_PROVENANCE 检测），但没有一个
公开工具让 consumer 侧对任意 `not_verified` 声明反查完整 provenance 记录。
这条 CLI 填补了缺口——调用方可直接得到完整溯源链，猜想 4「账本溯源完备性」
的判据从"测不了"变成"能测"。

用法
----
    python scripts/ledger_reader.py trace --nv-id NV-2026-12-17-001
    python scripts/ledger_reader.py trace --all-nv
    python scripts/ledger_reader.py show --provenance provenance:oma:phase3:2026-12-17

输出格式：每条链打印 NV → provenance 两级，每级显示关键元数据（source_uri、
license、access_class），同时验证 provenance 的 `chain_sha256` 是否和载荷匹配。
退出码：0 = 全部链通；1 = 至少一条链断裂（NV 的 provenance_ref 在账本里找不到，
或 provenance 的 chain_sha256 对不上）。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


def _is_test(r: dict) -> bool:
    rid = r.get("record_id", "") or r.get("event_id", "")
    return "TEST" in rid.upper()


def _flag(r: dict) -> str:
    return " [TEST]" if _is_test(r) else ""


REPO_ROOT = Path(__file__).resolve().parents[1]
LEDGER_DIR = REPO_ROOT / "data" / "registry"


def load_collection(path: Path) -> list[dict]:
    records: list[dict] = []
    if not path.is_file():
        return records
    for _lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        obj = json.loads(line)
        records.append(obj)
    return records


def canonical_json(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def provenance_payload_sha256(record: dict) -> str:
    """provenance 记录的 chain_sha256 = canonical_json 去掉两链字段后的 sha256。"""
    excluded = {"chain_sha256", "prev_sha256"}
    payload = {k: v for k, v in record.items() if k not in excluded}
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


class LedgerIndex:
    """账本只读索引：provenance / not_verified 两个集合各按 record_id 建 dict。"""

    def __init__(self, ledger_dir: Path):
        self.provenance = {
            r["record_id"]: r for r in load_collection(ledger_dir / "provenance.jsonl")
        }
        self.not_verified = {
            r.get("id") or r["record_id"]: r
            for r in load_collection(ledger_dir / "not_verified.jsonl")
        }

    def trace(self, nv_id: str) -> dict:
        """返回 nv/provenance/verified/messages 四元组，描述该 NV 的完整溯源链。"""
        messages: list[str] = []
        nv = self.not_verified.get(nv_id)
        if nv is None:
            return {
                "nv": None,
                "provenance": None,
                "verified": False,
                "messages": [f"NV {nv_id!r} 在账本里找不到"],
            }

        provenance_ref = nv.get("provenance_ref")
        provenance = self.provenance.get(provenance_ref) if provenance_ref else None

        verified = True
        if provenance is None:
            messages.append(
                f"NV {nv_id} 的 provenance_ref={provenance_ref!r} 在账本里找不到 → 链断裂"
            )
            verified = False
        else:
            expected = provenance_payload_sha256(provenance)
            if provenance.get("chain_sha256") != expected:
                messages.append(
                    f"provenance {provenance['record_id']} chain_sha256 对不上："
                    f"存 {provenance['chain_sha256'][:12]}… 算 {expected[:12]}…"
                )
                verified = False
            else:
                messages.append(f"provenance {provenance['record_id']} chain_sha256 ✅")

        return {
            "nv": nv,
            "provenance": provenance,
            "verified": verified,
            "messages": messages,
        }


def _format_provenance(provenance: dict | None) -> list[str]:
    if provenance is None:
        return ["  (找不到 provenance 记录)"]
    return [
        f"  record_id       : {provenance['record_id']}",
        f"  source_name     : {provenance.get('source_name', '?')}",
        f"  source_uri      : {provenance.get('source_uri', '?')}",
        f"  license         : {provenance.get('license', '?')}",
        f"  access_class    : {provenance.get('access_class', '?')}",
        f"  redistribution  : {provenance.get('redistribution_allowed', '?')}",
        f"  retrieved_at     : {provenance.get('retrieved_at', '?')}",
        f"  chain_sha256(12): {provenance.get('chain_sha256', '?')[:12]}…",
    ]


def _format_nv(nv: dict | None) -> list[str]:
    if nv is None:
        return ["  (NV 不在账本里)"]
    return [
        f"  id              : {nv.get('id', '?')}",
        f"  owner           : {nv.get('owner', '?')}",
        f"  provenance_ref  : {nv.get('provenance_ref', '?')}",
        f"  statement       : {nv.get('statement', '?')}",
        f"  reason          : {nv.get('reason', '?')}",
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="账本读取入口：反查 not_verified → provenance 溯源链"
    )
    parser.add_argument("--ledger-dir", default=str(LEDGER_DIR))
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_trace = sub.add_parser("trace", help="反查 NV 的完整溯源链")
    g = p_trace.add_mutually_exclusive_group(required=True)
    g.add_argument("--nv-id", help="指定单个 NV id（如 NV-2026-12-17-001）")
    g.add_argument("--all-nv", action="store_true", help="遍历全部 not_verified.jsonl 的记录")

    p_show = sub.add_parser("show", help="直接打印一条 provenance 记录")
    p_show.add_argument("--provenance", required=True, help="provenance record_id")

    args = parser.parse_args(argv)
    ledger_dir = Path(args.ledger_dir)
    if not ledger_dir.is_dir():
        print(f"missing ledger dir: {ledger_dir}", file=sys.stderr)
        return 2

    index = LedgerIndex(ledger_dir)

    if args.cmd == "show":
        p = index.provenance.get(args.provenance)
        if p is None:
            print(f"provenance {args.provenance!r} 不在账本里", file=sys.stderr)
            return 1
        print(json.dumps(p, ensure_ascii=False, sort_keys=True, indent=2))
        return 0

    if args.cmd == "trace":
        targets = [args.nv_id] if args.nv_id else sorted(index.not_verified.keys())
        all_ok = True
        for nv_id in targets:
            result = index.trace(nv_id)
            status = "✅ 链通" if result["verified"] else "❌ 链断"
            print(f"─── {nv_id} {status} ───")
            print("NV:")
            for line in _format_nv(result["nv"]):
                print(line)
            print("PROVENANCE:")
            for line in _format_provenance(result["provenance"]):
                print(line)
            for msg in result["messages"]:
                print(f"  · {msg}")
            print()
            if not result["verified"]:
                all_ok = False
        return 0 if all_ok else 1

    parser.error(f"unknown cmd {args.cmd}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
