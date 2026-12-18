"""Conservative helpers for provider-scoped orthology imports."""

from __future__ import annotations


def parse_orthogroups_tsv(path: str, gene_id_map: dict[str, str]) -> list[dict]:
    """Parse OrthoFinder Orthogroups.tsv. Provider tokens must map to assembly-scoped
    local gene IDs."""
    out = []
    with open(path, encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split("\t")
        if len(header) < 2 or header[0].lower() not in {"orthogroup", "orthogroups"}:
            raise ValueError("unexpected Orthogroups.tsv header")
        for line in f:
            cells = line.rstrip("\n").split("\t")
            if not cells or not cells[0]:
                continue
            members = []
            for cell in cells[1:]:
                for token in (x.strip() for x in cell.split(",")):
                    if token:
                        if token not in gene_id_map:
                            raise ValueError(f"unmapped gene identifier: {token}")
                        members.append(gene_id_map[token])
            out.append(
                {
                    "provider_family_id": cells[0],
                    "members": sorted(set(members)),
                    "method": "OrthoFinder orthogroup import",
                    "claim": "provider_asserted_orthogroup",
                }
            )
    return out


def orthology_relation_warning(relation: str) -> str:
    if relation not in {
        "one_to_one_ortholog",
        "one_to_many_ortholog",
        "many_to_many_ortholog",
        "paralog",
        "homoeolog",
        "homolog_unknown",
    }:
        raise ValueError("unsupported relation")
    return (
        "orthology/paralogy are evolutionary inferences; "
        "retain provider, release and method provenance"
    )
