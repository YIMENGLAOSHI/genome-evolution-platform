#!/usr/bin/env python3
"""旧相位目录 -> results/ 的只读审计（M1 plan B：不搬动、不删除任何文件）。

- `--dry-run`（默认）：从 `--legacy-ref` 指定的 git 树复算每个旧目录的 legacy_digest，
  与 `results/LEGACY_MAP.json` 的记录比对，并检查 canonical（results/）侧摘要是否一致。
- `--verify`：只读复算 LEGACY_MAP 的 canonical 侧摘要与旧目录镜像，不访问 git 历史（CI 用）。

本脚本**没有 --write**：M1 阶段不执行任何搬迁。搬迁决策留到 M2。
退出码：0 = 全部一致；1 = 有漂移；2 = 环境错误（如 git 历史不可用）。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
LEGACY_MAP = RESULTS / "LEGACY_MAP.json"


def sha256(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def digest_rows(rows: list[tuple[str, str]]) -> str:
    payload = "".join(f"{rel}\0{digest}\n" for rel, digest in sorted(rows))
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def git_tree_files(ref: str, path: str) -> dict[str, str]:
    listing = subprocess.run(
        ["git", "ls-tree", "-r", ref, "--", path],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if listing.returncode != 0:
        raise RuntimeError(f"git ls-tree {ref}: {listing.stderr.strip()}")
    files: dict[str, str] = {}
    for line in listing.stdout.splitlines():
        meta, full = line.split("\t", 1)
        content = subprocess.run(
            ["git", "cat-file", "blob", meta.split()[2]], cwd=ROOT, capture_output=True
        ).stdout
        files[full[len(path) + 1 :]] = hashlib.sha256(content).hexdigest()
    return files


def load_map() -> dict:
    if not LEGACY_MAP.exists():
        raise SystemExit(f"missing {LEGACY_MAP.relative_to(ROOT)}")
    return json.loads(LEGACY_MAP.read_text(encoding="utf-8"))


def canonical_rows(entry: dict) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """返回 (canonical 路径行, 保持 legacy 相对名的内容行)。

    嵌套布局（`results/<phase>/<release_id>/artifacts/`）由 LEGACY_MAP 的
    `data_root` 声明数据根；该路径后缀同时是 digest 的复算根。
    """
    phase = entry["canonical"].split("/", 1)[1]
    base = RESULTS / phase / entry.get("data_root", "")
    relocation = entry.get("relocation") or ""
    rows, content_rows = [], []
    for rel in entry["files"]:
        target = base / relocation / rel
        actual = sha256(target) if target.is_file() else ""
        rows.append((relocation + rel, actual))
        content_rows.append((rel, actual))
    return rows, content_rows


def mirror_digest(legacy: str, names: list[str]) -> str:
    base = ROOT / legacy
    rows = [(rel, sha256(base / rel) if (base / rel).is_file() else "") for rel in names]
    return digest_rows(rows)


def run_dry(legacy_map: dict, ref: str) -> int:
    entries = legacy_map["entries"]
    failures = 0
    print(f"legacy_ref={legacy_map.get('legacy_ref')}（本次复算用 {ref}）")
    for entry in entries:
        if entry["status"] == "absorbed_by_move":
            try:
                files = git_tree_files(ref, entry["legacy"])
            except RuntimeError as exc:
                print(f"FAIL {entry['legacy']}: {exc}")
                return 2
            legacy_ok = digest_rows(list(files.items())) == entry["legacy_digest"]
            rows, content_rows = canonical_rows(entry)
            canonical_ok = digest_rows(rows) == entry["canonical_digest"]
            match_ok = (digest_rows(content_rows) == entry["legacy_digest"]) == bool(
                entry["content_match"]
            )
            ok = legacy_ok and canonical_ok and match_ok
            print(
                f"{'ok  ' if ok else 'FAIL'} {entry['legacy']} -> {entry['canonical']} "
                f"files={len(files)} legacy={'match' if legacy_ok else 'DRIFT'} "
                f"canonical={'match' if canonical_ok else 'DRIFT'} "
                f"content_match={entry['content_match']}"
            )
            failures += 0 if ok else 1
        else:
            same = mirror_digest(entry["legacy"], entry["files"]) == entry["legacy_digest"]
            print(
                f"{'ok  ' if same else 'FAIL'} {entry['legacy']} status={entry['status']} "
                f"files={len(entry['files'])} {'match' if same else 'DRIFT'}"
            )
            failures += 0 if same else 1
    print(f"{'PASS' if not failures else 'FAIL'}: {len(entries) - failures}/{len(entries)} 条一致")
    return 0 if not failures else 1


def run_verify(legacy_map: dict) -> int:
    failures = 0
    checked = 0
    for entry in legacy_map["entries"]:
        if entry["status"] == "absorbed_by_move":
            rows, content_rows = canonical_rows(entry)
            digest_ok = digest_rows(rows) == entry["canonical_digest"]
            match_ok = (digest_rows(content_rows) == entry["legacy_digest"]) == bool(
                entry["content_match"]
            )
            ok = digest_ok and match_ok
            print(
                f"{'ok  ' if ok else 'FAIL'} {entry['legacy']} files={len(rows)} "
                f"digest={'match' if digest_ok else 'DRIFT'} "
                f"content_match={entry['content_match']}"
            )
        else:
            ok = mirror_digest(entry["legacy"], entry["files"]) == entry["legacy_digest"]
            print(
                f"{'ok  ' if ok else 'FAIL'} {entry['legacy']} status={entry['status']} "
                f"files={len(entry['files'])} {'match' if ok else 'DRIFT'}"
            )
        checked += 1
        failures += 0 if ok else 1
    print(
        f"{'PASS' if not failures else 'FAIL'}: LEGACY_MAP 只读复算 {checked} 条，{failures} 条漂移"
    )
    return 0 if not failures else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dry-run", action="store_true", help="从 git 树复算 legacy_digest（默认）")
    group.add_argument("--verify", action="store_true", help="只读复算 canonical 侧与镜像")
    parser.add_argument(
        "--legacy-ref", default=None, help="legacy 基线 commit（默认取 LEGACY_MAP.legacy_ref）"
    )
    args = parser.parse_args()

    legacy_map = load_map()
    ref = args.legacy_ref or legacy_map.get("legacy_ref") or "d02294b"
    if args.verify:
        return run_verify(legacy_map)
    return run_dry(legacy_map, ref)


if __name__ == "__main__":
    sys.exit(main())
