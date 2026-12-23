#!/usr/bin/env python3
"""文档版本单源：把 `<!-- VERSION:auto -->` 区块按 pyproject + SCHEMA_VERSIONS 重写。

用法
----
    python3 scripts/sync_doc_versions.py            # 回填/刷新标记区块
    python3 scripts/sync_doc_versions.py --check    # CI：与磁盘不一致则退出码 1

单源口径：
- 平台版本 = `pyproject.toml` 的 `[project].version`
- Schema bundle = `schemas/SCHEMA_VERSIONS.json` 的 `genome_evolution_schema`
- Locus Symbolizer = `SCHEMA_VERSIONS.json` 的 `locus_symbol_schema`
- 原型日期是文档常量（`PROTOTYPE_DATE`），不由运行时间决定，保证 diff 稳定。
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

try:  # Python 3.11+
    import tomllib
except ModuleNotFoundError:  # Python 3.10：退回正则读取版本号
    tomllib = None

ROOT = pathlib.Path(__file__).resolve().parents[1]
MARKER_START = "<!-- VERSION:auto -->"
MARKER_END = "<!-- /VERSION:auto -->"
PROTOTYPE_DATE = "2026-12-17"

VERSION_RE = re.compile(r'^version\s*=\s*"([^"]+)"', re.MULTILINE)


def read_facts() -> dict[str, str]:
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    if tomllib is not None:
        platform = tomllib.loads(pyproject)["project"]["version"]
    else:
        match = VERSION_RE.search(pyproject)
        if not match:
            raise SystemExit("pyproject.toml 缺少 version")
        platform = match.group(1)
    versions = json.loads((ROOT / "schemas/SCHEMA_VERSIONS.json").read_text(encoding="utf-8"))
    return {
        "platform": platform,
        "bundle": versions["genome_evolution_schema"],
        "locus": versions["locus_symbol_schema"],
    }


def render_readme(facts: dict[str, str]) -> str:
    return f"**版本：{facts['platform']} · 研究原型 · {PROTOTYPE_DATE}**"


def render_schema_doc(facts: dict[str, str]) -> str:
    return (
        f"# Genome Evolution Schema v{facts['bundle']}\n"
        "\n"
        "本平台的跨物种数据契约采用 JSON Schema Draft 2020-12。Schema 版本独立于 Python "
        f"工程版本：当前平台 {facts['platform']}，Genome Evolution Schema {facts['bundle']}，"
        f"Locus Symbolizer {facts['locus']}。"
    )


DOCS = {
    "README.md": render_readme,
    "docs/00_SCHEMA_V1.md": render_schema_doc,
}


def replace_block(text: str, body: str) -> str:
    start = text.index(MARKER_START)
    end = text.index(MARKER_END) + len(MARKER_END)
    return text[:start] + MARKER_START + "\n" + body + "\n" + MARKER_END + text[end:]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="只校验，不写文件")
    args = parser.parse_args(argv)

    facts = read_facts()
    drift = []
    for rel, render in DOCS.items():
        path = ROOT / rel
        text = path.read_text(encoding="utf-8")
        if MARKER_START not in text or MARKER_END not in text:
            drift.append(f"{rel}: 缺少 {MARKER_START} / {MARKER_END} 标记")
            continue
        updated = replace_block(text, render(facts))
        if updated == text:
            continue
        if args.check:
            drift.append(rel)
        else:
            path.write_text(updated, encoding="utf-8", newline="\n")

    if drift:
        print("DOC_VERSION_DRIFT: " + ", ".join(drift))
        return 1
    print(
        f"PASS: 文档版本与 pyproject 一致（平台 {facts['platform']} / "
        f"bundle {facts['bundle']} / locus {facts['locus']}）"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
