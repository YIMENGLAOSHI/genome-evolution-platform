# Validation Report — 2026-12-17

| Check | Result | Notes |
|---|---:|---|
| Python unit/integration tests | **56 passed** | Local Python 3.13 runtime; deterministic fixtures |
| JSON Schema Draft 2020-12 meta-validation | **30/30 passed** | Checked with jsonschema 4.26.0 |
| Normalized gene fixtures | 2 records | Validate against assembly-scoped Gene Instance schema |
| SBS96 | 96 unique classes | Pyrimidine-folded 6 × 16 trinucleotide contexts |
| Registry backends | JSONL + SQLite WAL | Idempotence, collision checks and SQLite graph querying tested |
| Gene identity registry | assembly/provider/release scoped | Different assembly/release generates different IDs |
| Evolutionary Event Ledger | event-specific evidence gates | HGT candidate remains candidate without contamination, phylogenetic/profile and sampling evidence; supported/validated requires independent evidence groups |
| Phenotype/interaction ledger | passed | Causal assertions require intervention/segregation evidence; physical and genetic interactions require appropriate assay evidence |
| NCBI Taxonomy client | input guards tested | Live ESummary capture includes 24 Taxon/strain/isolate/merged records |
| UniProtKB / ENA adapters | TSV parsers tested | UniProtKB live metadata sample captured; ENA live endpoint not included in the current seed |
| External tool provenance runner | argv-only, no shell; input hashes and logs tested | Uses locally installed upstream tools only |
| Synthetic registry demo | completed | 2 synthetic gene instances + 1 candidate HGT event; no biological claim |
| NCBI online fetch | PARTIAL LIVE CAPTURE | 24 taxonomy concepts, 10 assembly metadata records, 5 Gene metadata observations; bounded sample only |
| Full data downloads | NOT RUN | Bounded metadata pilot only; no full public or controlled database mirrored |
| OrthoFinder/IQ-TREE/HGTector/SNaQ/PGGB runs | NOT RUN | Upstream repositories/tools not cloned or installed in this local build |
| Cross-species event discovery | NOT RUN | Requires real datasets, curated truth sets and compute |
| Remote GitHub commit/PR | NOT RUN | GitHub connection not confirmed; no remote changes made |

| Live metadata registry import | **59 records** | 24 taxa + 10 assemblies + 20 UniProt protein metadata + 5 NCBI Gene metadata observations imported into SQLite |

## Reproduce

```bash
cd genome-evolution-platform
python -m venv .venv
. .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e ".[test,validation]"
PYTHONPATH=src python -m pytest -q
python scripts/validate_release.py
PYTHONPATH=src python scripts/build_synthetic_registry.py
```

## Important interpretation

All test records are synthetic or structural validation fixtures. Passing tests validate software contracts only; they do not establish evolutionary events, gene-function causality, clinical validity, or completeness of any species catalog.
