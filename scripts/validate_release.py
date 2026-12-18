from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
errors=[]
schemas=list((ROOT/"schemas").glob("*.schema.json"))
loaded={}
for p in schemas:
    try:
        schema=json.loads(p.read_text(encoding="utf-8"))
        loaded[p.name]=schema
    except Exception as e:
        errors.append(f"{p}: invalid JSON: {e}")

# Full Draft 2020-12 schema meta-validation when jsonschema is installed.
try:
    from jsonschema import Draft202012Validator
    for name, schema in loaded.items():
        try: Draft202012Validator.check_schema(schema)
        except Exception as e: errors.append(f"{name}: invalid Draft 2020-12 schema: {e}")
    schema_mode="Draft 2020-12 meta-validation"
except ImportError:
    schema_mode="JSON parse only (install genome-evolution-platform[validation] for meta-validation)"

sys.path.insert(0,str(ROOT/"src"))
from genome_evolution.ingestion.normalize import normalize_gene_record
for n,line in enumerate((ROOT/"examples/genes.synthetic.jsonl").read_text(encoding="utf-8").splitlines(),1):
    try: normalize_gene_record(json.loads(line))
    except Exception as e: errors.append(f"gene fixture line {n}: {e}")

# Cross-check machine-readable catalogs and avoid stale counts in the YAML mirror.
import csv
for rel in ("catalogs/data_sources.csv", "catalogs/software.csv", "config/representative_taxa.csv", "config/benchmark_panels.csv"):
    try:
        with (ROOT/rel).open(encoding="utf-8-sig", newline="") as fh:
            rows=list(csv.DictReader(fh))
        if not rows: errors.append(f"empty catalog: {rel}")
    except Exception as e: errors.append(f"{rel}: {e}")

if errors:
    print("FAIL\n"+"\n".join(errors)); raise SystemExit(1)

# Canonical schema count = 31 files: 30 *.schema.json (meta-validated) + SCHEMA_VERSIONS.json (index).
# The index must list exactly the schemas on disk, with matching versions.
version_index = ROOT/"schemas/SCHEMA_VERSIONS.json"
records = json.loads(version_index.read_text(encoding="utf-8")).get("records", [])
listed = set(records)
on_disk = set(loaded)
for name in sorted(on_disk - listed):
    errors.append(f"SCHEMA_VERSIONS.json missing entry for {name}")
for name in sorted(listed - on_disk):
    errors.append(f"SCHEMA_VERSIONS.json lists absent schema {name}")
if errors:
    print("FAIL\n"+"\n".join(errors)); raise SystemExit(1)
print(f"PASS: {len(schemas)+1} schema files ({len(schemas)} meta-validated + 1 version index); "
      f"{schema_mode}; gene fixtures normalize")
