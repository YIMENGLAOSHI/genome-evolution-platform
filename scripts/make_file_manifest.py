#!/usr/bin/env python3
"""生成本仓的文件级完整性清单：FILE_MANIFEST.json + SHA256SUMS.txt。

`--check` 模式只比对不写入，供 CI 使用（历史上没有任何东西校验这两个文件，
导致清单与实际内容静默漂移：实测 SHA256SUMS 有 36 个真实文件哈希对不上）。

修订原因（2026-12-22）：旧版用 `ROOT.rglob("*")` 只排除了 `.pytest_cache` 与
`__pycache__`，于是把 **`.git/` 内部对象与 `.ruff_cache` 也一并写进清单**
（624 条里有 170 条，占 27%），其中包括 `.git/AUTO_MERGE`、`.git/logs/refs/stash`
这类只存在于某台开发机某个瞬间的路径——任何其他人克隆后都不可能复现，
让这份"字节级可复现"声明从原理上就是失败的。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# 永远不进清单的目录（VCS 内部状态、缓存、虚拟环境、构建产物）
EXCLUDE_DIR_NAMES = {
    ".git",
    ".ruff_cache",
    ".pytest_cache",
    ".mypy_cache",
    ".venv",
    "venv",
    "__pycache__",
    ".idea",
    ".vscode",
    "build",
    "dist",
}
# 清单自身不能给自己算哈希（否则永远自相矛盾）
SELF_GENERATED = {"FILE_MANIFEST.json", "SHA256SUMS.txt"}


def project_version() -> str:
    """从 pyproject.toml 读版本，避免像旧版那样硬编码字符串导致清单版本与包版本脱钩。

    CI 矩阵含 Python 3.10，`tomllib` 是 3.11+ 才有的，所以这里用最小正则解析。
    """
    py = ROOT / "pyproject.toml"
    if py.exists():
        m = re.search(r'(?m)^\s*version\s*=\s*"([^"]+)"', py.read_text(encoding="utf-8"))
        if m:
            return m.group(1)
    return "unknown"


def iter_files():
    # 排序键必须是 posix 相对路径，不能排 Path 对象：Path 的比较用的是含平台分隔符的
    # 字符串，Windows 的 `\`(0x5C) 与 Linux 的 `/`(0x2F) 相对 `.`/`_` 的次序不同，
    # 于是同一文件集合在两个平台会排出不同顺序 —— CI run #67 就是这样：
    # 逐条哈希全部命中（缺失 0、不匹配 0），但清单整体字节序不同，--check 报漂移。
    for p in sorted(ROOT.rglob("*"), key=lambda q: q.relative_to(ROOT).as_posix()):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT)
        if rel.name in SELF_GENERATED and len(rel.parts) == 1:
            continue
        if any(part in EXCLUDE_DIR_NAMES for part in rel.parts):
            continue
        yield rel, p


def build() -> list[dict]:
    manifest = []
    for rel, p in iter_files():
        b = p.read_bytes()
        manifest.append(
            {
                "path": rel.as_posix(),
                "size_bytes": len(b),
                "sha256": hashlib.sha256(b).hexdigest(),
            }
        )
    return manifest


def serialize(manifest: list[dict]) -> tuple[str, str]:
    js = (
        json.dumps(
            {
                "project": "genome-evolution-platform",
                "version": project_version(),
                "files": manifest,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    sums = "".join(f"{x['sha256']}  {x['path']}\n" for x in manifest)
    return js, sums


def check() -> int:
    """比对磁盘实况与已提交清单，返回非 0 表示漂移。"""
    manifest = build()
    problems: list[str] = []

    want_json, want_sums = serialize(manifest)
    pj = ROOT / "FILE_MANIFEST.json"
    ps = ROOT / "SHA256SUMS.txt"
    if not pj.exists() or pj.read_text(encoding="utf-8") != want_json:
        problems.append("FILE_MANIFEST.json 与磁盘实况不一致（或缺失）")
    if not ps.exists() or ps.read_text(encoding="utf-8") != want_sums:
        problems.append("SHA256SUMS.txt 与磁盘实况不一致（或缺失）")

    # 单独复核：清单里不应再混入 VCS / 缓存路径
    bad = [x["path"] for x in manifest if x["path"].split("/")[0] in EXCLUDE_DIR_NAMES]
    if bad:
        problems.append(f"清单混入 {len(bad)} 条 VCS/缓存路径，例如 {bad[:3]}")

    # 逐条复核已提交清单中的哈希（不依赖重算结果，能抓到漏改）
    if ps.exists():
        submitted = {}
        for line in ps.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) == 2:
                submitted[parts[1]] = parts[0]
        mismatch = miss = 0
        for path, digest in submitted.items():
            f = ROOT / path
            if not f.exists():
                miss += 1
            elif hashlib.sha256(f.read_bytes()).hexdigest() != digest:
                mismatch += 1
        print(f"已提交 SHA256SUMS 条目 {len(submitted)} 条：缺失 {miss}，不匹配 {mismatch}")
        if miss or mismatch:
            problems.append(f"SHA256SUMS 有 {miss} 条指向不存在的文件、{mismatch} 条哈希不匹配")

    if problems:
        for x in problems:
            print("FAIL:", x, file=sys.stderr)
        print("\n修复：python scripts/make_file_manifest.py 重新生成后提交", file=sys.stderr)
        return 1

    print(f"PASS: 清单与磁盘一致（{len(manifest)} 个文件，无 VCS/缓存条目）")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只校验不写入（CI 用）")
    a = ap.parse_args(argv)

    if a.check:
        return check()

    manifest = build()
    want_json, want_sums = serialize(manifest)
    (ROOT / "FILE_MANIFEST.json").write_text(want_json, encoding="utf-8", newline="\n")
    (ROOT / "SHA256SUMS.txt").write_text(want_sums, encoding="utf-8", newline="\n")
    print(f"manifested {len(manifest)} files (version={project_version()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
