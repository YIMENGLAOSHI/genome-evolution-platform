#!/usr/bin/env python3
"""从 phase4 driver_trackability.csv 批量生成 events 账本记录。

唯一写入入口：全部事件经 `scripts/ledger_append.py` 追加（不手改 jsonl）。
事件口径：每条 `trackable=yes` 的驱动基因生成 1 条 `unknown_event + candidate`
状态的 evolutionary_event——这是当前仓库能落地的最小充分形态：
  - event_type=unknown_event：因为只有跨物种可追踪性观察，没有 gene tree /
    presence-absence 证据推断 gene_duplication / gene_loss / HGT 等具体演化事件
  - status=candidate：prior 全部来自单一 independence_group ("oma")，过不了
    supported/validated 的 ≥2 独立证据组门槛（见 models/events.py 的
    REQUIRED_BY_EVENT + _assess_event_level 逻辑）。
    · 不伪造证据组，不填空值，如实报 candidate

输出：写入 data/registry/events.jsonl（经 ledger_append）。
幂等：同一 event_id 内容不变时 ledger_append 自动 no-op。
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER_APPEND = ROOT / "scripts" / "ledger_append.py"
PHASE4_ARTIFACTS = ROOT / "results" / "phase4_driver_trackability" / "R-2026-12-17.1" / "artifacts"
TRACKABILITY_CSV = PHASE4_ARTIFACTS / "trackability.csv"
PROVENANCE_REF = "provenance:uniprot:phase4:2026-12-17"
PRODUCER_RUN_ID = "run:phase4:fetch_driver_panel"
CREATED_UTC = "2026-12-20T23:00:00Z"
RELEASE_ID = "R-2026-12-17.1"
HUMAN_NCBI_TAXON = "ncbi:9606"


def _to_int(value: str | None) -> int | None:
    if value is None or value.strip() == "":
        return None
    try:
        return int(value)
    except ValueError:
        return None


def build_event(row: dict) -> dict | None:
    """从 trackability.csv 单行构建 1 条 candidate + unknown_event 记录。"""
    if row.get("trackable") != "yes":
        return None
    gene = row["gene"].strip()
    family_id = gene.lower()
    uniprot = row.get("uniprot", "").strip() or None
    oma_group_ids = [gid for gid in (row.get("oma_group_ids") or "").split(";") if gid]
    n_species = _to_int(row.get("n_species"))
    n_ortholog = _to_int(row.get("n_ortholog_records"))
    n_model_hits = _to_int(row.get("n_model_species_hit"))

    event_id = f"event:trackability:{gene}"
    record = {
        # ── event 主体（evolutionary_event schema）────────────────
        "event_id": event_id,
        "event_type": "unknown_event",
        "subject": {
            "family_id": family_id,
            **({"uniprot": uniprot} if uniprot else {}),
            **({"oma_group_ids": oma_group_ids} if oma_group_ids else {}),
        },
        "value": {
            **({"n_species": n_species} if n_species is not None else {}),
            **({"n_ortholog_records": n_ortholog} if n_ortholog is not None else {}),
            **({"n_model_species_hit": n_model_hits} if n_model_hits is not None else {}),
            "trackable": True,
        },
        "method": "oma_precomputed_orthology",
        "status": "candidate",
        "taxon_scope": [HUMAN_NCBI_TAXON],
        "time_scope": {"release": RELEASE_ID},
        "evidence": [
            {
                "evidence_id": f"evidence:trackability:{gene}:oma",
                "evidence_type": "evolutionary_rate",
                "source_uri": "https://omabrowser.org/api/",
                "method": "oma_precomputed_orthology",
                "date_accessed": "2026-12-17",
                "claim_scope": "cross_species_orthology_conservation",
                "independence_group": "oma",
                "level": "source_reported",
                "provenance_origin": "upstream_provider",
                "verification_flags": {},
            }
        ],
        "evidence_types": ["evolutionary_rate"],
        # ── 账本信封（ledger_append 强制要求）────────────────
        "record_id": event_id,
        "record_type": "events",
        "schema_version": "1.0.0",
        "provenance_ref": PROVENANCE_REF,
        "producer_run_id": PRODUCER_RUN_ID,
        "created_utc": CREATED_UTC,
    }
    return record


def append_one(record: dict, dry_run: bool = False) -> tuple[int, str]:
    """走 ledger_append.py 写单条记录。返回 (returncode, stdout)。"""
    if dry_run:
        print(json.dumps(record, ensure_ascii=False, indent=2))
        return 0, "(dry-run)"
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
        json.dump(record, tf, ensure_ascii=False)
        tmp_path = tf.name
    try:
        proc = subprocess.run(
            [
                sys.executable,
                str(LEDGER_APPEND),
                "--collection",
                "events",
                "--record-file",
                tmp_path,
                "--producer-run-id",
                PRODUCER_RUN_ID,
                "--created-utc",
                CREATED_UTC,
            ],
            capture_output=True,
            text=True,
            cwd=str(ROOT),
        )
        return proc.returncode, proc.stdout.strip() + (
            " " + proc.stderr.strip() if proc.stderr.strip() else ""
        )
    finally:
        with contextlib.suppress(OSError):
            os.unlink(tmp_path)


def load_trackable_rows() -> list[dict]:
    with open(TRACKABILITY_CSV, newline="") as f:
        rows = list(csv.DictReader(f))
    return [r for r in rows if r.get("trackable") == "yes"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="从 phase4 trackability.csv 批量生成 events")
    parser.add_argument("--dry-run", action="store_true", help="只打印不写账本")
    args = parser.parse_args(argv)

    if not TRACKABILITY_CSV.is_file():
        print(f"missing {TRACKABILITY_CSV}", file=sys.stderr)
        return 2

    rows = load_trackable_rows()
    print(f"trackable=yes 基因数: {len(rows)}")
    ok = 0
    fail = 0
    for row in rows:
        record = build_event(row)
        if record is None:
            continue
        rc, out = append_one(record, dry_run=args.dry_run)
        if rc == 0:
            ok += 1
            if not args.dry_run:
                print(out.splitlines()[-1] if out else "", end="  ")
        else:
            fail += 1
            print(f"FAIL {record['event_id']}: {out}", file=sys.stderr)
    print(f"\n写入完成: ok={ok} fail={fail}")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
