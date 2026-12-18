#!/usr/bin/env python3
"""为 results/ 下每个 phase 目录生成 run_manifest.json，并汇总 results/release.json。

设计原则
--------
- **只读数据**：不移动、不改写任何结果文件；只计算 SHA-256 与字节数。
- **确定性**：manifest 不含时间戳，同一份数据重复运行得到逐字节相同的产物。
- **可校验**：`--check` 只比对、不写入，CI 用它保证清单与磁盘一致。

用法
----
    python3 scripts/build_results_release.py           # 生成/刷新清单
    python3 scripts/build_results_release.py --check   # CI：仅校验，漂移则退出码 1

重新抓取上游数据需要网络与相应 API（OMA / NCBI / UniProt），不在本脚本范围内；
本脚本保证「已提交的结果 + 清单」可被任何人一条命令重建并核对。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

PHASES = {
    "phase1_p53_panel": {
        "title": "Phase 1 · p53 家族 live metadata 面板",
        "docs": ["docs/14_PHASE1_LIVE_P53_PANEL.md"],
        "producers": [
            "scripts/fetch_p53_panel.py",
            "scripts/import_p53_panel.py",
            "scripts/run_tool.py",
        ],
        "status": "executed",
        "notes": ["provenance 运行目录在 runs/（run_manifest 由 run_tool.py 生成）"],
    },
    "phase2a_oma_anchors": {
        "title": "Phase 2A · OMA 三锚点同源面板",
        "docs": ["docs/15_PHASE2A_OMA_ORTHOLOGY_PANEL.md"],
        "producers": ["scripts/fetch_oma_orthology.py", "scripts/import_phase2a.py"],
        "status": "executed",
        "notes": ["OMA 数据按 NOTICE 仅限本仓研究使用，不得再分发"],
    },
    "phase2b_panel_expansion": {
        "title": "Phase 2B · 多锚点面板扩展",
        "docs": ["docs/16_PHASE2B_MULTI_ANCHOR_PANEL.md"],
        "producers": ["scripts/fetch_phase2b_multi_anchor.py"],
        "status": "executed",
        "notes": ["OMA 数据按 NOTICE 仅限本仓研究使用，不得再分发"],
    },
    "phase2c_assembly_quality": {
        "title": "Phase 2C · 装配质量过滤",
        "docs": ["docs/17_PHASE2C_ASSEMBLY_QUALITY.md"],
        "producers": ["scripts/fetch_assembly_quality.py"],
        "status": "executed",
        "notes": ["NCBI Datasets 元数据，公开可再分发"],
    },
    "phase3_ctdna_panel": {
        "title": "Phase 3 · ctDNA 基因面板跨物种可追踪性",
        "docs": ["docs/18_PHASE3_ctDNA_PANEL.md"],
        "producers": ["scripts/fetch_phase3_ctdna_panel.py"],
        "status": "executed",
        "notes": [
            "8 物种 × 11 基因；KRAS/BRAF 在 OMA 无分组（NOT_TRACKABLE）",
            "OMA 数据按 NOTICE 仅限本仓研究使用，不得再分发",
        ],
    },
    "phase4_driver_trackability": {
        "title": "Phase 4 · ~100 驱动基因跨物种可追踪性面板",
        "docs": ["docs/19_PHASE4_DRIVER_PANEL.md"],
        "producers": ["scripts/fetch_driver_panel.py", "scripts/recompute_trackability.py"],
        "status": "executed",
        "notes": [
            "OMA 预计算同源 + UniProt accession 解析；独立复算见 recompute_diff.json",
            "OMA 未建组的基因记 not_fetched，不代表不可跨物种研究",
            "OMA 数据按 NOTICE 仅限本仓研究使用，不得再分发",
        ],
    },
}

MANIFEST_NAME = "run_manifest.json"
RELEASE_NAME = "release.json"


def sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def inventory(phase_dir: pathlib.Path) -> list[dict]:
    files = []
    for p in sorted(phase_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(phase_dir).as_posix()
        if rel in (MANIFEST_NAME, RELEASE_NAME):
            continue
        files.append({"path": rel, "bytes": p.stat().st_size, "sha256": sha256(p)})
    return files


def build() -> tuple[dict, dict]:
    phases = []
    manifests = {}
    for name, meta in PHASES.items():
        d = RESULTS / name
        if not d.is_dir():
            raise SystemExit(f"missing results dir: {d}")
        files = inventory(d)
        manifest = {
            "phase": name,
            "title": meta["title"],
            "status": meta["status"],
            "source_docs": meta["docs"],
            "producer_scripts": meta["producers"],
            "data_files": len(files),
            "data_bytes": sum(f["bytes"] for f in files),
            "files": files,
            "notes": meta["notes"],
            "rebuild": "python3 scripts/build_results_release.py --check",
        }
        manifests[name] = manifest
        phases.append(
            {
                "phase": name,
                "manifest": f"{name}/{MANIFEST_NAME}",
                "manifest_sha256": hashlib.sha256(
                    json.dumps(manifest, ensure_ascii=False, indent=2).encode()
                ).hexdigest(),
                "data_files": len(files),
                "data_bytes": manifest["data_bytes"],
            }
        )
    release = {
        "release": "results-v1",
        "layout": "results/<phase>/<data> + run_manifest.json; 汇总见 results/release.json",
        "data_policy": (
            "只放公开可再分发或本仓自产的聚合结果；"
            "受控/患者级数据不入库（见 NOTICE 与 ctdna-modeling DATA_POLICY）"
        ),
        "phases": phases,
        "totals": {
            "phases": len(phases),
            "data_files": sum(p["data_files"] for p in phases),
            "data_bytes": sum(p["data_bytes"] for p in phases),
        },
        "verify": "python3 scripts/build_results_release.py --check",
    }
    return manifests, release


def dump(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=False) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    args = ap.parse_args()

    manifests, release = build()
    drift = []
    for name, manifest in manifests.items():
        target = RESULTS / name / MANIFEST_NAME
        text = dump(manifest)
        if args.check:
            if not target.exists() or target.read_text(encoding="utf-8") != text:
                drift.append(str(target.relative_to(ROOT)))
        else:
            target.write_text(text, encoding="utf-8")
    target = RESULTS / RELEASE_NAME
    text = dump(release)
    if args.check:
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            drift.append(str(target.relative_to(ROOT)))
    else:
        target.write_text(text, encoding="utf-8")

    if args.check:
        if drift:
            print("DRIFT: " + ", ".join(drift))
            return 1
        print(
            f"PASS: {release['totals']['phases']} phases, "
            f"{release['totals']['data_files']} files, "
            f"{release['totals']['data_bytes']} bytes — manifests match disk"
        )
        return 0

    print(
        f"wrote {len(manifests)} run_manifest.json + results/release.json "
        f"({release['totals']['data_files']} files, {release['totals']['data_bytes']} bytes)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
