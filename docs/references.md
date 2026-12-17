# 参考来源和官方入口

- NCBI Datasets: https://www.ncbi.nlm.nih.gov/datasets/
- NCBI Taxonomy / E-utilities: https://www.ncbi.nlm.nih.gov/taxonomy ; https://www.ncbi.nlm.nih.gov/books/NBK25501/
- GTDB: https://gtdb.ecogenomic.org/
- OMA 2027 article (published 2026-11-24): https://doi.org/10.1093/nar/gkag1229 ; current downloads: https://omabrowser.org/oma/current/
- eggNOG: https://eggnog.embl.de/ ; https://github.com/eggnogdb/eggnog-mapper
- OrthoFinder: https://github.com/OrthoFinder/OrthoFinder
- FastOMA: https://github.com/DessimozLab/FastOMA
- IQ-TREE 3: https://github.com/iqtree/iqtree3
- HGTector: https://github.com/qiyunlab/HGTector
- HGT inference methods comparison: https://pmc.ncbi.nlm.nih.gov/articles/PMC12301182/
- HGT ecology review, Trends in Genetics 2026: https://doi.org/10.1016/j.tig.2026.02.002
- Ten rules for identifying HGT in deep plant phylogenies: https://doi.org/10.1111/nph.71680
- SNaQ.jl: https://github.com/juliaphylo/SNaQ.jl
- HyDe: https://github.com/FePhyFoFum/HyDe
- PGGB: https://github.com/pangenome/pggb
- COSMIC SBS96 v3.6, May 2026: https://cancer.sanger.ac.uk/signatures/sbs/sbs96/
- Gene Ontology API: https://www.geneontology.org/docs/tools-guide/
- Bgee processed expression values: https://www.bgee.org/download/processed-expression-values
- BioGRID: https://thebiogrid.org/
- GWAS Catalog API v2: https://www.ebi.ac.uk/gwas/docs/programmatic-access/rest-api/
- Open Targets GraphQL: https://platform-docs.opentargets.org/data-access/graphql-api
- Open Targets 26.12 API announcement, 2026-12-03: https://community.opentargets.org/t/platform-graphql-api-changes/2143
- SynBioHub: https://synbiohub.org/ ; https://github.com/SynBioHub/synbiohub
- ctdna-modeling: https://github.com/yimeng2026/ctdna-modeling

Access and redistribution rights are source-specific. URLs do not imply bulk-download authorization or permission to redistribute.

- Pangenome grammar / reproducibility framework, 2026-10-05: https://doi.org/10.1128/mmbr.00403-25
- Pangenome as statistical model, 2026-04-01: https://doi.org/10.1093/bioadv/vbag069
- Pangenome graphs and biodiversity genomics, Nature Genetics 2025: https://www.nature.com/articles/s41588-024-02029-6
- Macroevolution in pangenome era, 2026-08-16: https://doi.org/10.1111/jse.70102
- Dynamics of genome evolution in pangenome era, 2026-01-14: https://doi.org/10.1016/j.xgen.2025.101067
- Kente graph-based HGT detection, 2026-06-26: https://pmc.ncbi.nlm.nih.gov/articles/PMC13321334/
- Evolving View on Phylogenetic Networks, Systematic Biology 2026: https://academic.oup.com/sysbio/article/75/6/1033/8729353
- NCBI Datasets genome metadata how-to (generated 2026-07-30): https://www.ncbi.nlm.nih.gov/datasets/docs/v2/how-tos/genomes/get-genome-metadata/
- NCBI Datasets REST API documentation: https://www.ncbi.nlm.nih.gov/datasets/docs/v2/api/
- UniProt REST API documentation: https://www.uniprot.org/help/api
- UniProt license and attribution: https://www.uniprot.org/help/license
- Haloferax volcanii Taxonomy ID 2246: https://www.ncbi.nlm.nih.gov/datasets/taxonomy/2246/
- Methanocaldococcus jannaschii DSM 2661 TaxID 243232: https://www.ncbi.nlm.nih.gov/Taxonomy/Browser/wwwtax.cgi?id=243232
- Saccharomyces pastorianus legacy TaxID merge to 27292: https://www.uniprot.org/taxonomy/571644


## NCBI Gene live metadata capture (2026-12-17)

- NCBI E-utilities ESummary endpoint: https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=gene
- NCBI E-utilities documentation: https://www.ncbi.nlm.nih.gov/books/NBK25501/
- Live seed file: `data/live_harvest_2026-12-17/ncbi_gene/gene_metadata_seed.jsonl` (5 records: *lacZ*, *TP53*, *Trp53*, *CDC28*, *FLC*).
- All `chrstart`/`chrstop` values are kept as raw NCBI ESummary values. They are not normalized to BED, GFF3 or 1-based-closed coordinates in this release.
