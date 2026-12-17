# Live metadata harvest and first data integration — 2026-12-17

## Outcome

A first live public metadata capture was added to the project and imported into the SQLite registry:

| Record family | Count | Source |
|---|---:|---|
| Taxon concepts / strain / isolate / merged IDs | 24 | NCBI Taxonomy ESummary |
| Genome assembly metadata | 10 | NCBI Datasets v2 `dataset_report` |
| Protein metadata observations | 20 | UniProtKB REST API (reviewed *E. coli*) |
| NCBI Gene metadata observations | 5 | NCBI Gene ESummary (*lacZ*, *TP53*, *Trp53*, *CDC28*, *FLC*) |
| **Total imported records** | **59** | |

SQLite output: `data/registry_seed/live_harvest.sqlite`.
Normalized JSONL: `data/normalized_live_harvest_2026-12-17/`.
Selected-field capture snapshots: `data/live_harvest_2026-12-17/`.

## Taxonomic and assembly corrections surfaced by live lookup

1. The draft panel previously linked *Haloferax volcanii* to TaxID `407022`. The live NCBI Taxonomy response for `407022` returned *Olivibacter domesticus*. The correct species TaxID for *Haloferax volcanii* is `2246`; the DS2 strain returned by NCBI Datasets is TaxID `309800`. The panel now uses `NCBI:2246`, and the assembly preserves the strain-level `309800`.
2. The species-level query for *Methanocaldococcus jannaschii* uses TaxID `2190`; the returned DSM 2661 assembly organism has strain TaxID `243232`. Both concepts are retained.
3. The species-level *Plasmodium falciparum* query is TaxID `5833`; assembly `GCF_000002765.6` is the 3D7 isolate TaxID `36329`.
4. The *E. coli* species query is TaxID `562`; reference assembly `GCA_000005845.2`/`GCF_000005845.2` refers to strain TaxID `511145` (K-12 MG1655).
5. NCBI reports old TaxID `571644` as merged into `27292`; the legacy merged identity is retained as a historical taxon record, not treated as a separate current species.

These examples demonstrate why a project cannot map one species query directly to a single universal gene identity. Taxon, strain/isolate, assembly and annotation provider must remain separate dimensions.

## Assembly sample observations

The 10 captured assembly entries span human, mouse, bacteria, fungi, plants, archaea, protists and viruses. Representative examples:

- Human: GRCh38.p14, GenBank `GCA_000001405.29`, paired RefSeq `GCF_000001405.40`, chromosome-level; API count 2,610.
- Mouse: GRCm39, GenBank `GCA_000001635.9`, paired RefSeq `GCF_000001635.27`; API count 78.
- *E. coli* K-12 MG1655: complete genome, 4,641,652 bp, 4,290 protein-coding genes, CheckM completeness 99.48%, contamination 0.15%; API count 511,791.
- *S. cerevisiae* S288C: R64, complete genome, 6,002 protein-coding genes; annotation release SGD R64-5-1 in July 2026; API count 1,786.
- *A. thaliana*: TAIR10.1, chromosome-level, 27,549 protein-coding genes; API count 430.
- *M. jannaschii* DSM 2661: complete genome, 1,770 protein-coding genes, CheckM completeness 98.02%, contamination 0.28%; API count 3.
- *P. falciparum* 3D7: RefSeq `GCF_000002765.6`, 5,285 protein-coding genes; BUSCO complete 98.63%; API count 132.
- SARS-CoV-2 Wuhan-Hu-1: 29,903 bp, 10 protein-coding genes; API count 12,413.
- *H. volcanii* DS2: complete genome, 3,927 protein-coding genes, CheckM completeness 99.12%, contamination 1.11%; API count 47.
- Influenza A/Puerto Rico/8/1934(H1N1): eight genome segments, 13,588 total bases; API count 156,800.

`api_total_count` is stored exactly as returned by the API and may include paired GenBank/RefSeq assembly records; it is **not** a deduplicated count of biological genomes. The sample only captures one entry/page per taxon query.

## Protein metadata pilot

Twenty reviewed UniProtKB records for *E. coli* TaxID 562 were captured as metadata only (accession, entry name, protein name, gene symbol and sequence length). The sample includes transfer/conjugation proteins, transposases, restriction enzymes, adhesins and beta-lactamases. This is an example of functional/biological diversity in one taxon; it is not a comprehensive species proteome and no amino-acid FASTA sequences were fetched.

## Data quality and reproducibility

- `harvest_manifest.json` records query URLs and counts.
- `file_manifest.json` records file sizes and SHA-256 hashes.
- `scripts/validate_live_harvest.py` checks record counts, identity corrections and hashes.
- `scripts/import_live_harvest.py` normalizes Taxon, Assembly, protein and gene metadata observations and loads an append-only SQLite registry.
- `scripts/audit_live_harvest.py` creates a CSV and JSON pilot audit summary.

The captured objects are selected-field snapshots derived from live API responses, not byte-for-byte HTTP response archives. No genome FASTA, GFF, SRA reads, controlled patient data or clinical records were downloaded. The five gene observations retain raw NCBI `chrstart`/`chrstop` values and are not promoted to canonical Gene Instances until coordinate conversion and transcript mapping are separately checked. The NCBI Datasets CLI harvest script defaults to a bounded limit and refuses to overwrite existing output. Exhaustive downloads require explicit opt-in and local capacity/license review.

## Gene-level metadata pilot

Five NCBI Gene records were captured across bacteria, mammals, yeast and plants: *E. coli lacZ* (GeneID 945006), human *TP53* (7157), mouse *Trp53* (22059), yeast *CDC28* (852457) and *Arabidopsis FLC* (830878). Each record keeps source GeneID, TaxID, RefSeq sequence accession, assembly accession where available, raw `chrstart`/`chrstop`, aliases and a selected functional summary. The coordinate values are explicitly marked as raw E-utilities fields, not converted to 0-based BED or 1-based closed GFF coordinates. These are metadata observations, not full gene sequences, transcripts or validated canonical gene models.

## Reproduction

```bash
python scripts/validate_live_harvest.py
python scripts/import_live_harvest.py
python scripts/audit_live_harvest.py
pytest -q
```

## Official sources

- NCBI Datasets genome metadata: https://www.ncbi.nlm.nih.gov/datasets/docs/v2/how-tos/genomes/get-genome-metadata/
- NCBI Datasets API: https://www.ncbi.nlm.nih.gov/datasets/docs/v2/api/
- NCBI Taxonomy E-utilities: https://www.ncbi.nlm.nih.gov/books/NBK25501/
- UniProt REST API: https://www.uniprot.org/help/api
- UniProt terms: https://www.uniprot.org/help/license
