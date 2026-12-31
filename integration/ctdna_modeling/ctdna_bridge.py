"""Small, conservative adapter for ctDNA variant records."""

from genome_evolution.context import emit_locus_context
from genome_evolution.symbolizer import LocusInput, symbolize_locus


def add_locus_context(variant: dict, *, taxon_id: str = "9606") -> dict:
    """Return a copy. Never invent missing context; use explicit unknown categories."""
    x = LocusInput(
        genome_build=variant["genome_build"],
        assembly_accession=variant["assembly_accession"],
        taxon_id=taxon_id,
        sequence_id=variant["chrom"],
        position_1based=int(variant["pos"]),
        ref=variant["ref"],
        alt=variant["alt"],
        trinucleotide_context=variant.get("trinucleotide_context"),
        gc_fraction=variant.get("gc_fraction"),
        repeat_status=variant.get("repeat_status", "unknown"),
        mappability_score=variant.get("mappability_score"),
        platform=variant.get("platform"),
        library_chemistry=variant.get("library_chemistry"),
        umi_mode=variant.get("umi_mode", "unknown"),
        read_orientation=variant.get("read_orientation", "unknown"),
    )
    sym = symbolize_locus(x)
    out = dict(variant)
    out["locus_context"] = sym.__dict__
    # G2：同一数据的契约信封（可校验）；locus_context 保留为兼容平铺视图。
    out["locus_context_contract"] = emit_locus_context(sym)
    return out
