# Metadata adapters and external-tool provenance

## Available metadata-only connectors

- NCBI Taxonomy E-utilities: paged TaxID summary retrieval, explicit result cap, NCBI API key from environment, request pacing.
- NCBI Datasets CLI: `datasets summary genome taxon ... --as-json-lines`, metadata only.
- UniProtKB REST: paged TSV metadata search; sequence download is not implicit.
- ENA Portal API: paged read-run/sample metadata; FASTQ/FASTA are not downloaded by the metadata adapter.
- OrthoFinder: import `Orthogroups.tsv` with explicit provider-ID to assembly-scoped local-ID map.

Each fetch creates an immutable output file and a sidecar manifest with query, retrieval time, output count, source, access note and SHA-256. Query expression, API release and software version should be retained for repeatability.

## Tool runner

`scripts/run_tool.py` calls a supplied argument vector without `shell=True`, hashes input files, captures stdout/stderr, exit status, software ID/version, platform and duration, and writes `run_manifest.json`. It does not install or download software. Verify CLI syntax against the pinned version before use.

## Public metadata versus data access

An API endpoint being reachable does not imply all records are open, redistributable or suitable for model training. Check record-level access classes, dataset terms, license compatibility, consent/DUO/DUA and attribution. The default for unknown or controlled rights is no redistribution.
