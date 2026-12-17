# Locus Symbolizer v2 — scientific decisions

## Why the supplied v1 prototype is not accepted unchanged

1. The original `normalize_mut_class` does not implement COSMIC SBS96; it groups substitutions into six pyrimidine classes and optionally labels CpG C>T. SBS96 requires six pyrimidine-centred substitution classes multiplied by the 16 trinucleotide flanks.
2. COSMIC SBS96 is a mutation-process context, not a per-platform sequencing error model. It can be used as a sequence-context feature, but technical error priors must be estimated from platform/library/run-specific negative controls and calibrated reference materials.
3. `False` defaults for repeat/mappability encode missing annotation as a negative result. v2 uses `unknown` and nullable continuous mappability/GC values.
4. Clonality, CHIP, copy number, multiplicity and chromatin state may vary by sample, time, cell type, clone and assay. They are separate dynamic observations, not immutable locus attributes.
5. Stable locus identity is assembly-scoped and taxonomy-scoped; the assembly accession and sequence identifier are part of the canonical key. A string such as `hg38` alone is not enough.

## v2 contract

- `locus_id`: deterministic hash of genome build, assembly accession, taxon ID, sequence ID, 1-based position, REF and ALT.
- `sbs96`: optional 96-class pyrimidine-centred context. Unknown flanks do not get imputed.
- `technical_context_key`: groups platform, library chemistry, UMI mode, read orientation, mutation context and repeat status; it is a grouping key, not an error-rate estimate.
- `gc_fraction` and `mappability_score`: continuous and nullable.
- `dynamic_biology_context`: separately keyed by taxon, subject, sample, timepoint, cell type, assay and population/strain; copy number and multiplicity remain numeric.

## Statistical model guidance

Use hierarchical partial pooling for context effects rather than a large sparse cartesian symbol dictionary. For example:

`logit(error_i) = platform + run + context + beta_gc*GC_i + beta_rep*repeat_i + beta_map*mappability_i + locus_random_effect_i`.

Estimate error only from control observations with molecule counts and batch/platform metadata. Do not use COSMIC mutation signature exposures as technical error priors. Validate with held-out loci and held-out sequencing runs; perform simulation-based calibration and posterior predictive checks.
