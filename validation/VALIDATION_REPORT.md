# Validation Report — 2026-12-17

| Check | Result | Notes |
|---|---:|---|
| Python unit/integration tests | **85 passed, 0 skipped** | Local Python 3.13；确定性 fixture；收集数下限见 `tests/BASELINE_COUNT` |
| JSON Schema validation | **31/31 passed** | 31 个 `*.schema.json` 通过 Draft 2020-12 meta-validation + `SCHEMA_VERSIONS.json` 索引一致性（C1–C9，`scripts/schema_gate.py --strict`） |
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
pip install -r requirements.lock
make check          # = validate：G1 契约 + 文档单源 + ruff + pytest + 清单 + release 复算
PYTHONPATH=src python scripts/build_synthetic_registry.py
```

CI（`.github/workflows/ci.yml`）在 Python 3.10 / 3.13 上执行同一组检查；计数不写死在文档里：
schema 以 `SCHEMA_VERSIONS.records` ↔ 目录的双向比对为准，测试数下限见 `tests/BASELINE_COUNT`。

## Important interpretation

All test records are synthetic or structural validation fixtures. Passing tests validate software contracts only; they do not establish evolutionary events, gene-function causality, clinical validity, or completeness of any species catalog.
