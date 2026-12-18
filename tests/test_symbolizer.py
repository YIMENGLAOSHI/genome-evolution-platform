import pytest

from genome_evolution.symbolizer import (
    LocusInput,
    classify_mutation,
    classify_sbs96,
    dynamic_biology_context,
    schema_fingerprint,
    symbolize_locus,
)


def test_sbs96_canonical():
    assert classify_sbs96("C", "T", "ACG") == "A[C>T]G"


def test_purine_folded_to_pyrimidine():
    assert classify_sbs96("G", "A", "CGA") == "T[C>T]G"


def test_unknown_context_not_fabricated():
    mut, sbs, cpg = classify_mutation("C", "T", None)
    assert mut == "SBS_UNKNOWN_CONTEXT" and sbs is None


def test_context_centre_checked():
    with pytest.raises(ValueError):
        classify_sbs96("C", "T", "AAA")


def test_unknown_repeat_not_false():
    x = symbolize_locus(
        LocusInput("GRCh38", "GCF_000001405.40", "9606", "chr1", 10, "C", "T", "ACG")
    )
    assert x.repeat_status == "unknown" and x.mappability_score is None


def test_all_96_sbs_contexts_are_distinct():
    contexts = [a + b + c for a in "ACGT" for b in "CT" for c in "ACGT"]
    subs = [("C", a) for a in "AGT"] + [("T", a) for a in "ACG"]
    labels = {
        classify_sbs96(r, a, ctx)
        for r, a in subs
        for ctx in [ctx for ctx in contexts if ctx[1] == r]
    }
    assert len(labels) == 96


def test_schema_fingerprint_stable():
    assert schema_fingerprint() == schema_fingerprint()


def test_dynamic_context_requires_subject_sample_time():
    with pytest.raises(ValueError):
        dynamic_biology_context(
            taxon_id="9606",
            subject_id="",
            sample_id="s",
            timepoint="t",
            cell_type="x",
            assay_id="a",
        )


def test_locus_identity_requires_assembly_accession():
    x = LocusInput("GRCh38", "", "9606", "chr1", 10, "C", "T", "ACG")
    with pytest.raises(ValueError, match="assembly_accession"):
        symbolize_locus(x)


def test_same_ref_alt_is_rejected():
    x = LocusInput("GRCh38", "GCF_000001405.40", "9606", "chr1", 10, "C", "C", "ACG")
    with pytest.raises(ValueError, match="different"):
        symbolize_locus(x)
