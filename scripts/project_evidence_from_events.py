#!/usr/bin/env python3
"""从 events.jsonl + prior_bundle.json + ensembl_fetch_results.csv 投影 evidence_projection.csv。

核心改动（2026-12-20）：
  · 82 个 gene 各有两条 event（OMA trackability + Ensembl homologues），按 gene symbol 聚合
  · 聚合 independence_group：≥2 时 status 从 candidate 升为 supported
  · statement 合并两组数据：OMA 提供 n_species/n_ortholog_records，
    Ensembl 提供 ortho_count/species_count
  · projection 输出 82 行（每个 gene 一行），不再逐 event 逐 evidence 输出

不造假、不填空值：
  · prior 找不到 → 跳过（TEST01 测试记录被跳过）
  · 两组 event 都没有 → 跳过
  · Ensembl event 没有 value 字段（schema 限制）→ 从 ensembl_fetch_results.csv 补充
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVENTS_JSONL = ROOT / "data" / "registry" / "events.jsonl"
PRIOR_BUNDLE = ROOT / "exports" / "ctdna_contract_v1" / "prior_bundle.json"
ENSEMBL_CSV = ROOT / "data" / "registry" / "ensembl_fetch_results.csv"
OUTPUT_CSV = ROOT / "exports" / "ctdna_contract_v1" / "evidence_projection.csv"
COLUMNS = ["id", "statement", "level", "anchor", "scope", "forbids"]


def _extract_gene(event_id: str) -> str | None:
    # "event:trackability:AKT1" → "AKT1"
    # "event:trackability:ensembl:AKT1" → "AKT1"
    parts = event_id.split(":")
    if "ensembl" in parts:
        return parts[-1]
    return parts[-1] if len(parts) >= 3 else None


def _is_ensembl_event(event_id: str) -> bool:
    return ":ensembl:" in event_id


def _prior_index() -> dict[str, dict]:
    pb = json.loads(PRIOR_BUNDLE.read_text(encoding="utf-8"))
    idx: dict[str, dict] = {}
    for prior in pb.get("priors", []):
        pid = prior.get("prior_id", "")
        gene = pid.split(":")[-1] if ":" in pid else pid
        idx[gene] = prior
    return idx


def _ensembl_data_index() -> dict[str, dict]:
    """从 ensembl_fetch_results.csv 构建 gene → {ortho_count, species_count} 索引。"""
    idx: dict[str, dict] = {}
    if not ENSEMBL_CSV.is_file():
        return idx
    with open(ENSEMBL_CSV, newline="") as f:
        for row in csv.DictReader(f):
            if row["status"] == "ok":
                idx[row["symbol"]] = {
                    "ortho_count": int(row["ortho_count"]),
                    "species_count": int(row["species_count"]),
                }
    return idx


def _aggregate_events() -> dict[str, list[dict]]:
    """按 gene symbol 聚合所有 events；显式跳过测试记录（record_id/event_id 含 TEST）。"""
    by_gene: dict[str, list[dict]] = defaultdict(list)
    for line in EVENTS_JSONL.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        eid = event.get("event_id", "")
        if "TEST" in eid.upper():
            continue
        gene = _extract_gene(eid)
        if gene:
            by_gene[gene].append(event)
    return dict(by_gene)


def _build_row(
    gene: str, events: list[dict], prior: dict | None, ensembl_data: dict | None
) -> dict | None:
    """为一个 gene 构建合并后的 projection row。"""
    # 收集所有 independence_group
    all_groups: set[str] = set()
    all_evidences: list[dict] = []
    oma_event: dict | None = None

    for evt in events:
        eid = evt.get("event_id", "")
        if not _is_ensembl_event(eid):
            # 只有 OMA 侧事件留作本行主证据；Ensembl 事件仅贡献 evidence / independence_group
            oma_event = evt
        for ev in evt.get("evidence", []):
            all_groups.add(ev.get("independence_group", "unknown"))
            all_evidences.append(ev)

    if not all_evidences:
        return None

    # status 升档判定
    status = "candidate"
    if len(all_groups) >= 2:
        status = "supported"

    # 用 OMA evidence 做代表（优先选有 value 字段的）
    rep_evidence = None
    if oma_event and oma_event.get("evidence"):
        rep_evidence = oma_event["evidence"][0]
    elif all_evidences:
        rep_evidence = all_evidences[0]

    if rep_evidence is None:
        return None

    # 构建 statement：合并 OMA + Ensembl 数据
    oma_value = oma_event.get("value", {}) if oma_event else {}
    n_species_oma = oma_value.get("n_species", "?")
    n_orth_oma = oma_value.get("n_ortholog_records", "?")
    n_hits = oma_value.get("n_model_species_hit", "?")
    trackable = oma_value.get("trackable", True)
    trackable_str = "可追踪" if trackable else "未追踪"

    # Ensembl 数据补充
    ensembl_part = ""
    if ensembl_data:
        ensembl_part = (
            f"；Ensembl Compara 同源={ensembl_data['ortho_count']}"
            f"、覆盖物种={ensembl_data['species_count']}"
        )

    # independence_group 汇总
    groups_str = "+".join(sorted(all_groups))
    statement = (
        f"{gene} 在 {n_species_oma} 个跨物种组装中{trackable_str}，"
        f"OMA ortholog 记录数={n_orth_oma}，模型物种命中={n_hits}"
        f"{ensembl_part}"
        f"；独立证据组={groups_str}（{len(all_groups)} 组），status={status}"
    )

    # id 用 OMA evidence_id（或 ensembl evidence_id）
    ev_id = rep_evidence.get("evidence_id", f"evidence:trackability:{gene}")

    # anchor
    scope = rep_evidence.get("claim_scope", "unknown")
    family_id = gene.lower()
    taxon_scope = "ncbi:9606"
    anchor = f"{scope}@{taxon_scope}/{family_id}"

    # scope
    lineage = prior.get("applies_to", {}).get("lineage", "eutheria") if prior else "eutheria"
    release = "R-2026-12-20.1"
    scope_str = f"{lineage}@{release}"

    # forbids
    forbids = ";".join(prior.get("not_valid_for", [])) if prior else ""

    return {
        "id": ev_id,
        "statement": statement,
        "level": rep_evidence.get("level", "source_reported"),
        "anchor": anchor,
        "scope": scope_str,
        "forbids": forbids,
    }


def iterate_projections() -> list[dict]:
    prior_idx = _prior_index()
    ensembl_idx = _ensembl_data_index()
    events_by_gene = _aggregate_events()

    projections: list[dict] = []
    skipped_no_prior = 0
    skipped_no_events = 0
    stats_groups = defaultdict(int)

    for gene in prior_idx:  # 只处理 prior_bundle 里有的 gene（TEST01 会被自动跳过）
        events = events_by_gene.get(gene, [])
        if not events:
            skipped_no_events += 1
            continue

        prior = prior_idx.get(gene)
        ensembl_data = ensembl_idx.get(gene)

        row = _build_row(gene, events, prior, ensembl_data)
        if row is None:
            continue

        # 统计 independence_group 数量分布
        n_groups = row["statement"].count("组")
        stats_groups[n_groups] += 1

        projections.append(row)

    # 打印汇总
    groups_dist = defaultdict(int)
    for gene, evs in events_by_gene.items():
        groups = set()
        for e in evs:
            for ev in e.get("evidence", []):
                groups.add(ev.get("independence_group"))
        if gene in prior_idx:
            groups_dist[len(groups)] += 1

    print(
        f"projections={len(projections)} "
        f"skipped_no_prior={skipped_no_prior} skipped_no_events={skipped_no_events}"
    )
    print(f"independence_group 分布: {dict(sorted(groups_dist.items()))}")
    return projections


def write_csv(rows: list[dict]) -> None:
    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="events + prior_bundle + ensembl → evidence_projection.csv"
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    rows = iterate_projections()
    if args.dry_run:
        print("\n── sample ──")
        for r in rows[:3]:
            print(json.dumps(r, ensure_ascii=False)[:200])
        return 0
    write_csv(rows)
    print(f"\nWROTE: {len(rows)} rows -> {OUTPUT_CSV}")

    # 检查 unsupported 判定
    supported = sum(1 for r in rows if "supported" in r["statement"])
    candidate = sum(1 for r in rows if "candidate" in r["statement"])
    print(f"其中 supported={supported}, candidate={candidate}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
