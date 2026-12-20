#!/usr/bin/env python3
"""从 events.jsonl + prior_bundle.json 投影 evidence_projection.csv。

contract v1 5 文件里的 evidence_projection.csv 是空的（只有表头）。
events 实例化之后，账本里有 82 条 candidate + unknown_event，每条带 1 条
evidence 条目；prior_bundle.json 里每个 prior 有 not_valid_for 和 applies_to。

这个脚本按如下规则投影到 CSV：

  id        = evidence.evidence_id
  statement = "<gene> 在 <n_species> 个跨物种组装中可追踪，"
              "ortholog 记录数=<n_ortholog_records>，trackable=yes"
  level     = evidence.level（source_reported / computed / ...）
  anchor    = "<claim_scope>@<taxon_scope>/<family_id>"
  scope     = "<lineage>@<time_scope>"
  forbids   = prior.not_valid_for 分号拼接（join ";"）

不造假、不填空值：
  · prior 找不到 → 跳过（不写一行占位符）
  · evidence 数组空 → 跳过
  · event.status != candidate → 跳过（只投影已声明"可追踪"的事件）

跑完 export_contract_v1.py 让 manifest.json 重新算 sha256，然后跑 interface_gate.py
让 G6 确认字段对得上。
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVENTS_JSONL = ROOT / "data" / "registry" / "events.jsonl"
PRIOR_BUNDLE = ROOT / "exports" / "ctdna_contract_v1" / "prior_bundle.json"
OUTPUT_CSV = ROOT / "exports" / "ctdna_contract_v1" / "evidence_projection.csv"
COLUMNS = ["id", "statement", "level", "anchor", "scope", "forbids"]


def _extract_gene_from_event_id(event_id: str) -> str | None:
    # "event:trackability:AKT1" → "AKT1"
    parts = event_id.split(":")
    return parts[-1] if len(parts) >= 3 else None


def _prior_index() -> dict[str, dict]:
    pb = json.loads(PRIOR_BUNDLE.read_text(encoding="utf-8"))
    idx: dict[str, dict] = {}
    for prior in pb.get("priors", []):
        pid = prior.get("prior_id", "")
        gene = pid.split(":")[-1] if ":" in pid else pid
        idx[gene] = prior
    return idx


def _statement_from_event(event: dict, gene: str) -> str:
    value = event.get("value", {})
    n_species = value.get("n_species", "?")
    n_orth = value.get("n_ortholog_records", "?")
    n_hits = value.get("n_model_species_hit", "?")
    trackable = value.get("trackable")
    trackable_str = "可追踪" if trackable else "未追踪"
    return (
        f"{gene} 在 {n_species} 个跨物种组装中{trackable_str}，"
        f"ortholog 记录数={n_orth}，模型物种命中={n_hits}"
    )


def _anchor_from_event(event: dict, evidence: dict) -> str:
    subject = event.get("subject", {})
    scope = evidence.get("claim_scope", "unknown")
    taxon_scope = event.get("taxon_scope", ["ncbi:9606"])[0]
    family_id = subject.get("family_id", "?")
    return f"{scope}@{taxon_scope}/{family_id}"


def _scope_from_event(event: dict, prior: dict | None) -> str:
    lineage = "eutheria"
    if prior:
        applies_to = prior.get("applies_to", {})
        lineage = applies_to.get("lineage", lineage)
    time_scope = event.get("time_scope", {})
    release = time_scope.get("release", "?")
    return f"{lineage}@{release}"


def _forbids_from_prior(prior: dict | None) -> str:
    if prior is None:
        return ""
    nvvf = prior.get("not_valid_for") or []
    return ";".join(nvvf)


def iterate_projections() -> list[dict]:
    if not EVENTS_JSONL.is_file():
        raise SystemExit(f"events.jsonl 不存在，先跑 scripts/generate_events_from_trackability.py")
    if not PRIOR_BUNDLE.is_file():
        raise SystemExit(f"prior_bundle.json 不存在，先跑 scripts/export_contract_v1.py")

    prior_idx = _prior_index()
    projections: list[dict] = []
    skipped_no_prior = 0
    skipped_no_evidence = 0
    skipped_status_not_candidate = 0

    for lineno, line in enumerate(EVENTS_JSONL.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        event = json.loads(line)
        if event.get("status") != "candidate":
            skipped_status_not_candidate += 1
            continue
        gene = _extract_gene_from_event_id(event.get("event_id", ""))
        if not gene:
            continue
        prior = prior_idx.get(gene)
        if prior is None:
            skipped_no_prior += 1
            print(f"  SKIP prior 未找到: {gene}", file=sys.stderr)
            continue
        evidences = event.get("evidence") or []
        if not evidences:
            skipped_no_evidence += 1
            print(f"  SKIP evidence 数组空: {gene}", file=sys.stderr)
            continue
        for ev in evidences:
            row = {
                "id": ev["evidence_id"],
                "statement": _statement_from_event(event, gene),
                "level": ev["level"],
                "anchor": _anchor_from_event(event, ev),
                "scope": _scope_from_event(event, prior),
                "forbids": _forbids_from_prior(prior),
            }
            projections.append(row)

    print(
        f"projections={len(projections)}  skipped_no_prior={skipped_no_prior} "
        f"skipped_no_evidence={skipped_no_evidence} "
        f"skipped_status_not_candidate={skipped_status_not_candidate}"
    )
    return projections


def write_csv(rows: list[dict]) -> None:
    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="events + prior_bundle → evidence_projection.csv")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    rows = iterate_projections()
    if args.dry_run:
        print("── sample ──")
        for r in rows[:3]:
            print(json.dumps(r, ensure_ascii=False))
        return 0
    write_csv(rows)
    print(f"WROTE: {len(rows)} rows -> {OUTPUT_CSV}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
