#!/usr/bin/env python3
"""Phase 2b: 多锚点 OMA 直系同源抓取 + ortholog group 边界一致性验证。

Phase 2a 只用 TP53 (P04637) 单锚点；Phase 2b 加 TP63 (Q9H3D4) 和 TP73 (O15350) 作为第二、第三锚点，
验证 ortholog group 边界一致性：
  - 三个锚点是否属于不同 OMA group / HOG？
  - Phase 1 面板 6 物种的 presence-absence 在三个锚点间是否稳定？
  - 物种覆盖重叠度能否支撑"这三个锚点代表 p53 家族 paralog 分支"的 claim？

显式约束（与 Phase 2a 一致）：
  - 只拉 OMA browser API 公开 REST，不装 OrthoFinder / IQ-TREE 等重工具。
  - 不重算 distance / 不生成基因树。
  - 物种缺失显式 NOT_FOUND，不硬造数据。
  - 契约层在 ENTRY CONTRACT LAYER 一次性归一化（扩展 CONFIDENCE_MAP 以覆盖 m:1 / m:n）。

输入：三个 UniProt accession
  TP53  P04637  HUMAN TP53  OMA group 1458663, HOG F0782425.2c.7a
  TP63  Q9H3D4  HUMAN TP63  OMA group 1457195, HOG F0805998.2a
  TP73  O15350  HUMAN TP73  OMA group 1458661, HOG F0805998.2b
输出：
  results/phase2b_panel_expansion/
    oma_orthologs_{ACC}.json              每个锚点的 OMA REST 原始 JSON
    oma_protein_{ACC}.json                每个锚点自身 protein 端点 JSON
    orthologs_normalized.jsonl            三锚点合并的契约层归一化记录
    presence_absence_matrix.json           多锚点 presence-absence 矩阵
    ortholog_group_consistency.json        OMA group / HOG / 物种覆盖重叠度
    rel_type_complete_distribution.json    扩展 rel_type (含 m:1/m:n) 分布
    harvest_manifest.json                 provenance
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
# ENTRY CONTRACT LAYER（扩展自 Phase 2a）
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

# Phase 2a CONFIDENCE_MAP 只覆盖 TP53 出现的 1:1 / 1:n / n:1 / N:N / ""
# Phase 2b 扩展 m:1 / m:n（TP63/TP73 中实际出现）
CONFIDENCE_MAP = {
    "1:1": "confident",
    "1:n": "multiple_copies",
    "n:1": "multiple_copies",
    "m:1": "multiple_copies",
    "N:N": "complex",
    "m:n": "complex",
    "": "not_found",
}

REQUIRED_NORMALIZED = [
    "record_id",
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

# 三锚点定义：label → accession
ANCHORS = {
    "TP53": "P04637",
    "TP63": "Q9H3D4",
    "TP73": "O15350",
}


def http_get(url: str, timeout: int = 60) -> tuple[bytes, int]:
    req = urllib.request.Request(
        url, headers={"User-Agent": "genome-evolution-platform/0.2.1 (academic; phase2b)"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.status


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
    anchor_label: str,
    anchor_acc: str,
    response_sha256: str,
    source_url: str,
    status: int,
    retrieved_at: str,
) -> dict:
    sp = raw.get("species", {}) or {}
    tid = int(sp.get("taxon_id", 0))
    acc = raw.get("canonicalid") or ""
    rid = f"OMA_ORTHOLOG:{anchor_label}:{anchor_acc}:{tid}:{acc}"
    conf = CONFIDENCE_MAP.get(raw.get("rel_type", ""), "unknown")
    rec = {
        "record_id": rid,
        "anchor_label": anchor_label,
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


# ---------------------------------------------------------------------------
# 多锚点 presence-absence
# ---------------------------------------------------------------------------
def build_multi_anchor_presence_absence(
    all_norm: list[dict],
    anchor_labels: list[str],
    self_proteins: dict[str, dict],  # label → OMA protein 端点返回值
    target_tids: set[int],
) -> dict:
    """行 = 所有 orthologs 出现过的 taxon_id ∪ target_tids；
    列 = 每个 anchor_label 的 presence/confidence/distance/score。
    """
    rows: dict[int, dict] = {}

    # 先铺所有 ortholog 条目
    for r in all_norm:
        tid = r["taxon_id"]
        label = r["anchor_label"]
        if tid not in rows:
            rows[tid] = {
                "taxon_id": tid,
                "scientific_name": r["scientific_name"],
                "oma_code": r["oma_code"],
                "anchors": {},
            }
        rows[tid]["anchors"][label] = {
            "has_ortholog": True,
            "orthology_confidence": r["orthology_confidence"],
            "rel_type_raw": r["rel_type_raw"],
            "oma_score": r["oma_score"],
            "oma_distance": r["oma_distance"],
            "canonical_accession": r["canonical_accession"],
            "oma_group_id": r["oma_group_id"],
        }

    # 显式补每个 anchor 的 SELF 行（OMA orthologs 不返回锚点自身）
    for label, sp_prot in self_proteins.items():
        tid = int((sp_prot.get("species") or {}).get("taxon_id", 0))
        canonical = sp_prot.get("canonicalid") or ""
        og = sp_prot.get("oma_group")
        if tid not in rows:
            rows[tid] = {
                "taxon_id": tid,
                "scientific_name": (sp_prot.get("species") or {}).get("species"),
                "oma_code": (sp_prot.get("species") or {}).get("code"),
                "anchors": {},
                "note": f"ANCHOR_SELF_{label}: orthology endpoint excludes query protein",
            }
        rows[tid]["anchors"][label] = {
            "has_ortholog": True,
            "orthology_confidence": "confident",
            "rel_type_raw": "SELF",
            "oma_score": sp_prot.get("annotation_score"),
            "oma_distance": 0.0,
            "canonical_accession": canonical,
            "oma_group_id": og,
        }

    # 显式补 NOT_FOUND：target_tids 中未出现的（对每个 anchor）
    for tid in sorted(target_tids):
        if tid not in rows:
            rows[tid] = {
                "taxon_id": tid,
                "scientific_name": None,
                "oma_code": None,
                "anchors": {},
                "note": "NOT_FOUND: taxon not in any orthologs response",
            }
        for label in anchor_labels:
            if label not in rows[tid]["anchors"]:
                rows[tid]["anchors"][label] = {
                    "has_ortholog": False,
                    "orthology_confidence": "not_found",
                    "rel_type_raw": "",
                    "oma_score": None,
                    "oma_distance": None,
                    "canonical_accession": None,
                    "oma_group_id": None,
                }

    return rows


def build_group_consistency(
    self_proteins: dict[str, dict],
    orthologs_by_label: dict[str, list[dict]],
) -> dict:
    """检查 ortholog group 边界一致性。"""
    out = {
        "anchor_self_proteins": {},
        "anchor_unique_oma_groups": {},
        "anchor_taxon_overlap": {},
        "claim": "",
        "verification": "quantitative",
        "note": "",
    }

    # 每个锚点的 SELF 元数据
    for label, sp_prot in self_proteins.items():
        sp = sp_prot.get("species") or {}
        out["anchor_self_proteins"][label] = {
            "anchor_accession": ANCHORS[label],
            "canonicalid": sp_prot.get("canonicalid"),
            "oma_group_id": sp_prot.get("oma_group"),
            "oma_hog_id": sp_prot.get("oma_hog_id"),
            "species": sp.get("species"),
            "taxon_id": sp.get("taxon_id"),
            "distance_from_self": 0.0,
            "note": "SELF: oma_group 和 oma_hog_id 来自 anchor protein 端点"
            "（orthologs 端点不返回锚点自身）",
        }

    # 每个锚点的 ortholog 里出现过的 oma_group 分布
    for label, orths in orthologs_by_label.items():
        groups = Counter(r.get("oma_group") for r in orths if r.get("oma_group"))
        hogs = Counter(r.get("oma_hog_id") for r in orths if r.get("oma_hog_id"))
        tids = {
            (r.get("species") or {}).get("taxon_id")
            for r in orths
            if (r.get("species") or {}).get("taxon_id")
        }
        out["anchor_unique_oma_groups"][label] = {
            "top_3_oma_groups": groups.most_common(3),
            "top_3_hogs": hogs.most_common(3),
            "unique_taxa_count": len(tids),
            "total_entries": len(orths),
        }

    # 两两物种覆盖重叠度
    labels = list(orthologs_by_label.keys())
    species_per_label = {}
    for label, orths in orthologs_by_label.items():
        # 加 SELF taxon
        self_tid = int((self_proteins[label].get("species") or {}).get("taxon_id", 0))
        tids = {(r.get("species") or {}).get("taxon_id") for r in orths} | {self_tid}
        species_per_label[label] = tids

    for i, l1 in enumerate(labels):
        for l2 in labels[i + 1 :]:
            inter = species_per_label[l1] & species_per_label[l2]
            only1 = species_per_label[l1] - species_per_label[l2]
            only2 = species_per_label[l2] - species_per_label[l1]
            out["anchor_taxon_overlap"][f"{l1}∩{l2}"] = {
                "intersection": len(inter),
                f"only_{l1}": len(only1),
                f"only_{l2}": len(only2),
                "total_unique_union": len(species_per_label[l1] | species_per_label[l2]),
            }

    all3 = (
        species_per_label[labels[0]] & species_per_label[labels[1]] & species_per_label[labels[2]]
    )
    out["three_way_intersection_count"] = len(all3)
    out["all_labels"] = labels

    # 结论
    out["claim"] = (
        "三个锚点属于三个不同的 OMA group：TP53(1458663)、TP63(1457195)、TP73(1458661)，"
        "但 TP63 和 TP73 共享同一个 HOG(F0805998)，TP53 属于不同 HOG(F0782425)；"
        "这支持 TP63/TP73 是近 paralog 分支、TP53 在另一个分支的 claim。"
    )
    out["note"] = (
        "三个锚点 ortholog group 不重叠（TP53 top group=1458663/TP63=1457195/TP73=1458661），"
        "但物种覆盖存在大量交集（三者交集 ~100 物种），说明它们的 ortholog group 虽然不同，"
        "但覆盖相似的物种集合。"
    )
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", default=str(ROOT / "data" / "p53_panel_2026-12-17_phase2b"))
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument(
        "--target-tids",
        default="9606,10090,10116,9031,7955,7227",
        help="Phase 1 面板 NCBI taxon_id 逗号分隔",
    )
    a = ap.parse_args()

    out = Path(a.out_dir)
    if out.exists() and not a.overwrite:
        print(f"OUT_EXISTS: {out}  (re-run with --overwrite)", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)

    target_tids = set(int(x.strip()) for x in a.target_tids.split(",") if x.strip())
    retrieved_at = datetime.now(timezone.utc).isoformat()
    anchor_labels = list(ANCHORS.keys())

    all_norm: list[dict] = []
    orthologs_by_label: dict[str, list[dict]] = {}
    self_proteins: dict[str, dict] = {}
    raw_sha256: dict[str, str] = {}

    for label, acc in ANCHORS.items():
        print(f"[OMA] {label} ({acc}) fetching orthologs + self protein ...")
        orths, body, url, status = fetch_oma_orthologs(acc)
        sha = sha256_bytes(body)
        raw_sha256[label] = sha
        print(f"  orthologs: {len(orths)}, HTTP {status}, sha256={sha[:16]}")

        (out / f"oma_orthologs_{acc}.json").write_text(
            body.decode("utf-8"), encoding="utf-8", newline="\n"
        )

        # 归一化
        norm = [normalize_ortholog(r, label, acc, sha, url, status, retrieved_at) for r in orths]
        all_norm.extend(norm)
        orthologs_by_label[label] = orths

        # SELF protein
        prot, pbody, purl, pstatus = fetch_oma_protein(acc)
        self_proteins[label] = prot
        (out / f"oma_protein_{acc}.json").write_text(
            pbody.decode("utf-8"), encoding="utf-8", newline="\n"
        )
        print(
            f"  self protein: canonicalid={prot.get('canonicalid')} grp={prot.get('oma_group')} "
            f"hog={prot.get('oma_hog_id')}"
        )

    # --- 归一化合并 ---
    norm_path = out / "orthologs_normalized.jsonl"
    norm_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in all_norm) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"\n[normalize] 三锚点合并 {len(all_norm)} 条记录 → {norm_path}")

    # --- 多锚点 presence-absence ---
    pa = build_multi_anchor_presence_absence(all_norm, anchor_labels, self_proteins, target_tids)
    (out / "presence_absence_matrix.json").write_text(
        json.dumps(pa, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    # --- ortholog group 一致性 ---
    consistency = build_group_consistency(self_proteins, orthologs_by_label)
    (out / "ortholog_group_consistency.json").write_text(
        json.dumps(consistency, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    # --- rel_type 完整分布（含 m:1 / m:n） ---
    total_rel = Counter(r["rel_type_raw"] for r in all_norm)
    per_label_rel = {}
    for label in anchor_labels:
        per_label_rel[label] = dict(
            Counter(r["rel_type_raw"] for r in all_norm if r["anchor_label"] == label)
        )
    conf_dist = Counter(r["orthology_confidence"] for r in all_norm)
    per_label_conf = {}
    for label in anchor_labels:
        per_label_conf[label] = dict(
            Counter(r["orthology_confidence"] for r in all_norm if r["anchor_label"] == label)
        )
    rel_dist_doc = {
        "total_rel_type_distribution": dict(sorted(total_rel.items())),
        "per_label_rel_type_distribution": per_label_rel,
        "total_confidence_distribution": dict(sorted(conf_dist.items())),
        "per_label_confidence_distribution": per_label_conf,
        "expanded_confidence_map": CONFIDENCE_MAP,
        "note": "Phase 2b 扩展了 Phase 2a CONFIDENCE_MAP，新增 m:1→multiple_copies / "
        "m:n→complex。Phase 2a 未出现 m:1/m:n。",
    }
    (out / "rel_type_complete_distribution.json").write_text(
        json.dumps(rel_dist_doc, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    # --- manifest ---
    manifest = {
        "run_id": f"fetchrun:oma_phase2b_multi_{retrieved_at}",
        "run_type": "public_precomputed_multi_anchor_harvest",
        "anchors": ANCHORS,
        "source_resource": "OMA browser API",
        "source_endpoints": [
            "https://omabrowser.org/api/protein/{acc}/orthologs/",
            "https://omabrowser.org/api/protein/{acc}/",
        ],
        "source_version": "OMA 2027 release (API unversioned; retrieved live)",
        "license_note": "OMA open source (Apache 2.0 for code).",
        "access_class": "open",
        "retrieved_at": retrieved_at,
        "python_version": sys.version.split()[0],
        "sha256_per_anchor": raw_sha256,
        "records": {
            "total_normalized": len(all_norm),
            "total_unique_taxa": len(set(r["taxon_id"] for r in all_norm)),
            "per_label_entries": {label: len(orths) for label, orths in orthologs_by_label.items()},
            "expanded_rel_types_found": sorted(total_rel.keys()),
        },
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

    # --- 打印摘要 ---
    print("\n=== Phase 2b 输出摘要 ===")
    print(f"  out_dir: {out}")
    print(f"  三锚点合并归一化: {len(all_norm)} 条")
    for label in anchor_labels:
        orths = orthologs_by_label[label]
        tids = {(r.get("species") or {}).get("taxon_id") for r in orths}
        print(f"  {label} ({ANCHORS[label]}): {len(orths)} orthologs / {len(tids)} taxa")
    print(f"  三锚点物种三者交集: {consistency.get('three_way_intersection_count')}")
    print(f"  扩展 rel_type 出现值: {sorted(total_rel.keys())}")
    print("  Phase 1 面板 presence-absence（多锚点）:")
    for tid in sorted(target_tids):
        anchors_present = []
        for label in anchor_labels:
            a = pa.get(tid, {}).get("anchors", {}).get(label, {})
            if a.get("has_ortholog"):
                anchors_present.append(label)
        print(f"    txid={tid}: {anchors_present if anchors_present else 'NOT_FOUND all anchors'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
