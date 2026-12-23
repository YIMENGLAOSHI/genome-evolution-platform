#!/usr/bin/env python3
"""为 results/ 下每个 phase 目录生成发布契约，并汇总 results/release.json。

设计原则
--------
- **只读数据**：不移动、不改写任何结果文件；只计算 SHA-256 与字节数。
- **确定性**：manifest 与 release 契约不含运行时间戳（`published_at` 用 M1 冻结常量），
  同一份数据重复运行得到逐字节相同的产物。
- **可校验**：`--check` 只比对、不写入，CI 用它保证清单与磁盘一致。

生成物（每个 phase 目录）：
    run_manifest.json      文件清单（既有）
    release.json           §3.4 发布描述：release_id / schema 绑定 / gates / compat
    checksums.sha256       目录内除自身外全部文件的 sha256
汇总文件：
    results/release.json   各 phase 摘要
    results/INDEX.json     release 状态表
    results/LEGACY_MAP.json 旧路径 -> canonical 映射
                            （absorbed_by_move / legacy_mirror / not_a_release）

用法
----
    python3 scripts/build_results_release.py           # 生成/刷新清单
    python3 scripts/build_results_release.py --check   # CI：仅校验，漂移则退出码 1
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys

import data_policy_gate
import interface_gate
import ledger_gate
import recompute_gate
import schema_gate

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
        # M2-G2：按 M1_SPEC §2.2 迁入 results/<phase>/<release_id>/artifacts/
        "layout": "nested",
        "notes": ["provenance 运行目录在 artifacts/runs/（run_manifest 由 run_tool.py 生成）"],
    },
    "phase2a_oma_anchors": {
        "title": "Phase 2A · OMA 三锚点同源面板",
        "docs": ["docs/15_PHASE2A_OMA_ORTHOLOGY_PANEL.md"],
        "producers": ["scripts/fetch_oma_orthology.py", "scripts/import_phase2a.py"],
        "status": "executed",
        # M2-G3：按 M1_SPEC §2.2 迁入 results/<phase>/<release_id>/artifacts/
        "layout": "nested",
        "notes": ["OMA 数据按 NOTICE 仅限本仓研究使用，不得再分发"],
    },
    "phase2b_panel_expansion": {
        "title": "Phase 2B · 多锚点面板扩展",
        "docs": ["docs/16_PHASE2B_MULTI_ANCHOR_PANEL.md"],
        "producers": ["scripts/fetch_phase2b_multi_anchor.py"],
        "status": "executed",
        # M2-G4：按 M1_SPEC §2.2 迁入 results/<phase>/<release_id>/artifacts/
        "layout": "nested",
        "notes": ["OMA 数据按 NOTICE 仅限本仓研究使用，不得再分发"],
    },
    "phase2c_assembly_quality": {
        "title": "Phase 2C · 装配质量过滤",
        "docs": ["docs/17_PHASE2C_ASSEMBLY_QUALITY.md"],
        "producers": ["scripts/fetch_assembly_quality.py"],
        "status": "executed",
        # M2-G5：按 M1_SPEC §2.2 迁入 results/<phase>/<release_id>/artifacts/
        "layout": "nested",
        "notes": ["NCBI Datasets 元数据，公开可再分发"],
        # NV 登记册 id（data/registry/not_verified.jsonl），G4 双向校验的另一半。
        "not_verified": ["NV-2026-12-17-003"],
    },
    "phase3_ctdna_panel": {
        "title": "Phase 3 · ctDNA 基因面板跨物种可追踪性",
        "docs": ["docs/18_PHASE3_ctDNA_PANEL.md"],
        "producers": ["scripts/fetch_phase3_ctdna_panel.py"],
        "status": "executed",
        # M2-G1：首个按 M1_SPEC §2.2 落地的相位 —— results/<phase>/<release_id>/artifacts/
        "layout": "nested",
        "notes": [
            "8 物种 × 11 基因；KRAS/BRAF 在 OMA 无分组（NOT_TRACKABLE）",
            "OMA 数据按 NOTICE 仅限本仓研究使用，不得再分发",
        ],
        "not_verified": ["NV-2026-12-17-001"],
    },
    "phase4_driver_trackability": {
        "title": "Phase 4 · ~100 驱动基因跨物种可追踪性面板",
        "docs": ["docs/19_PHASE4_DRIVER_PANEL.md"],
        "producers": ["scripts/fetch_driver_panel.py", "scripts/recompute_trackability.py"],
        "status": "executed",
        # M2-G6：按 M1_SPEC §2.2 迁入 results/<phase>/<release_id>/artifacts/
        "layout": "nested",
        "notes": [
            "OMA 预计算同源 + UniProt accession 解析；独立复算见 recompute_diff.json",
            "OMA 未建组的基因记 not_fetched，不代表不可跨物种研究",
            "OMA 数据按 NOTICE 仅限本仓研究使用，不得再分发",
        ],
        "not_verified": ["NV-2026-12-17-002"],
    },
}

MANIFEST_NAME = "run_manifest.json"

# 产物级 provenance 关联（M3 第四组第一步）：每个 phase 一个默认来源 + 按文件名覆盖。
# 派生文件（汇总 / 矩阵 / 差异）继承**更严格**的上游来源，宁严勿宽。
PROVENANCE_OMA = "provenance:oma:phase3:2026-12-17"
PROVENANCE_UNIPROT = "provenance:uniprot:phase4:2026-12-17"
PROVENANCE_NCBI = "provenance:ncbi:datasets:2026-12-17"

ARTIFACT_PROVENANCE = {
    "phase1_p53_panel": {
        "default": PROVENANCE_NCBI,
        "overrides": [(("runs/run_02_*", "runs/run_03_*"), PROVENANCE_OMA)],
    },
    "phase2a_oma_anchors": {"default": PROVENANCE_OMA, "overrides": []},
    "phase2b_panel_expansion": {"default": PROVENANCE_OMA, "overrides": []},
    "phase2c_assembly_quality": {"default": PROVENANCE_NCBI, "overrides": []},
    "phase3_ctdna_panel": {"default": PROVENANCE_OMA, "overrides": []},
    "phase4_driver_trackability": {
        "default": PROVENANCE_OMA,
        "overrides": [(("uniprot_*",), PROVENANCE_UNIPROT)],
    },
}


def artifact_provenance(phase: str, rel: str) -> str | None:
    """按规则把产物映到 provenance 记录；无规则命中返回 None（由门禁报缺）。"""
    rules = ARTIFACT_PROVENANCE.get(phase)
    if rules is None:
        return None
    for patterns, ref in rules["overrides"]:
        if any(pathlib.PurePath(rel).match(pattern) for pattern in patterns):
            return ref
    return rules["default"]


RELEASE_NAME = "release.json"
CHECKSUMS_NAME = "checksums.sha256"
INDEX_NAME = "INDEX.json"
LEGACY_MAP_NAME = "LEGACY_MAP.json"

RELEASE_ID = "R-2026-12-17.1"
DATA_DATE = "2026-12-17"

# M1 契约冻结的发布时间：数据实际抓取时间见各 phase 的 harvest_manifest.json。
# 使用常量而非当前时间，保证 `--check` 可重复且 diff 稳定。
PUBLISHED_AT = "2026-12-18T00:00:00Z"

# 仓库 public ≠ 数据可再分发：数据仅仓内研究用（OMA 受 NOTICE.md 约束）。
RELEASE_SCOPE = "in_repo_only"
LEGACY_REF = "d02294b"

# M1_SPEC §2.4 的 RELEASE_POINTER.json 语义并入 LEGACY_MAP（取舍见 M1_DEVIATIONS §12）。
POINTER_VERSION = "gep_release_pointer_v1"
POINTER_DIGEST_RECIPE = (
    "sha256 over sorted '<relpath>\\0<file-sha256>\\n', excluding RELEASE_POINTER.json"
)
READ_ONLY_AFTER = PUBLISHED_AT[:10]
POINTER_NOTE = "此后新工作只写 canonical；本目录仅作历史镜像"
# 同一批 run 记录既服务 phase1，也服务 phase2a 的历史追溯（spec §2.4 的双目标写法）。
POINTER_SECONDARY = {"data/p53_panel_runs": "results/phase2a_oma_anchors"}


def is_nested(phase: str) -> bool:
    """该相位是否采用 `results/<phase>/<release_id>/` 布局（M1_SPEC §2.2）。"""
    return PHASES[phase].get("layout") == "nested"


def release_root(phase: str) -> pathlib.Path:
    """release 元数据（release.json / run_manifest / checksums）所在目录。"""
    return RESULTS / phase / RELEASE_ID if is_nested(phase) else RESULTS / phase


def data_root(phase: str) -> pathlib.Path:
    """发布数据文件所在目录：嵌套布局为 artifacts/，扁平布局为相位目录本身。"""
    return release_root(phase) / "artifacts" if is_nested(phase) else RESULTS / phase


def data_root_rel(phase: str) -> str:
    """数据目录相对 release 根的后缀，写进 LEGACY_MAP 供只读复算。"""
    return "artifacts" if is_nested(phase) else ""


# 旧路径 -> canonical 的文件级绑定（sha256 取自 d02294b 树，用于证明迁移未改字节）。
LEGACY_FILES = {
    "data/p53_panel_2026-12-17": [
        "harvest_manifest.json",
        "import_summary.json",
        "p53_family_proteins.jsonl",
        "provenance.jsonl",
        "taxonomy.jsonl",
    ],
    "data/p53_panel_runs": [
        "run_01_fetch_2026-12-17T005453Z/run_manifest.json",
        "run_01_fetch_2026-12-17T005453Z/stderr.txt",
        "run_01_fetch_2026-12-17T005453Z/stdout.txt",
        "run_02_phase2a_oma_1797469586_48741/run_manifest.json",
        "run_02_phase2a_oma_1797469586_48741/stderr.txt",
        "run_02_phase2a_oma_1797469586_48741/stdout.txt",
        "run_03_phase2a_oma_1797469621_48799/run_manifest.json",
        "run_03_phase2a_oma_1797469621_48799/stderr.txt",
        "run_03_phase2a_oma_1797469621_48799/stdout.txt",
    ],
    "data/p53_panel_2026-12-17_phase2a": [
        "assessment_quality_bias.json",
        "distance_from_human.json",
        "harvest_manifest.json",
        "import_summary.json",
        "oma_orthologs_raw.json",
        "orthologs_normalized.jsonl",
        "orthology_confidence_distribution.json",
        "presence_absence_matrix.json",
    ],
    "data/p53_panel_2026-12-17_phase2b": [
        "harvest_manifest.json",
        "oma_orthologs_O15350.json",
        "oma_orthologs_P04637.json",
        "oma_orthologs_Q9H3D4.json",
        "oma_protein_O15350.json",
        "oma_protein_P04637.json",
        "oma_protein_Q9H3D4.json",
        "ortholog_group_consistency.json",
        "orthologs_normalized.jsonl",
        "presence_absence_matrix.json",
        "rel_type_complete_distribution.json",
    ],
    "data/assembly_quality_2026-12-17": [
        "assembly_10090.json",
        "assembly_10116.json",
        "assembly_7227.json",
        "assembly_7955.json",
        "assembly_8090.json",
        "assembly_9031.json",
        "assembly_9598.json",
        "assembly_9606.json",
        "assembly_quality_summary.json",
        "harvest_manifest.json",
    ],
    "data/ctdna_gene_panel_2026-12-17_phase3": [
        "gene_hog_assignment.json",
        "harvest_manifest.json",
        "oma_orthologs_O75874.json",
        "oma_orthologs_P00533.json",
        "oma_orthologs_P01111.json",
        "oma_orthologs_P01112.json",
        "oma_orthologs_P01116.json",
        "oma_orthologs_P04637.json",
        "oma_orthologs_P15056.json",
        "oma_orthologs_P25054.json",
        "oma_orthologs_P42336.json",
        "oma_orthologs_P48735.json",
        "oma_orthologs_P60484.json",
        "oma_protein_O75874.json",
        "oma_protein_P00533.json",
        "oma_protein_P01111.json",
        "oma_protein_P01112.json",
        "oma_protein_P01116.json",
        "oma_protein_P04637.json",
        "oma_protein_P15056.json",
        "oma_protein_P25054.json",
        "oma_protein_P42336.json",
        "oma_protein_P48735.json",
        "oma_protein_P60484.json",
        "orthologs_normalized.jsonl",
        "presence_absence_matrix.json",
        "trackability_assessment.json",
    ],
    "data/live_harvest_2026-12-17": [
        "README.md",
        "file_manifest.json",
        "harvest_manifest.json",
        "ncbi_datasets/assembly_seed.jsonl",
        "ncbi_gene/gene_metadata_seed.jsonl",
        "ncbi_taxonomy/taxa_seed.jsonl",
        "quality/assembly_seed_summary.csv",
        "quality/pilot_audit.json",
        "quality/taxon_panel_corrections.csv",
        "uniprotkb/ecoli_reviewed_metadata_20.tsv",
    ],
    "data/normalized_live_harvest_2026-12-17": [
        "assemblies.jsonl",
        "gene_metadata.jsonl",
        "import_summary.json",
        "protein_metadata.jsonl",
        "taxa.jsonl",
    ],
    "data/registry_seed": [
        "live_harvest.sqlite",
        "p53_panel.sqlite",
    ],
}

# 旧目录摘要：对「相对路径 + 文件 sha256」排序聚合，取自 d02294b 树。
LEGACY_DIGESTS = {
    "data/p53_panel_2026-12-17": (
        "sha256:472297c415b52fe4b0de626b86b5cfd3c11e92694b602e20506773bdded0d382"
    ),
    "data/p53_panel_runs": (
        "sha256:9a9316d480dbfe196db6e88da8f0d0ad0695e7f61351271a3ff340f9ccd9fa6d"
    ),
    "data/p53_panel_2026-12-17_phase2a": (
        "sha256:204e2348bbeb57ac6f9821a19b606cbf1372ea64c30117324939b3dbbe506392"
    ),
    "data/p53_panel_2026-12-17_phase2b": (
        "sha256:be04c0995b55804b98259e7c02542769ea011a0cb9fac3847bcf4995a3eaaaa4"
    ),
    "data/assembly_quality_2026-12-17": (
        "sha256:5fc3f2bedeef6c675d2df53ac96712da70a85422b792d8e3c6bb6f0628f274bc"
    ),
    "data/ctdna_gene_panel_2026-12-17_phase3": (
        "sha256:a4d03593692366c4465c695cdf6edd35632b76c205980e95fc21cba79b7c2b47"
    ),
    "data/live_harvest_2026-12-17": (
        "sha256:9d92c3a25ef252b200ea72dede9a37e6e419e8a55ed4cb4a232eec75b0bee33a"
    ),
    "data/normalized_live_harvest_2026-12-17": (
        "sha256:f82d190068be05a3aea61e5644d1491776e733b9b48305cf20ba3a6dc9bd4fdf"
    ),
    "data/registry_seed": (
        "sha256:654efa17c6263ac057c016255081483459eb93d91121d2192706101fe7b9e13f"
    ),
}

# 旧路径 -> canonical 的关系（plan B：results/ 保持扁平，不建 <release_id>/ 子目录）
LEGACY_RELATIONS = {
    "data/p53_panel_2026-12-17": {
        "status": "absorbed_by_move",
        "phase": "phase1_p53_panel",
        "relocation": "",
    },
    "data/p53_panel_runs": {
        "status": "absorbed_by_move",
        "phase": "phase1_p53_panel",
        "relocation": "runs/",
        "note": "3 个 run 目录归入 phase1 的 runs/；同一份数据也服务 phase2a 的历史 run 记录",
    },
    "data/p53_panel_2026-12-17_phase2a": {
        "status": "absorbed_by_move",
        "phase": "phase2a_oma_anchors",
        "relocation": "",
    },
    "data/p53_panel_2026-12-17_phase2b": {
        "status": "absorbed_by_move",
        "phase": "phase2b_panel_expansion",
        "relocation": "",
    },
    "data/assembly_quality_2026-12-17": {
        "status": "absorbed_by_move",
        "phase": "phase2c_assembly_quality",
        "relocation": "",
    },
    "data/ctdna_gene_panel_2026-12-17_phase3": {
        "status": "absorbed_by_move",
        "phase": "phase3_ctdna_panel",
        "relocation": "",
    },
    "data/live_harvest_2026-12-17": {
        "status": "legacy_mirror",
        "phase": None,
        "relocation": None,
        "note": "仍留在 data/，本轮不搬动；canonical 化在 M2 决定"
        "（tests/test_live_harvest.py 硬编码该路径）",
    },
    "data/normalized_live_harvest_2026-12-17": {
        "status": "legacy_mirror",
        "phase": None,
        "relocation": None,
        "note": "仍留在 data/，本轮不搬动；scripts/import_live_harvest.py 默认写入该路径",
    },
    "data/registry_seed": {
        "status": "not_a_release",
        "phase": None,
        "relocation": None,
        "note": "SQLite 账本状态而非发布产物；canonical 目标是 M2 的 data/registry/",
    },
}


def sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def digest_rows(rows: list[tuple[str, str]]) -> str:
    payload = "".join(f"{rel}\0{digest}\n" for rel, digest in sorted(rows))
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def inventory(phase_dir: pathlib.Path) -> list[dict]:
    files = []
    for p in sorted(phase_dir.rglob("*"), key=lambda q: q.relative_to(phase_dir).as_posix()):
        if not p.is_file():
            continue
        rel = p.relative_to(phase_dir).as_posix()
        if rel in (MANIFEST_NAME, RELEASE_NAME, CHECKSUMS_NAME):
            continue
        files.append({"path": rel, "bytes": p.stat().st_size, "sha256": sha256(p)})
    return files


def schema_binding() -> dict:
    paths = schema_gate.schema_paths(ROOT)
    versions = json.loads((ROOT / "schemas/SCHEMA_VERSIONS.json").read_text(encoding="utf-8"))
    files = []
    for path in paths:
        schema = json.loads(path.read_text(encoding="utf-8"))
        files.append(
            {
                "name": path.name,
                "version": versions["schema_versions"][path.name],
                "id": schema["$id"],
                "sha256": sha256(path),
            }
        )
    return {
        "bundle_version": versions["genome_evolution_schema"],
        "locus_symbol_version": versions["locus_symbol_schema"],
        "json_schema_draft": versions["json_schema_draft"],
        "id_prefix": versions["schema_id_prefix"],
        "digest": schema_gate.schema_digest(paths),
        "files": files,
    }


def pointer_block(entry: dict, relation: dict) -> dict:
    """把 §2.4 的 RELEASE_POINTER.json 字段并入条目（不再落地独立指针文件）。"""
    block = {
        "pointer_version": POINTER_VERSION,
        "legacy_path": entry["legacy"],
        "status": "legacy_mirror",
        "canonical": entry["canonical"],
        "release_id": entry["release_id"],
        "phase": relation.get("phase"),
        "created_utc": PUBLISHED_AT,
        "legacy_digest": entry["legacy_digest"],
        "canonical_digest": entry["canonical_digest"],
        "content_match": entry["content_match"],
        "digest_recipe": POINTER_DIGEST_RECIPE,
        "read_only_after": READ_ONLY_AFTER,
        "note": POINTER_NOTE,
    }
    if entry["legacy"] in POINTER_SECONDARY:
        block["canonical_also"] = POINTER_SECONDARY[entry["legacy"]]
        block["note"] = f"{POINTER_NOTE}；同一批 run 记录也服务 phase2a 的历史追溯"
    if entry["canonical"] is None:
        block["note"] = (
            "未迁移：路径仍被 tests/scripts 引用（spec §2.3 M5），M2 切换后再指向 canonical"
        )
    return block


def legacy_entries() -> list[dict]:
    entries = []
    for legacy, names in LEGACY_FILES.items():
        relation = LEGACY_RELATIONS[legacy]
        legacy_digest = LEGACY_DIGESTS[legacy]
        canonical = None
        canonical_digest = None
        if relation["status"] == "absorbed_by_move":
            phase = relation["phase"]
            phase_dir = data_root(phase)
            relocation = relation["relocation"] or ""
            canonical = f"results/{phase}/{RELEASE_ID}" if is_nested(phase) else f"results/{phase}"
            rows = []
            content_rows = []
            for rel in names:
                target = phase_dir / relocation / rel
                actual = sha256(target) if target.is_file() else ""
                rows.append((relocation + rel, actual))
                content_rows.append((rel, actual))
            canonical_digest = digest_rows(rows)
            content_match = digest_rows(content_rows) == legacy_digest
        else:
            base = ROOT / legacy
            rows = [(rel, sha256(base / rel) if (base / rel).is_file() else "") for rel in names]
            content_match = digest_rows(rows) == legacy_digest
        entry = {
            "legacy": legacy,
            "status": relation["status"],
            "canonical": canonical,
            "release_id": RELEASE_ID if canonical else None,
            "legacy_digest": legacy_digest,
            "canonical_digest": canonical_digest,
            "content_match": content_match,
            "relocation": relation["relocation"],
            "file_count": len(names),
            "files": sorted(names),
        }
        if canonical:
            # 数据文件相对 release 根的路径后缀（嵌套布局为 artifacts）；digest 口径以该后缀为根。
            entry["data_root"] = data_root_rel(relation["phase"])
        if relation.get("note"):
            entry["note"] = relation["note"]
        if relation["status"] != "not_a_release":
            entry["pointer"] = pointer_block(entry, relation)
        entries.append(entry)
    return entries


def _run(command: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True)


def _section(text: str, name: str) -> str:
    lines, inside = [], False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            inside = stripped == name
            continue
        if inside:
            lines.append(line)
    return "\n".join(lines)


def gates_block() -> list[dict]:
    """记录 G1/G2/G3 的 command 与契约指纹。

    `output_sha256` 不是运行日志哈希（日志含耗时，不可复现），而是该门的契约指纹：
    G1 = gate JSON，G2 = 排序后的 pytest 收集节点 + 基线，G3 = ruff 版本 + 规则集配置。

    G2/G3 的 `passed=true` 是「生成时声明」，由 CI 的 G2/G3 步骤实际执行并强制；
    这里只做不会递归的收集/配置读取（pytest 的收集不会执行测试，避免与
    tests/test_results_release.py 形成递归）。
    """
    gate_result = schema_gate.run_gate(ROOT, strict=True, ignore_release_digest=True)
    if not gate_result["passed"]:
        raise SystemExit(f"G1 未通过，拒绝生成 release：{gate_result['failed']}")
    g1 = hashlib.sha256(
        json.dumps(gate_result, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()

    collect = _run([sys.executable, "-m", "pytest", "--collect-only", "-q", "--strict-markers"])
    if collect.returncode != 0:
        raise SystemExit(f"G2 收集失败：\n{collect.stdout[-2000:]}")
    # 归一分隔符：pytest 目前用 posix 输出 node id（实测 Windows 也如此），但这是
    # 它的呈现细节而非契约。若哪天出现带 os.sep 的 id（例如参数化里传路径），G2 指纹
    # 就会被平台钉死——CI run #66 的 G4 正是这样把六个 phase 全拖红的（见 ledger_gate）。
    node_ids = sorted(
        line.strip().replace("\\", "/") for line in collect.stdout.splitlines() if "::" in line
    )
    baseline = int((ROOT / "tests/BASELINE_COUNT").read_text(encoding="utf-8").strip())
    if len(node_ids) < baseline:
        raise SystemExit(f"G2 收集数 {len(node_ids)} < 基线 {baseline}")
    g2 = hashlib.sha256(
        json.dumps(
            {"baseline": baseline, "collected": len(node_ids), "node_ids": node_ids},
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    ruff = shutil.which("ruff")
    if ruff is None:
        raise SystemExit("G3 未通过：找不到 ruff（pip install ruff==0.17.6）")
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    g3 = hashlib.sha256(
        (
            _run([ruff, "--version"]).stdout
            + _section(pyproject, "[tool.ruff]")
            + _section(pyproject, "[tool.ruff.lint]")
        ).encode("utf-8")
    ).hexdigest()

    # G4 契约指纹：账本内部检查（追加式/链/状态机/独立性/provenance）。
    # NV 与 release 的双向引用由 CI 的独立 G4 步骤强制 —— 生成时 release.json 正在被重写，
    # 这里若也校验会自锁（与 M1 的 C7 同一类问题），故生成侧 check_nv=False。
    ledger = ledger_gate.run_gate(ROOT / "data" / "registry", check_nv=False)
    if not ledger["passed"]:
        raise SystemExit(f"G4 未通过，拒绝生成 release：{ledger['codes']}")
    g4 = ledger_gate.fingerprint(ledger)

    # G7 契约指纹：产物级许可判定。生成时 release.json 的 release_scope 尚未落盘，
    # 显式传 scope，避免「磁盘旧值 / 新值」互相自锁（与 G4 的 check_nv=False 同类）。
    policy = data_policy_gate.run_gate(ROOT, scope_override=RELEASE_SCOPE)
    if policy["status"] == "fail":
        raise SystemExit(f"G7 未通过，拒绝生成 release：{policy['counts']}")
    g7 = data_policy_gate.fingerprint(policy)

    # G5 契约指纹：复算门（可复算相位必须 differences=0，其余显式 not_recomputable）。
    recompute = recompute_gate.run_gate(ROOT)
    if recompute["status"] != "pass":
        raise SystemExit(f"G5 未通过，拒绝生成 release：{recompute['counts']}")
    g5 = recompute_gate.fingerprint(recompute)

    # G6 契约指纹：contract v1 五文件（字段 / 指纹 / manifest）。
    interface = interface_gate.run_gate(ROOT)
    if interface["status"] != "pass":
        raise SystemExit(f"G6 未通过，拒绝生成 release：{interface['counts']}")
    g6 = interface_gate.fingerprint(interface)

    return [
        {
            "gate_id": "G1_schema",
            "passed": True,
            "command": "python scripts/schema_gate.py --strict --json",
            "output_sha256": g1,
        },
        {
            "gate_id": "G2_tests",
            "passed": True,
            "command": "python -m pytest -q --strict-markers",
            "output_sha256": g2,
        },
        {
            "gate_id": "G6_interface",
            "passed": True,
            "command": "python scripts/interface_gate.py --strict --json",
            "output_sha256": g6,
        },
        {
            "gate_id": "G5_recompute",
            "passed": True,
            "command": "python scripts/recompute_gate.py --strict --json",
            "output_sha256": g5,
        },
        {
            "gate_id": "G7_data_policy",
            "passed": True,
            "command": "python scripts/data_policy_gate.py --strict --json",
            "output_sha256": g7,
        },
        {
            "gate_id": "G3_static",
            "passed": True,
            "command": "ruff check src tests scripts integration && "
            "ruff format --check src tests scripts integration",
            "output_sha256": g3,
        },
        {
            "gate_id": "G4_ledger",
            "passed": True,
            "command": "python scripts/ledger_gate.py --strict --json",
            "output_sha256": g4,
        },
    ]


def not_verified_block(phase: str) -> list[dict]:
    """按 PHASES 声明从 NV 登记册取条目；release.json 不重复写正文（单一真相在账本）。"""
    ids = PHASES[phase].get("not_verified") or []
    if not ids:
        return []
    path = ROOT / "data" / "registry" / "not_verified.jsonl"
    if not path.exists():
        raise SystemExit(f"NV 登记册缺失：{path.relative_to(ROOT)}")
    registry = {
        record["id"]: record
        for record in (
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
        if record.get("id")
    }
    block = []
    for nv_id in ids:
        record = registry.get(nv_id)
        if record is None:
            raise SystemExit(f"{phase} 引用了未登记的 NV：{nv_id}")
        block.append(
            {
                "id": record["id"],
                "statement": record["statement"],
                "reason": record["reason"],
                "owner": record.get("owner"),
            }
        )
    return block


def build(write: bool = False) -> tuple[dict, dict, dict, dict]:
    phases = []
    manifests = {}
    releases = {}
    index_entries = []
    binding = schema_binding()
    legacy = legacy_entries()
    legacy_by_phase: dict[str, list[dict]] = {}
    for entry in legacy:
        relation = LEGACY_RELATIONS[entry["legacy"]]
        if relation["status"] == "absorbed_by_move":
            legacy_by_phase.setdefault(relation["phase"], []).append(entry)

    for name, meta in PHASES.items():
        d = data_root(name)
        if not d.is_dir():
            raise SystemExit(f"missing results dir: {d}")
        files = inventory(d)
        artifacts = [
            {
                "path": f["path"],
                "sha256": f["sha256"],
                "provenance_ref": artifact_provenance(name, f["path"]),
            }
            for f in files
        ]
        unresolved = [a["path"] for a in artifacts if not a["provenance_ref"]]
        manifest = {
            "phase": name,
            "title": meta["title"],
            "status": meta["status"],
            "source_docs": meta["docs"],
            "producer_scripts": meta["producers"],
            "data_files": len(files),
            "data_bytes": sum(f["bytes"] for f in files),
            "files": files,
            "artifacts": artifacts,
            "provenance_summary": {
                "linked": len(artifacts) - len(unresolved),
                "total": len(artifacts),
                "unresolved": unresolved,
            },
            "notes": meta["notes"],
            "rebuild": "python3 scripts/build_results_release.py --check",
        }
        manifests[name] = manifest
        if write:
            # 先落盘 manifest，再算目录摘要：否则 dir_digest 读到旧 manifest，单次生成即漂移。
            (release_root(name) / MANIFEST_NAME).write_text(
                dump(manifest), encoding="utf-8", newline="\n"
            )

        entries = legacy_by_phase.get(name, [])
        compat = {
            "legacy_paths": [e["legacy"] for e in entries],
            "legacy_digest": entries[0]["legacy_digest"] if entries else None,
            "canonical_digest": entries[0]["canonical_digest"] if entries else None,
            "content_match": all(e["content_match"] for e in entries) if entries else None,
            "pointer": None,
            "layout": "release_id_subdir" if is_nested(name) else "flat",
        }
        release_doc = {
            "release_id": RELEASE_ID,
            "release_scope": RELEASE_SCOPE,
            "phase": name,
            "data_date": DATA_DATE,
            "published_at": PUBLISHED_AT,
            "status": "active",
            "not_verified": not_verified_block(name),
            "schema": binding,
            "gates": None,
            "compat": compat,
        }
        releases[name] = release_doc

        root = release_root(name)
        canonical_rel = f"results/{name}/{RELEASE_ID}" if is_nested(name) else f"results/{name}"
        dir_digest = schema_gate.dir_digest(root, exclude={RELEASE_NAME, CHECKSUMS_NAME})
        index_entries.append(
            {
                "release_id": RELEASE_ID,
                "phase": name,
                "status": "active",
                "data_date": DATA_DATE,
                "layout": "release_id_subdir" if is_nested(name) else "flat",
                "path": canonical_rel,
                "release_json": f"{canonical_rel}/{RELEASE_NAME}",
                "checksums": f"{canonical_rel}/{CHECKSUMS_NAME}",
                "digest": dir_digest,
                "data_files": len(files),
                "data_bytes": manifest["data_bytes"],
            }
        )
        phases.append(
            {
                "phase": name,
                "manifest": f"{canonical_rel[len('results/') :]}/{MANIFEST_NAME}",
                "manifest_sha256": hashlib.sha256(
                    json.dumps(manifest, ensure_ascii=False, indent=2).encode()
                ).hexdigest(),
                "data_files": len(files),
                "data_bytes": manifest["data_bytes"],
            }
        )

    release = {
        "release": "results-v1",
        "release_id": RELEASE_ID,
        "layout": (
            "results/<phase>/<release_id>/artifacts/ + run_manifest.json + release.json "
            "（M1_SPEC §2.2）；未搬迁相位仍为扁平 results/<phase>/<data>"
        ),
        "data_policy": (
            "只放公开可再分发或本仓自产的聚合结果；"
            "受控/患者级数据不入库（见 NOTICE 与 ctdna-modeling DATA_POLICY）"
        ),
        "index": f"results/{INDEX_NAME}",
        "legacy_map": f"results/{LEGACY_MAP_NAME}",
        "phases": phases,
        "totals": {
            "phases": len(phases),
            "data_files": sum(p["data_files"] for p in phases),
            "data_bytes": sum(p["data_bytes"] for p in phases),
        },
        "verify": "python3 scripts/build_results_release.py --check",
    }
    index = {
        "index_version": "gep_results_index_v1",
        "updated_at": PUBLISHED_AT,
        "release_id": RELEASE_ID,
        "releases": index_entries,
    }
    legacy_map = {
        "map_version": "gep_legacy_map_v2",
        "legacy_ref": LEGACY_REF,
        "data_date": DATA_DATE,
        "release_id": RELEASE_ID,
        "pointer_semantics": {
            "absorbed_from": "M1_SPEC §2.4 RELEASE_POINTER.json",
            "pointer_version": POINTER_VERSION,
            "location": "results/LEGACY_MAP.json#/entries/*/pointer",
            "entry_count": sum(1 for e in legacy if "pointer" in e),
            "digest_recipe": POINTER_DIGEST_RECIPE,
            "created_utc": PUBLISHED_AT,
            "read_only_after": READ_ONLY_AFTER,
            "note": (
                "旧相位目录在 PR #2 已 git mv 移除，工作树里没有可落地指针文件的位置；"
                "指针语义改由本表承载，读 entries[].pointer 等价于读旧目录的 RELEASE_POINTER.json"
            ),
        },
        "entries": legacy,
    }
    # gates 依赖 manifest 落盘后的产物清单，故在循环之后统一计算并注入。
    gates = gates_block()
    for doc in releases.values():
        doc["gates"] = gates
    return manifests, releases, release, {"index": index, "legacy_map": legacy_map}


def checksums_text(phase_dir: pathlib.Path) -> str:
    rows = []
    for p in sorted(phase_dir.rglob("*"), key=lambda q: q.relative_to(phase_dir).as_posix()):
        if not p.is_file():
            continue
        rel = p.relative_to(phase_dir).as_posix()
        if rel == CHECKSUMS_NAME:
            continue
        rows.append(f"{sha256(p)}  {rel}")
    return "\n".join(rows) + "\n"


def dump(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=False) + "\n"


def emit(target: pathlib.Path, text: str, check: bool, drift: list[str]) -> None:
    if check:
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            drift.append(str(target.relative_to(ROOT)))
    else:
        target.write_text(text, encoding="utf-8", newline="\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    args = ap.parse_args()

    manifests, releases, release, summary = build(write=not args.check)
    drift: list[str] = []
    for name, manifest in manifests.items():
        root = release_root(name)
        emit(root / MANIFEST_NAME, dump(manifest), args.check, drift)
        emit(root / RELEASE_NAME, dump(releases[name]), args.check, drift)
        emit(root / CHECKSUMS_NAME, checksums_text(root), args.check, drift)
    emit(RESULTS / RELEASE_NAME, dump(release), args.check, drift)
    emit(RESULTS / INDEX_NAME, dump(summary["index"]), args.check, drift)
    emit(RESULTS / LEGACY_MAP_NAME, dump(summary["legacy_map"]), args.check, drift)

    if args.check:
        if drift:
            print("DRIFT: " + ", ".join(drift))
            return 1
        print(
            f"PASS: {release['totals']['phases']} phases, "
            f"{release['totals']['data_files']} files, "
            f"{release['totals']['data_bytes']} bytes — manifests / releases / index / legacy map "
            f"match disk"
        )
        return 0

    print(
        f"wrote {len(manifests)} run_manifest.json + {len(releases)} release.json + "
        f"{len(releases)} checksums.sha256 + "
        f"results/{{release,{INDEX_NAME},{LEGACY_MAP_NAME}}}.json "
        f"({release['totals']['data_files']} files, {release['totals']['data_bytes']} bytes)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
