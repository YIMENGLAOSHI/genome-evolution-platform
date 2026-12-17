#!/usr/bin/env bash
# Metadata-only default. Does not download genome FASTA or raw reads.
set -euo pipefail
TAXON="${1:?Usage: fetch_ncbi_assemblies.sh TAXON [OUT]}"
OUT="${2:-data/raw/ncbi_assemblies_${TAXON}.jsonl}"
command -v datasets >/dev/null || { echo "Install NCBI Datasets CLI first: https://www.ncbi.nlm.nih.gov/datasets/docs/v2/download-and-install/" >&2; exit 2; }
mkdir -p "$(dirname "$OUT")"
args=(summary genome taxon "$TAXON" --limit all --as-json-lines)
if [[ -n "${NCBI_API_KEY:-}" ]]; then args+=(--api-key "$NCBI_API_KEY"); fi
datasets "${args[@]}" > "$OUT"
echo "Metadata saved to $OUT. Review assembly versions, quality and license before downloading sequence files."
