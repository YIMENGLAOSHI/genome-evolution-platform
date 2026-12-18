"""Locus Symbolizer v2: sequence motif, technical context and biological context stay orthogonal."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

SCHEMA_VERSION = "locus-symbol-schema-v2.0.0"
COMP = str.maketrans("ACGT", "TGCA")
SBS_BASES = ("C>A", "C>G", "C>T", "T>A", "T>C", "T>G")


@dataclass(frozen=True)
class LocusInput:
    genome_build: str
    assembly_accession: str
    taxon_id: str
    sequence_id: str
    position_1based: int
    ref: str
    alt: str
    trinucleotide_context: str | None = None  # reference 5'-left, centre, right-3'
    gc_fraction: float | None = None
    repeat_status: str = "unknown"  # repeat / non_repeat / unknown
    mappability_score: float | None = None  # continuous [0,1], assembly-specific
    platform: str | None = None
    library_chemistry: str | None = None
    umi_mode: str = "unknown"  # none / single_strand / duplex / unknown
    read_orientation: str = "unknown"  # F1R2 / F2R1 / forward / reverse / unknown


@dataclass(frozen=True)
class SymbolizedLocus:
    locus_id: str
    genome_build: str
    assembly_accession: str
    taxon_id: str
    mutation_class: str
    sbs96: str | None
    cpg_context: str
    gc_fraction: float | None
    repeat_status: str
    mappability_score: float | None
    platform: str
    library_chemistry: str
    umi_mode: str
    read_orientation: str
    schema_version: str
    schema_fingerprint: str


def _reverse_complement(s: str) -> str:
    return s.upper().translate(COMP)[::-1]


def classify_sbs96(ref: str, alt: str, trinucleotide_context: str | None) -> str | None:
    r, a = ref.upper(), alt.upper()
    if len(r) != 1 or len(a) != 1 or r not in "ACGT" or a not in "ACGT" or r == a:
        return None
    if not trinucleotide_context or len(trinucleotide_context) != 3:
        return None
    ctx = trinucleotide_context.upper()
    if any(x not in "ACGT" for x in ctx) or ctx[1] != r:
        raise ValueError("trinucleotide context must be A/C/G/T and centred on REF")
    if r in "AG":
        ctx = _reverse_complement(ctx)
        r, a = r.translate(COMP), a.translate(COMP)
    if r not in "CT":
        raise AssertionError("pyrimidine folding failed")
    return f"{ctx[0]}[{r}>{a}]{ctx[2]}"


def classify_mutation(ref: str, alt: str, context: str | None) -> tuple[str, str | None, str]:
    r, a = ref.upper(), alt.upper()
    if len(r) == len(a) == 1:
        sbs = classify_sbs96(r, a, context)
        if sbs is None:
            return "SBS_UNKNOWN_CONTEXT", None, "unknown"
        cpg = (
            "cpg"
            if (
                context
                and (
                    (r == "C" and a == "T" and context[2].upper() == "G")
                    or (r == "G" and a == "A" and context[0].upper() == "C")
                )
            )
            else "non_cpg_or_other"
        )
        return "SBS", sbs, cpg
    if len(r) != len(a):
        return "INDEL", None, "not_applicable"
    if len(r) > 1:
        return "MNV_OR_COMPLEX", None, "not_applicable"
    return "UNKNOWN", None, "unknown"


def schema_fingerprint() -> str:
    spec = {
        "version": SCHEMA_VERSION,
        "sbs96": "six pyrimidine-centred substitutions x 16 trinucleotide contexts",
        "technical_context": ["platform", "library_chemistry", "umi_mode", "read_orientation"],
        "missingness": "unknown is explicit; missing annotations are never converted to negative "
        "calls",
        "continuous": ["gc_fraction", "mappability_score"],
        "dynamic_context_excluded": [
            "clonality",
            "chip_status",
            "copy_number",
            "multiplicity",
            "chromatin_state",
        ],
    }
    return hashlib.sha256(
        json.dumps(spec, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()[:20]


def symbolize_locus(x: LocusInput) -> SymbolizedLocus:
    if not all((x.genome_build, x.assembly_accession, x.taxon_id, x.sequence_id)):
        raise ValueError("genome_build, assembly_accession, taxon_id and sequence_id are required")
    if x.position_1based < 1:
        raise ValueError("position_1based must be >= 1")
    if not x.ref or not x.alt or x.ref.upper() == x.alt.upper():
        raise ValueError("REF and ALT must be non-empty and different")
    if x.read_orientation not in {"F1R2", "F2R1", "forward", "reverse", "unknown"}:
        raise ValueError("unsupported read_orientation")
    if x.repeat_status not in {"repeat", "non_repeat", "unknown"}:
        raise ValueError("repeat_status must be repeat/non_repeat/unknown")
    if x.gc_fraction is not None and not 0 <= x.gc_fraction <= 1:
        raise ValueError("gc_fraction must be in [0,1]")
    if x.mappability_score is not None and not 0 <= x.mappability_score <= 1:
        raise ValueError("mappability_score must be in [0,1]")
    if x.umi_mode not in {"none", "single_strand", "duplex", "unknown"}:
        raise ValueError("unsupported umi_mode")
    canonical = {
        "build": x.genome_build,
        "assembly_accession": x.assembly_accession,
        "taxon": x.taxon_id,
        "sequence": x.sequence_id,
        "pos1": x.position_1based,
        "ref": x.ref.upper(),
        "alt": x.alt.upper(),
    }
    locus_id = (
        "locus:"
        + hashlib.sha256(
            json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()[:24]
    )
    mut, sbs96, cpg = classify_mutation(x.ref, x.alt, x.trinucleotide_context)
    return SymbolizedLocus(
        locus_id,
        x.genome_build,
        x.assembly_accession,
        x.taxon_id,
        mut,
        sbs96,
        cpg,
        x.gc_fraction,
        x.repeat_status,
        x.mappability_score,
        x.platform or "unknown",
        x.library_chemistry or "unknown",
        x.umi_mode,
        x.read_orientation or "unknown",
        SCHEMA_VERSION,
        schema_fingerprint(),
    )


def technical_context_key(symbol: SymbolizedLocus) -> tuple[str, ...]:
    """A grouping key, not an error-rate estimate; infer pooling only from control counts."""
    return (
        symbol.platform,
        symbol.library_chemistry,
        symbol.umi_mode,
        symbol.read_orientation,
        symbol.sbs96 or symbol.mutation_class,
        symbol.repeat_status,
    )


def dynamic_biology_context(
    *,
    taxon_id: str,
    subject_id: str,
    sample_id: str,
    timepoint: str,
    cell_type: str,
    assay_id: str,
    population_or_strain_id: str = "unknown",
    clone_state: str = "unknown",
    human_chip_evidence: str = "not_applicable",
    copy_number: float | None = None,
    multiplicity: float | None = None,
    chromatin_state: str = "unknown",
) -> dict:
    """Biological state is sample/time/assay-specific; it is not stored as an immutable
    locus symbol."""
    if not all((taxon_id, subject_id, sample_id, timepoint, cell_type, assay_id)):
        raise ValueError("subject/sample/timepoint/cell_type/assay identifiers are required")
    if copy_number is not None and copy_number < 0:
        raise ValueError("copy_number must be non-negative")
    if multiplicity is not None and multiplicity < 0:
        raise ValueError("multiplicity must be non-negative")
    return {
        "taxon_id": taxon_id,
        "subject_id": subject_id,
        "sample_id": sample_id,
        "timepoint": timepoint,
        "population_or_strain_id": population_or_strain_id,
        "cell_type": cell_type,
        "assay_id": assay_id,
        "clone_state": clone_state,
        "human_chip_evidence": human_chip_evidence,
        "copy_number": copy_number,
        "multiplicity": multiplicity,
        "chromatin_state": chromatin_state,
    }
