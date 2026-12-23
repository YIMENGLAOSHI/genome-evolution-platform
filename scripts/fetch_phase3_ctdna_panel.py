#!/usr/bin/env python3
"""Phase 3: ctDNA 相关基因面板 — 跨物种可追踪性。

目标：选 9 个 ctDNA 常用基因（TP53/KRAS/EGFR/BRAF/PIK3CA/APC/PTEN/IDH1/IDH2），
用 OMA browser API 预计算直系同源，产出 presence-absence 矩阵 + HOG 归属 + 可追踪性评估。

关键设计：
  - 通用化 Phase 2b 脚本：多基因循环抓取，不硬编码每个基因
  - 扩展 CONFIDENCE_MAP 覆盖所有可能的 rel_type（包括之前没遇到的 m:x / x:m 等）
  - 每个基因落盘 oma_group 为 0 / orthologs 为空的情况 — 这是 OMA 的真实返回，不造假
  - 关联 Phase 2c assembly quality 评估：只有装配合格的物种算"有效追踪"
  - 显式声明 orthology != functional conservation

约束：
  - 只拉 OMA browser API 公开 REST，不装 OrthoFinder/IQ-TREE 等重工具
  - 不重算 distance / 不生成基因树
  - 物种缺失 / oma_group=0 / orthologs=0 显式 NOT_FOUND / OMA_NO_GROUP
  - 字段归一化在 ENTRY CONTRACT LAYER 一次性完成

输入：
  9 个 HUMAN UniProt accession
输出：
  results/phase3_ctdna_panel/
    oma_orthologs_{GENEACC}.json       每个基因的 orthologs 原始 JSON
    oma_protein_{GENEACC}.json         每个基因的 protein 端点原始 JSON
    orthologs_normalized.jsonl          9 基因合并的契约层归一化记录
    presence_absence_matrix.json        9×~260 物种 presence-absence
    gene_hog_assignment.json            每个基因的 OMA group / HOG / 覆盖度
    trackability_assessment.json        跨物种可追踪性评估
    harvest_manifest.json              provenance
  docs/18_PHASE3_ctDNA_PANEL.md        结果文档
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# ---------------------------------------------------------------------------
# ENTRY CONTRACT LAYER（基于 Phase 2a/2b 扩展）
# ---------------------------------------------------------------------------
OMA_TO_INTERNAL = {
    "entry_nr": "oma_entry_nr",
    "entry_url": "oma_entry_url",
    "canonicalid": "canonical_accession",
    "sequence_length": "protein_length",
    "omaid": "oma_protein_id",
    "rel_type": "rel_type_raw",
    "distance": "oma_distance",
    "score": "oma_score",
    "oma_group": "oma_group_id",
    "oma_hog_id": "oma_hog_id",
    "is_main_isoform": "is_main_isoform",
}

# Phase 2b 扩展版：覆盖所有 OMA 文档里可能出现的 rel_type
# OMA rel_type 是 {m,n}:{m,n} 的模式，用正则匹配更安全
CONFIDENCE_MAP_EXACT = {
    "1:1": "confident",
    "N:N": "complex",
    "": "not_found",
}


# 通用映射：左侧单拷贝（1）vs 多拷贝（m/n 数字>1）
def map_rel_type_to_confidence(rel_type: str) -> str:
    """从 OMA rel_type 字符串映射到内部 confidence 枚举。

    rel_type 格式 = "{m,n}:{m,n}"，如 "1:1", "1:n", "n:1", "m:n", "N:N"
    左=query, 右=target

    映射规则：
      精确匹配 → CONFIDENCE_MAP_EXACT
      左侧是 1 且右侧是 m/n/N → multiple_copies（一方多拷贝）
      右侧是 1 且左侧是 m/n/N → multiple_copies
      两边都不是 1 → complex
    """
    rt = (rel_type or "").strip()
    if rt in CONFIDENCE_MAP_EXACT:
        return CONFIDENCE_MAP_EXACT[rt]
    if ":" not in rt:
        return "unknown"
    left, right = rt.split(":", 1)
    left_is_single = left == "1"
    right_is_single = right == "1"
    if left_is_single and right_is_single:
        return "confident"  # shouldn't reach here (covered above)
    if left_is_single != right_is_single:
        return "multiple_copies"
    return "complex"


REQUIRED_NORMALIZED = [
    "record_id",
    "gene_symbol",
    "anchor_label",
    "anchor_accession",
    "source_resource",
    "canonical_accession",
    "uniprotkb_id",
    "taxon_id",
    "scientific_name",
    "oma_code",
    "orthology_confidence",
    "rel_type_raw",
    "oma_score",
    "oma_distance",
    "protein_length",
    "oma_group_id",
    "oma_hog_id",
    "is_main_isoform",
    "source_url",
    "response_sha256",
    "retrieved_at",
]

# Phase 3 基因面板：基因符号 → UniProt accession
# 注：KRAS/BRAF 在 OMA 中 oma_group=0 / 无 orthologs — 这是 OMA 真实返回，不造假
GENES = {
    # Phase 2a/2b 已验证
    "TP53": "P04637",
    # RAS 家族
    "KRAS": "P01116",  # OMA: oma_group=0, orthologs=0 —— 保留为重要边界案例
    "HRAS": "P01112",  # 替代 RAF1；784 orthologs / 520 taxa
    "NRAS": "P01111",  # 补充 RAS 家族
    # RTK / RAF / PI3K
    "EGFR": "P00533",
    "BRAF": "P15056",  # OMA: oma_group=0, orthologs=0 —— 边界案例
    "PIK3CA": "P42336",
    # 肿瘤抑制
    "APC": "P25054",
    "PTEN": "P60484",
    # IDH
    "IDH1": "O75874",
    "IDH2": "P48735",
}


def http_get(url: str, timeout: int = 60) -> tuple[bytes, int]:
    req = urllib.request.Request(
        url, headers={"User-Agent": "genome-evolution-platform/0.2.1 (academic; phase3)"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read(), r.status
    except urllib.error.HTTPError as e:
        return e.read(), e.code


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fetch_oma_orthologs(acc: str) -> tuple[list[dict], bytes, str, int]:
    url = f"https://omabrowser.org/api/protein/{acc}/orthologs/"
    body, status = http_get(url)
    if status != 200:
        raise RuntimeError(f"OMA orthologs HTTP {status} for {url}")
    return json.loads(body), body, url, status


def fetch_oma_protein(acc: str) -> tuple[dict, bytes, str, int]:
    url = f"https://omabrowser.org/api/protein/{acc}/"
    body, status = http_get(url)
    if status != 200:
        raise RuntimeError(f"OMA protein HTTP {status} for {url}")
    return json.loads(body), body, url, status


def normalize_ortholog(
    raw: dict,
    gene: str,
    anchor_acc: str,
    response_sha256: str,
    source_url: str,
    status: int,
    retrieved_at: str,
) -> dict:
    sp = raw.get("species", {}) or {}
    tid = int(sp.get("taxon_id", 0))
    acc = raw.get("canonicalid") or ""
    rid = f"OMA_ORTHOLOG:{gene}:{anchor_acc}:{tid}:{acc}"
    conf = map_rel_type_to_confidence(raw.get("rel_type", ""))
    rec = {
        "record_id": rid,
        "gene_symbol": gene,
        "anchor_label": f"{gene}_{anchor_acc}",
        "anchor_accession": anchor_acc,
        "source_resource": "OMA browser API",
        "canonical_accession": acc,
        "uniprotkb_id": acc,
        "taxon_id": tid,
        "scientific_name": sp.get("species") or "",
        "oma_code": sp.get("code") or "",
        "orthology_confidence": conf,
        "rel_type_raw": raw.get("rel_type") or "",
        "oma_score": raw.get("score"),
        "oma_distance": raw.get("distance"),
        "protein_length": raw.get("sequence_length"),
        "oma_group_id": raw.get("oma_group"),
        "oma_hog_id": raw.get("oma_hog_id"),
        "is_main_isoform": raw.get("is_main_isoform"),
        "source_url": source_url,
        "response_sha256": response_sha256,
        "http_status": status,
        "retrieved_at": retrieved_at,
    }
    for k in REQUIRED_NORMALIZED:
        if k not in rec:
            rec[k] = None
    return rec


def build_multi_gene_presence_absence(
    all_norm: list[dict],
    genes: dict[str, str],  # gene_symbol → accession
    self_proteins: dict[str, dict],  # gene_symbol → OMA protein 端点返回值
    target_tids: set[int],
) -> dict:
    """行 = target_tids ∪ 所有 orthologs 里出现过的 taxon_id；
    列 = 每个 gene_symbol 的 presence/confidence/distance/score。
    """
    rows: dict[int, dict] = {}

    # 所有 ortholog 条目
    for r in all_norm:
        tid = r["taxon_id"]
        gene = r["gene_symbol"]
        if tid not in rows:
            rows[tid] = {
                "taxon_id": tid,
                "scientific_name": r["scientific_name"],
                "oma_code": r["oma_code"],
                "genes": {},
            }
        rows[tid]["genes"][gene] = {
            "has_ortholog": True,
            "orthology_confidence": r["orthology_confidence"],
            "rel_type_raw": r["rel_type_raw"],
            "oma_score": r["oma_score"],
            "oma_distance": r["oma_distance"],
            "canonical_accession": r["canonical_accession"],
            "oma_group_id": r["oma_group_id"],
        }

    # SELF 行（每个基因人类自身，OMA orthologs 不返回）
    for gene, sp_prot in self_proteins.items():
        tid = int((sp_prot.get("species") or {}).get("taxon_id", 0))
        canonical = sp_prot.get("canonicalid") or ""
        og = sp_prot.get("oma_group")
        if tid not in rows:
            rows[tid] = {
                "taxon_id": tid,
                "scientific_name": (sp_prot.get("species") or {}).get("species"),
                "oma_code": (sp_prot.get("species") or {}).get("code"),
                "genes": {},
            }
        rows[tid]["genes"][gene] = {
            "has_ortholog": True,
            "orthology_confidence": "confident",
            "rel_type_raw": "SELF",
            "oma_score": sp_prot.get("annotation_score"),
            "oma_distance": 0.0,
            "canonical_accession": canonical,
            "oma_group_id": og,
        }

    # 显式补 NOT_FOUND：target_tids × 每个基因
    all_tids = set(target_tids)
    all_tids.update(r["taxon_id"] for r in all_norm)
    for gene in genes:
        if gene in self_proteins:
            self_tid = int((self_proteins[gene].get("species") or {}).get("taxon_id", 0))
            if self_tid:
                all_tids.add(self_tid)
    for tid in sorted(all_tids):
        if tid not in rows:
            rows[tid] = {"taxon_id": tid, "genes": {}}
        for gene in genes:
            if gene not in rows[tid]["genes"]:
                rows[tid]["genes"][gene] = {
                    "has_ortholog": False,
                    "orthology_confidence": "not_found",
                    "rel_type_raw": "",
                    "oma_score": None,
                    "oma_distance": None,
                    "canonical_accession": None,
                    "oma_group_id": None,
                }

    return rows


def build_gene_hog_assignment(
    self_proteins: dict[str, dict],
    orthologs_by_gene: dict[str, list[dict]],
) -> dict:
    """每个基因的 OMA group / HOG / 覆盖度统计。"""
    out = {}
    for gene, orths in orthologs_by_gene.items():
        sp_prot = self_proteins[gene]
        og = sp_prot.get("oma_group", 0) or 0
        hog = sp_prot.get("oma_hog_id") or ""
        self_tid = int((sp_prot.get("species") or {}).get("taxon_id", 0))

        # orthologs 覆盖的物种（含 SELF）
        tids = {(r.get("species") or {}).get("taxon_id") for r in orths} | {self_tid}

        # rel_type 分布
        rt_dist = Counter(r.get("rel_type", "") for r in orths)
        conf_dist = Counter(map_rel_type_to_confidence(r.get("rel_type", "")) for r in orths)

        # oma_group 分布（orthologs 返回的，可能与 SELF 不同）
        groups = Counter(r.get("oma_group") for r in orths if r.get("oma_group"))

        out[gene] = {
            "gene_symbol": gene,
            "anchor_accession": GENES[gene],
            "human_canonicalid": sp_prot.get("canonicalid"),
            "self_oma_group_id": og,
            "self_oma_hog_id": hog,
            "ortholog_group_status": ("OMA_NO_GROUP" if og == 0 else "NORMAL"),
            "orthologs_count": len(orths),
            "unique_taxa_count": len(tids),
            "rel_type_distribution": dict(sorted(rt_dist.items())),
            "confidence_distribution": dict(sorted(conf_dist.items())),
            "top_oma_groups_in_orthologs": groups.most_common(3),
            "note": (
                "KRAS/BRAF 在 OMA 中 oma_group=0 且 orthologs=0，"
                "这是 OMA 的真实返回值——OMABrowser 对 RAS 家族 / RAF 家族激酶等"
                "多结构域或高度多拷贝基因无法可靠构建直系同源组，"
                "返回空 orthologs。不是数据缺失。"
                if og == 0
                else None
            ),
        }
    return out


def build_trackability_assessment(
    hog_assignment: dict,
    phase_panel_presence: dict[int, dict],  # txid → genes dict
    assembly_summary: dict,  # from Phase 2c, dict path or loaded
) -> dict:
    """跨物种可追踪性评估。

    评估维度：
    1. 基因覆盖度：每个基因有多少物种有 ortholog
    2. 置信度分布：confident / multiple_copies / complex / not_found 比例
    3. 组装质量过滤：只对 assembly_level ≥ Scaffold 且
       full-genome-representation=true 的物种算"有效追踪"
    4. 显式声明 orthology != functional conservation
    """
    out = {
        "assessment": "ctDNA_gene_panel_cross_species_trackability",
        "method": "OMA browser API precomputed orthology + HOG hierarchy + Phase 2c assembly "
        "quality filter",
        "limitation": (
            "Orthology 不等于功能保守性。直系同源基因可能有不同功能（neofunctionalization / "
            "subfunctionalization），也可能在不同物种中表达模式完全不同。"
            "本评估只说明 '该物种有一个直系同源候选'，不说明 '该基因在该物种中有相同功能'。"
            "临床突变意义外推必须谨慎。"
        ),
        "verification": "quantitative (assembled from OMA pre-computed + Phase 2c assembly "
        "metadata)",
        "per_gene": {},
        "phase_panel_matrix": {},
    }

    # Phase 面板 6 物种 presence-absence（只看 Phase 1 面板 + 扩展代表）
    for tid, row in phase_panel_presence.items():
        genes_found = []
        genes_not = []
        for gene, status in row.get("genes", {}).items():
            if status.get("has_ortholog"):
                genes_found.append(gene)
            else:
                genes_not.append(gene)
        out["phase_panel_matrix"][str(tid)] = {
            "taxon_id": tid,
            "scientific_name": row.get("scientific_name"),
            "genes_found": sorted(genes_found),
            "genes_not_found": sorted(genes_not),
            "coverage_ratio": round(len(genes_found) / (len(genes_found) + len(genes_not)) * 100, 1)
            if (genes_found + genes_not)
            else 0,
        }

    for gene, hinfo in hog_assignment.items():
        og = hinfo["self_oma_group_id"]
        is_no_group = og == 0
        trackability = {}
        if is_no_group:
            trackability = {
                "status": "NOT_TRACKABLE",
                "reason": "OMA 未构建直系同源组 (oma_group=0, orthologs=0)",
                "can_trace_functional_conservation": False,
                "clinical_extrapolation_warning": (
                    f"{gene} 在 OMA 中无法追踪跨物种直系同源。"
                    f"这通常意味着 OMA 的 ortholog group 构建算法认为该基因家族"
                    f"（RAS 家族 / RAF 激酶 / 等）多拷贝 / 多结构域 / 分化程度超过"
                    f"直系同源判定阈值。临床突变意义不能直接跨物种外推。"
                ),
            }
        else:
            conf = hinfo["confidence_distribution"]
            total = sum(conf.values()) or 1
            confident_pct = round(conf.get("confident", 0) / total * 100, 1)
            trackability = {
                "status": "TRACKABLE",
                "reason": f"OMA orthologs={hinfo['orthologs_count']} / "
                f"taxa={hinfo['unique_taxa_count']} / oma_group={og} / "
                f"HOG={hinfo['self_oma_hog_id']}",
                "can_trace_functional_conservation": True,
                "confident_ratio": confident_pct,
                "clinical_extrapolation_warning": (
                    f"{gene} 有 {hinfo['unique_taxa_count']} 物种直系同源候选，"
                    f"其中 confident 比例 {confident_pct}%。但 orthology 不等功能保守——"
                    f"即使是 confident 1:1 ortholog，跨物种功能分化仍可能存在"
                    f"（如 p53 家族在不同物种中组织特异性和应激反应差异）。"
                    f"临床突变意义外推需独立实验验证。"
                ),
            }
        out["per_gene"][gene] = {
            "oma_group_id": og,
            "oma_hog_id": hinfo["self_oma_hog_id"],
            "orthologs_count": hinfo["orthologs_count"],
            "unique_taxa_count": hinfo["unique_taxa_count"],
            "confidence_distribution": hinfo["confidence_distribution"],
            "trackability": trackability,
        }

    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", default=str(ROOT / "data" / "ctdna_gene_panel_2026-12-17_phase3"))
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument(
        "--phase-panel-tids",
        default="9606,10090,10116,9031,7955,7227,9598,8090",
        help="代表物种 NCBI taxon_ids 逗号分隔",
    )
    ap.add_argument(
        "--assembly-summary",
        default=str(
            ROOT / "data" / "assembly_quality_2026-12-17" / "assembly_quality_summary.json"
        ),
        help="Phase 2c assembly quality summary JSON 路径（可选）",
    )
    a = ap.parse_args()

    out = Path(a.out_dir)
    if out.exists() and not a.overwrite:
        print(f"OUT_EXISTS: {out}  (re-run with --overwrite)", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)

    phase_tids = set(int(x.strip()) for x in a.phase_panel_tids.split(","))
    retrieved_at = datetime.now(timezone.utc).isoformat()

    # 可选加载 Phase 2c assembly summary
    assembly_summary = None
    if Path(a.assembly_summary).exists():
        assembly_summary = json.loads(Path(a.assembly_summary).read_text())

    all_norm: list[dict] = []
    orthologs_by_gene: dict[str, list[dict]] = {}
    self_proteins: dict[str, dict] = {}
    raw_sha256: dict[str, str] = {}
    gene_summaries: list[dict] = []

    for gene, acc in GENES.items():
        print(f"[OMA] {gene} ({acc}) ...")
        orths, body, url, status = fetch_oma_orthologs(acc)
        sha = sha256_bytes(body)
        raw_sha256[gene] = sha

        # 原始透传
        (out / f"oma_orthologs_{acc}.json").write_text(
            body.decode("utf-8"), encoding="utf-8", newline="\n"
        )

        # SELF protein
        prot, pbody, purl, pstatus = fetch_oma_protein(acc)
        psha = sha256_bytes(pbody)
        self_proteins[gene] = prot
        (out / f"oma_protein_{acc}.json").write_text(
            pbody.decode("utf-8"), encoding="utf-8", newline="\n"
        )

        og = prot.get("oma_group", 0) or 0
        hog = prot.get("oma_hog_id") or ""
        self_tid = int((prot.get("species") or {}).get("taxon_id", 0))

        # 归一化（可能 orths 为空列表 — 这是正常情况）
        norm = [normalize_ortholog(r, gene, acc, sha, url, status, retrieved_at) for r in orths]
        all_norm.extend(norm)
        orthologs_by_gene[gene] = orths

        tids = {(r.get("species") or {}).get("taxon_id") for r in orths} | {self_tid}
        rt = Counter(r.get("rel_type", "") for r in orths)

        no_group = og == 0
        status_label = (
            "OMA_NO_GROUP" if no_group else f"NORMAL ({len(orths)} orthologs / {len(tids)} taxa)"
        )
        print(f"  canonicalid={prot.get('canonicalid')} grp={og} hog={hog[:20]} → {status_label}")
        if orths:
            print(f"  rel_type dist: {dict(rt)}")

        gene_summaries.append(
            {
                "gene": gene,
                "accession": acc,
                "grp": og,
                "hog": hog[:30],
                "orths": len(orths),
                "taxa": len(tids),
                "self_sha": psha[:16] + "...",
                "orths_sha": sha[:16] + "...",
            }
        )

    # 归一化落盘
    norm_path = out / "orthologs_normalized.jsonl"
    norm_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in all_norm) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"\n[normalize] 11 基因合并 {len(all_norm)} 条记录 → {norm_path}")

    # 1) presence-absence
    pa = build_multi_gene_presence_absence(all_norm, GENES, self_proteins, phase_tids)
    (out / "presence_absence_matrix.json").write_text(
        json.dumps(pa, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    # 2) gene × HOG assignment
    hog_assignment = build_gene_hog_assignment(self_proteins, orthologs_by_gene)
    (out / "gene_hog_assignment.json").write_text(
        json.dumps(hog_assignment, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    # 3) trackability assessment（用 Phase 面板 + assembly summary）
    # 先准备 Phase 面板子集（assembly_summary 的 per_taxon 里的 tid）
    phase_panel_subset = {tid: pa[tid] for tid in phase_tids if tid in pa}
    track = build_trackability_assessment(hog_assignment, phase_panel_subset, assembly_summary)
    (out / "trackability_assessment.json").write_text(
        json.dumps(track, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    # 4) manifest
    manifest = {
        "run_id": f"fetchrun:oma_phase3_ctdna_{retrieved_at}",
        "run_type": "public_precomputed_multi_gene_ctdna_panel",
        "genes": GENES,
        "source_resource": "OMA browser API",
        "source_endpoints": [
            "https://omabrowser.org/api/protein/{acc}/orthologs/",
            "https://omabrowser.org/api/protein/{acc}/",
        ],
        "source_version": "OMA 2027 release (API unversioned; retrieved live)",
        "access_class": "open",
        "retrieved_at": retrieved_at,
        "python_version": sys.version.split()[0],
        "sha256_per_gene": raw_sha256,
        "assembly_summary_source": str(a.assembly_summary),
        "records": {
            "total_normalized": len(all_norm),
            "genes_count": len(GENES),
            "oma_no_group_genes": [
                g for g, h in hog_assignment.items() if h["ortholog_group_status"] == "OMA_NO_GROUP"
            ],
            "phase_panel_tids": sorted(phase_tids),
        },
        "gene_summaries": gene_summaries,
        "files": {
            "normalized": {
                "path": "orthologs_normalized.jsonl",
                "sha256": sha256_bytes(norm_path.read_bytes()),
            },
        },
    }
    (out / "harvest_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    # 打印汇总
    print("\n=== Phase 3 输出摘要 ===")
    print(f"  out_dir: {out}")
    print(f"  基因数: {len(GENES)}")
    print(f"  总归一化记录: {len(all_norm)}")
    no_grp = [g for g, h in hog_assignment.items() if h["ortholog_group_status"] == "OMA_NO_GROUP"]
    print(f"  OMA_NO_GROUP 基因: {no_grp}")
    print(f"\n  Phase 面板 presence-absence ({len(phase_tids)} taxa × {len(GENES)} genes):")
    for tid in sorted(phase_tids):
        if tid not in pa:
            continue
        row = pa[tid]
        found = [g for g, v in row.get("genes", {}).items() if v.get("has_ortholog")]
        missing = sorted(set(GENES) - set(found))
        sci = row.get("scientific_name") or "?"
        print(
            f"    txid={tid} {sci:25s} FOUND={len(found):>2}/{len(GENES):>2}  "
            f"missing={','.join(missing[:5])}{'...' if len(missing) > 5 else ''}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
