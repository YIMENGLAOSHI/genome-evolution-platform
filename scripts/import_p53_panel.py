#!/usr/bin/env python3
"""Import p53 panel live harvest into SQLite registry (幂等).

跟 import_live_harvest.py 走同一条 SQLiteRegistryStore 后端，
  record_id 命名空间前缀保持一致（NCBI_TAXON 用于分类学，UniProtKB 用于蛋白），
  避免跨批次冲突。幂等：相同 record_id + 相同 payload 不重复插入。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from genome_evolution.registry.sqlite_store import SQLiteRegistryStore  # noqa: E402


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--panel-dir", default=str(ROOT / "data" / "p53_panel_2026-12-17"))
    ap.add_argument("--db", default=str(ROOT / "data" / "registry_seed" / "p53_panel.sqlite"))
    a = ap.parse_args()

    panel = Path(a.panel_dir)
    db = Path(a.db)

    tax_path = panel / "taxonomy.jsonl"
    prot_path = panel / "p53_family_proteins.jsonl"
    manifest_path = panel / "harvest_manifest.json"

    if not all(p.exists() for p in [tax_path, prot_path, manifest_path]):
        print(f"ERROR: missing files in {panel}", file=sys.stderr)
        return 2

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    def jsonl(p):
        return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]

    # --- 规范化 taxonomy records ---
    taxa_norm = []
    for raw in jsonl(tax_path):
        tid = str(raw["taxon_id"])
        rec = {
            "record_id": f"NCBI_TAXON:{tid}",
            "record_type": "taxon",
            "taxon_namespace_id": f"NCBI:{tid}",
            "taxon_id": int(tid),
            "scientific_name": raw.get("scientific_name"),
            "common_name": raw.get("common_name"),
            "rank": raw.get("rank"),
            "division": raw.get("division"),
            "source": raw.get("source"),
            "source_url": raw.get("source_url"),
            "source_response_sha256": raw.get("response_sha256"),
            "source_http_status": raw.get("http_status"),
            "retrieved_at": raw.get("retrieved_at"),
        }
        taxa_norm.append(rec)

    # --- 规范化 p53 family proteins ---
    prots_norm = []
    for raw in jsonl(prot_path):
        acc = raw["accession"]
        src = raw.get("provenance", {})
        rec = {
            "record_id": f"UniProtKB:{acc}",
            "record_type": "protein_metadata_observation",
            "protein_namespace": "UniProtKB",
            "protein_id": acc,
            "uniprot_accession": acc,
            "uniProtkb_id": raw.get("uniProtkbId"),
            "taxon_id": raw.get("taxon_id"),
            "organism_scientific_name": raw.get("organism_scientific_name"),
            "gene_symbol": raw.get("gene_symbol"),
            "protein_family": "p53",
            "protein_length": raw.get("protein_length"),
            "entry_version": raw.get("entry_version"),
            "protein_existence": raw.get("protein_existence"),
            "annotation_score": raw.get("annotation_score"),
            "reviewed": True,
            "source": src.get("source") or raw.get("source"),
            "source_query": src.get("query"),
            "source_url": src.get("source_url"),
            "source_response_sha256": src.get("response_sha256"),
            "source_http_status": src.get("http_status"),
            "retrieved_at": src.get("retrieved_at") or manifest.get("retrieved_at"),
        }
        prots_norm.append(rec)

    # --- 幂等导入 ---
    store = SQLiteRegistryStore(db)
    inserted = {"taxa": 0, "p53_family_proteins": 0}
    for r in taxa_norm:
        inserted["taxa"] += int(store.append("p53_taxa", r))
    for r in prots_norm:
        inserted["p53_family_proteins"] += int(store.append("p53_proteins", r))

    counts = {
        "p53_taxa": len(store.read("p53_taxa")),
        "p53_proteins": len(store.read("p53_proteins")),
    }

    summary = {
        "run_id": f"importrun:p53_panel_{datetime.now(timezone.utc).isoformat()}",
        "run_type": "idempotent_sqlite_import",
        "db_path": Path(db).as_posix(),
        "source_panel_dir": str(panel),
        "source_panel_sha256": sha256_file(manifest_path),
        "source_retrieved_at": manifest.get("retrieved_at"),
        "inserted_this_run": inserted,
        "collection_counts": counts,
        "total_records": sum(counts.values()),
        "software_version": "genome-evolution-platform 0.2.1 + Phase 1 live panel",
        "note": (
            "Live public metadata; UniProtKB reviewed protein annotations "
            "(Swiss-Prot, CC BY 4.0); NCBI Taxonomy ESummary public records. "
            "No sequence data, no clinical data, no raw reads. Import is idempotent; "
            "inserted_this_run may be zero on a repeat run."
        ),
    }
    out_path = panel / "import_summary.json"
    out_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
