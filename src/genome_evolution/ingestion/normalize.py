"""Normalize source-exported gene records into assembly-scoped gene instances."""

from __future__ import annotations

from ..ids import gene_instance_id


def normalize_gene_record(row: dict) -> dict:
    required = (
        "taxon_id",
        "assembly_accession",
        "source_namespace",
        "source_gene_id",
        "seqid",
        "start",
        "end",
        "strand",
    )
    missing = [k for k in required if row.get(k) in (None, "")]
    if missing:
        raise ValueError(f"missing gene fields: {missing}")
    start, end = int(row["start"]), int(row["end"])
    if start < 1 or end < start:
        raise ValueError("coordinates must be 1-based closed with start<=end")
    if row["strand"] not in {"+", "-", "."}:
        raise ValueError("strand must be +, -, or .")
    gid = gene_instance_id(
        str(row["taxon_id"]),
        row["assembly_accession"],
        row["source_namespace"],
        row["source_gene_id"],
    )
    return {
        "record_type": "gene_instance",
        "record_id": gid,
        "taxon_id": str(row["taxon_id"]),
        "assembly_accession": row["assembly_accession"],
        "source_namespace": row["source_namespace"],
        "source_gene_id": row["source_gene_id"],
        "seqid": row["seqid"],
        "start_1based": start,
        "end_1based": end,
        "strand": row["strand"],
        "gene_symbol": row.get("gene_symbol") or None,
        "biotype": row.get("biotype") or "unknown",
        "annotation_release": row.get("annotation_release") or "unknown",
        "source_uri": row.get("source_uri") or "unknown",
        "coordinates": "1-based-closed",
    }
