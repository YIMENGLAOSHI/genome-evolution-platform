#!/usr/bin/env bash
set -euo pipefail
DEST="${1:-external/upstream}"
mkdir -p "$DEST"
# Curated, explicit repository list. Review each upstream LICENSE before redistribution.
while IFS='|' read -r name url; do
  [[ -z "$name" ]] && continue
  echo "==> $name"
  if [[ -d "$DEST/$name/.git" ]]; then echo "already cloned"; continue; fi
  git clone --filter=blob:none --depth 1 "$url" "$DEST/$name"
  git -C "$DEST/$name" rev-parse HEAD > "$DEST/$name.COMMIT"
  if [[ ! -f "$DEST/$name/LICENSE" && ! -f "$DEST/$name/LICENSE.md" ]]; then
    echo "LICENSE_NOT_FOUND: $name; redistribution blocked pending review" >> "$DEST/LICENSE_AUDIT.txt"
  fi
done <<'REPOS'
OrthoFinder|https://github.com/OrthoFinder/OrthoFinder
IQ-TREE-3|https://github.com/iqtree/iqtree3
HGTector|https://github.com/qiyunlab/HGTector
SNaQ-jl|https://github.com/juliaphylo/SNaQ.jl
HyDe|https://github.com/FePhyFoFum/HyDe
PGGB|https://github.com/pangenome/pggb
FastOMA|https://github.com/DessimozLab/FastOMA
eggNOG-mapper|https://github.com/eggnogdb/eggnog-mapper
SynBioHub|https://github.com/SynBioHub/synbiohub
REPOS
echo "Cloning does not imply permission to redistribute source code. Review LICENSE and pin releases."
