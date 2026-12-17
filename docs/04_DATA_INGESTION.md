# 大规模数据接入与持续扩充

## 接入顺序

P0：NCBI Taxonomy + Datasets assembly metadata；先用 `config/representative_taxa.csv` 的跨生命域启动面板验证流程；选定代表性高质量基因组；OMA/eggNOG/OrthoFinder 建基因家族和同源基线；UniProt + GO 加功能注释。

P1：GTDB（细菌/古菌）、ICTV/病毒数据、Ensembl Compara、Bgee 表达、Monarch 表型、BioGRID 互作、GWAS Catalog v2、Open Targets current release。

P2：HGT/杂交/渐渗案例集、融合基因/结构变异数据、SynBioHub/SBOL 构建物来源记录、单细胞和空间组学。

## 数据管道

`source registry → fetch metadata → validate license/access → raw immutable snapshot → checksum → normalize → provenance record → entity registry → evidence graph → QA → release`。

每个来源使用独立 adapter 和 schema version。原始数据不在覆盖式清洗中修改。每次 release 输出 manifest、SHA-256、来源 release、数据条数、缺失率、冲突数和已知限制。

## 规模策略

不要一次性全量下载所有 FASTA 和 raw reads。先获取 taxonomy / assembly / annotation metadata 与蛋白组摘要；按研究问题选择代表物种和基因组质量；需要基因树时才下载蛋白序列；需要重测序证据时再申请/下载 SRA/ENA reads。对大规模全对全比较采用分层采样、蛋白家族预筛和 FastOMA/OrthoFinder 等专用工具。

## 许可

公开网页可见不等于允许商业再分发。每个数据集需保存 license、terms URL、access class、DUO/DUA/consent（若适用）和 redistribution_allowed。license 未知时默认不再分发。
