#!/usr/bin/env bash
# Metadata-only NCBI assembly harvest for a newline-delimited TaxID/name list.
set -euo pipefail
TAXA_FILE="${1:?Usage: fetch_ncbi_assemblies_batch.sh TAXA.txt [OUT_DIR]}"
OUT_DIR="${2:-data/raw/ncbi_assemblies}"
command -v datasets >/dev/null || { echo "Install NCBI Datasets CLI: https://www.ncbi.nlm.nih.gov/datasets/docs/v2/command-line-tools/download-and-install/" >&2; exit 2; }
mkdir -p "$OUT_DIR"
while IFS= read -r taxon || [[ -n "$taxon" ]]; do
  taxon="${taxon%%#*}"
  taxon="$(printf '%s' "$taxon" | xargs)"
  [[ -z "$taxon" ]] && continue
  slug="$(printf '%s' "$taxon" | tr -cs 'A-Za-z0-9._-' '_')"
  out="$OUT_DIR/${slug}.jsonl"
  [[ -e "$out" ]] && { echo "Refusing overwrite: $out" >&2; exit 3; }
  echo "Fetching metadata for taxon: $taxon" >&2
  datasets summary genome taxon "$taxon" --limit all --as-json-lines > "$out"
  if command -v sha256sum >/dev/null; then sha256sum "$out" > "$out.sha256"; else shasum -a 256 "$out" > "$out.sha256"; fi
done < "$TAXA_FILE"
echo "Metadata-only harvest finished. No FASTA, GFF, protein or raw-read files were downloaded. Review assembly quality and access terms before sequence retrieval."
