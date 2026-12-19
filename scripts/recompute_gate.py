#!/usr/bin/env python3
"""G5 复算门：对每个相位声明「可复算 / 不可复算」，可复算的必须 `differences=0`。

设计
----
- **不留空当通过**：每个相位都必须显式归类；既不在 `RECOMPUTABLE` 也不在
  `NOT_RECOMPUTABLE` 里的相位目录会让门直接 fail（`UNCLASSIFIED_PHASE`）。
- **不可复算要写原因**：`not_recomputable` 条目必须带非空 `reason`，且原因
  记录在案（不是「暂时没做」），便于后续补齐。
- **只读**：可复算相位调用既有脚本；脚本可能刷新 `recompute_diff.json`
  （这是产物的一部分，由 `--check` 之外的生成流程管理），本门只读其结论。

退出码：0 = 通过；1 = 有差异或分类缺失；2 = 环境错误。

用法
----
    python3 scripts/recompute_gate.py --strict
    python3 scripts/recompute_gate.py --strict --json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
GATE_ID = "G5_recompute"

# 可复算相位：独立实现 + 与产物逐格比对，`differences` 必须为 0。
RECOMPUTABLE = {
    "phase4_driver_trackability": {
        "command": "python scripts/recompute_trackability.py --check",
        "script": "scripts/recompute_trackability.py",
        "report": "results/phase4_driver_trackability/R-2026-12-17.1/artifacts/recompute_diff.json",
        "method": "从 oma_compact_*.json 原始记录独立重算，与 trackability.csv / "
        "presence_absence_panel.json 逐格比对",
    },
}

# 不可复算相位：必须写清为什么，而不是留空。
NOT_RECOMPUTABLE = {
    "phase1_p53_panel": (
        "唯一产物是 live API 抓取的原始 payload 与 manifest；复算等价于重新抓取，"
        "结果随上游快照变化，不构成可重复的字节级复算"
    ),
    "phase2a_oma_anchors": (
        "三个锚点的 OMA 原始 JSON 是抓取快照，汇总（presence/absence、置信度分布）"
        "由 fetch 脚本单次生成，尚无独立复算实现"
    ),
    "phase2b_panel_expansion": (
        "多锚点扩展面板同样以 OMA 快照为输入，汇总逻辑未独立重写，独立复算待补"
    ),
    "phase2c_assembly_quality": (
        "NCBI Datasets 元数据为上游快照；质量阈值判定未抽出独立实现，复算待补"
    ),
    "phase3_ctdna_panel": (
        "trackability_assessment.json 由 fetch_phase3_ctdna_panel.py 单次生成，"
        "尚未有第二套独立实现；补齐后可转入可复算"
    ),
}


def canonical_json(payload: object) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")


def fingerprint(result: dict) -> str:
    return hashlib.sha256(canonical_json(result)).hexdigest()


def phase_dirs(root: pathlib.Path) -> list[str]:
    results = root / "results"
    return sorted(d.parent.name for d in results.glob("phase*/R-2026-12-17.1"))


def run_phase(root: pathlib.Path, name: str, spec: dict) -> dict:
    report_path = root / spec["report"]
    proc = subprocess.run(
        [sys.executable, spec["script"], "--check"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    differences = None
    if report_path.is_file():
        report = json.loads(report_path.read_text(encoding="utf-8"))
        differences = len(report.get("diffs") or [])
    passed = proc.returncode == 0 and differences == 0
    entry = {
        "phase": name,
        "status": "recomputable",
        "command": spec["command"],
        "method": spec["method"],
        "exit_code": proc.returncode,
        "differences": differences,
        "passed": passed,
    }
    if not passed:
        tail = (proc.stdout or proc.stderr).strip().splitlines()[-3:]
        entry["detail"] = " | ".join(tail)
    return entry


def classify(root: pathlib.Path) -> dict:
    """返回完整分类结果；未分类相位计入 problems，不默认通过。"""
    on_disk = phase_dirs(root)
    known = set(RECOMPUTABLE) | set(NOT_RECOMPUTABLE)
    problems = [f"UNCLASSIFIED_PHASE: {name}" for name in on_disk if name not in known]
    problems += [f"UNKNOWN_PHASE: {name}" for name in sorted(known - set(on_disk))]

    phases: list[dict] = []
    for name in on_disk:
        if name in RECOMPUTABLE:
            entry = run_phase(root, name, RECOMPUTABLE[name])
            if not entry["passed"]:
                problems.append(
                    f"RECOMPUTE_MISMATCH: {name} differences={entry['differences']} "
                    f"exit={entry['exit_code']}"
                )
            phases.append(entry)
        elif name in NOT_RECOMPUTABLE:
            reason = NOT_RECOMPUTABLE[name].strip()
            if not reason:
                problems.append(f"MISSING_REASON: {name}")
            phases.append(
                {"phase": name, "status": "not_recomputable", "reason": reason, "passed": None}
            )
    return {"phases": phases, "problems": problems}


def run_gate(root: pathlib.Path = ROOT) -> dict:
    classified = classify(root)
    problems = classified["problems"]
    counts: dict[str, int] = {}
    for problem in problems:
        code = problem.split(":", 1)[0]
        counts[code] = counts.get(code, 0) + 1
    recomputable = [p for p in classified["phases"] if p["status"] == "recomputable"]
    return {
        "gate_id": GATE_ID,
        "status": "fail" if problems else "pass",
        "phases": classified["phases"],
        "summary": {
            "recomputable": len(recomputable),
            "not_recomputable": len(classified["phases"]) - len(recomputable),
            "differences": sum(p.get("differences") or 0 for p in recomputable),
        },
        "counts": dict(sorted(counts.items())),
        "problems": problems,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G5 复算门")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--strict", action="store_true", help="有差异即非零退出")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = run_gate(pathlib.Path(args.root).resolve())
    if args.json:
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    else:
        parts = []
        for phase in result["phases"]:
            if phase["status"] == "recomputable":
                parts.append(f"{phase['phase']}=recomputable diffs={phase.get('differences')}")
            else:
                parts.append(f"{phase['phase']}=not_recomputable")
        summary = ", ".join(parts)
        print(f"{result['status'].upper()}: {GATE_ID} {summary} codes={result['counts']}")
    if args.strict and result["status"] == "fail":
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
