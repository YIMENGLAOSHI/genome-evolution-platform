# Live public metadata harvest — 2026-12-17

This folder contains a **bounded metadata pilot**, not an exhaustive genome download.

## Captured from live public APIs

| Source | Artifact | Captured records | Scope |
|---|---|---:|---|
| NCBI Taxonomy ESummary | `ncbi_taxonomy/taxa_seed.jsonl` | 24 | 17 representative species plus strain/isolate records used to link assembly records |
| NCBI Datasets v2 genome `dataset_report` | `ncbi_datasets/assembly_seed.jsonl` | 10 | One first-page assembly record per query taxon across human, mouse, bacteria, fungi, plants, archaea, protists and viruses |
| UniProtKB REST | `uniprotkb/ecoli_reviewed_metadata_20.tsv` | 20 | Reviewed *E. coli* protein metadata records; no FASTA sequences |
| NCBI Gene ESummary | `ncbi_gene/gene_metadata_seed.jsonl` | 5 | *lacZ*, *TP53*, *Trp53*, *CDC28*, *FLC* metadata; raw interval values deliberately not coordinate-normalized |

Retrieval date: 2026-12-17. Exact request URLs, query TaxIDs, count values and file hashes are in `harvest_manifest.json` and `file_manifest.json`.

The captured records normalize to 59 append-only SQLite entries (24 taxa + 10 assemblies + 20 protein metadata + 5 gene metadata). Gene metadata observations are not canonical Gene Instances until interval conventions, assembly annotation and transcript mapping are separately validated.

## Important limitations

- The NCBI Datasets sample uses `page_size=1`, deliberately capturing a single public accession per query to check the ingest path. It is not an exhaustive collection.
- `total_count` is preserved exactly as returned by the API; it may represent assembly records rather than unique biological genomes and may include GenBank/RefSeq paired records. Do not treat it as a deduplicated genome count.
- A query at species level may return assemblies labelled at strain/isolate TaxIDs. Both `query_taxon_id` and `organism_taxon_id` are preserved.
- No genome FASTA, GFF, protein FASTA, SRA reads, controlled human data or clinical records are included in this harvest. The five NCBI Gene records retain raw `chrstart`/`chrstop` without conversion; do not use them as BED/GFF coordinates.
- The local container had no outbound DNS at execution time. Live data were retrieved through public web/API retrieval, and the resulting selected-field records were serialized locally. The files are selected-field snapshots, not byte-for-byte raw HTTP response bodies.

## Taxonomy panel correction

The previous draft panel incorrectly mapped `Haloferax volcanii` to TaxID `407022`. A live NCBI ESummary lookup returned `407022 = Olivibacter domesticus`. The panel is corrected to `NCBI:2246 = Haloferax volcanii`. This correction is recorded in `quality/taxon_panel_corrections.csv`.

The `Methanocaldococcus jannaschii` assembly query uses species TaxID `2190`, while the returned reference assembly belongs to strain TaxID `243232` (`DSM 2661`). Both records are retained, rather than coercing strain and species identities into one ID.

## Reproducibility

```bash
python scripts/validate_live_harvest.py
python scripts/audit_live_harvest.py
python scripts/import_live_harvest.py
```

For a larger local metadata harvest, install NCBI Datasets CLI and use `scripts/harvest_representative_metadata.py`. Its default per-taxon cap is bounded; exhaustive collection requires explicit `--all` and should be scheduled taxon-by-taxon with storage and rate limits reviewed.
