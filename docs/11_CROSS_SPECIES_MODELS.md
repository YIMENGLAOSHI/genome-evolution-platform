# Cross-species evolutionary models and evidence discipline

## Distinct questions need distinct models

| Question | Main model family | What must not be conflated |
|---|---|---|
| Orthology/paralogy | Gene-tree/species-tree reconciliation, synteny, HOGs | Similar names are not orthology |
| Gene gain/loss/duplication | Birth-death/reconciliation models | Annotation absence is not biological loss |
| HGT | Gene tree, presence/absence, composition, mobile elements, long-range context | Tree conflict alone is not proof |
| Hybridization/introgression | Population genomic tests, local ancestry, network models | Hybridization is not bacterial conjugation |
| Polyploidization | Karyotype, synteny, Ks/age distributions, subgenome evidence | Gene duplication is not by itself whole-genome duplication |
| Gene/transcript fusion | Genomic breakpoints, junction reads, transcript evidence, orthogonal assays | Cancer transcript fusion is not always an evolutionary gene fusion |
| Viral recombination/reassortment | Segment-specific phylogenies and sample linkage | Reassortment requires segmented genome context |
| Artificial constructs/edits | Construct record, sequence hash, vector/host provenance, edit documentation | Sequence similarity alone cannot establish artificial origin |
| Genotype–phenotype | Association, perturbation, segregation, rescue, environment/context | Correlation is not causation |

## HGT evidence profile

For HGT candidate generation, record sequence homology, gene-tree/profile evidence, presence–absence pattern, taxonomy sampling, mobile element/contig context, contamination assessment, assembly quality and source sample. For a `supported` or `validated` assertion require at least two independent evidence groups and independent review of alternatives. Candidate status remains available when evidence is incomplete.

## Pangenome graphs

Graph paths and shared sequence provide a representation of sequence diversity. They do not independently determine common ancestry, incomplete lineage sorting, introgression, HGT or artifact. The platform therefore separates pangenome membership/path records from evolutionary-event assertions.

## Phylogenetic trees and networks

Store tree artifacts and reticulation/network edges as distinct records. Model assumptions (e.g. level-1 network restrictions), taxon sampling, gene-tree uncertainty and identifiability diagnostics are part of the result, not optional prose.

## Cross-species functional interpretation

Expression, phenotype and interaction assertions are context-specific. Store taxon, strain/population, sample, tissue, cell type, developmental stage, environment, assay, release and independent evidence group. A conserved sequence does not prove conserved function; a functional annotation transfer remains a computational assertion until independently supported.

## Reference data and method limitations

OMA/eggNOG/OrthoDB supply valuable provider-defined family/orthology assertions; retain their release and method. OrthoFinder creates an independent computational comparison, not absolute truth. Curated, experimentally grounded benchmark sets are required to calibrate precision/recall.
