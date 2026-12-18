from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOGS = {
    "data_sources.csv": ("source_id", 28),
    "software.csv": ("software_id", 16),
    "representative_taxa.csv": ("taxon_namespace_id", 17),
    "benchmark_panels.csv": ("problem", 8),
}
errors = []
counts = {}
for name, (key, expected_min) in CATALOGS.items():
    path = (
        ROOT
        / (
            "catalogs"
            if name.endswith(".csv") and name in {"data_sources.csv", "software.csv"}
            else "config"
        )
        / name
    )
    try:
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        ids = [r.get(key, "") for r in rows]
        if len(rows) < expected_min:
            errors.append(f"{name}: expected at least {expected_min} rows, got {len(rows)}")
        if any(not x for x in ids):
            errors.append(f"{name}: blank {key}")
        if len(ids) != len(set(ids)):
            errors.append(f"{name}: duplicate {key}")
        counts[name] = len(rows)
    except Exception as exc:
        errors.append(f"{name}: {exc}")
# Keep known representative taxonomy corrections from regressing.
try:
    tax_path = ROOT / "config" / "representative_taxa.csv"
    with tax_path.open(encoding="utf-8-sig", newline="") as f:
        taxa = list(csv.DictReader(f))
    panel = {r["scientific_name"]: r["taxon_namespace_id"] for r in taxa}
    if panel.get("Haloferax volcanii") != "NCBI:2246":
        errors.append(
            "Haloferax volcanii must use NCBI TaxID 2246 (407022 is Olivibacter domesticus)"
        )
except Exception as exc:
    errors.append(f"taxonomy correction check: {exc}")
if errors:
    print("FAIL\n" + "\n".join(errors))
    raise SystemExit(1)
print("PASS: " + ", ".join(f"{k}={v}" for k, v in counts.items()))
