# 前沿研究重点与当前文献提示（2026-12-17）

1. OMA 2027 论文（2026-11-24 online）报告 2,983 个现存基因组、1,226 个祖先基因组重建，并将结构感知特征纳入 HOG；FastOMA 面向大规模自定义数据集。
2. GTDB 适合细菌和古菌的基因组尺度分类，但 GTDB 与 NCBI Taxonomy 是不同分类体系，映射必须显式保留。
3. 2026 年 HGT 方法比较发现，基因家族 presence/absence 的隐式方法在所研究场景中可能优于仅依赖 gene-tree/species-tree reconciliation 的显式方法；需要多路线集成，不把单一方法当金标准。
4. 2026 年 HGT 植物综述强调，高支持率基因树冲突、足够供体/受体取样、排除基因复制与丢失、ILS、长枝吸引、污染是必要检查。
5. COSMIC SBS96 是 6 种 pyrimidine-centred substitution × 5'/3' context；它是突变过程的表征，不是技术测序错误率。
6. GWAS Catalog v1 已于 2026-08 退役，新开发使用 REST API v2。
7. Open Targets 26.12 在 2026-12 改动 GraphQL API，旧 26.09 计划于 2027-02-01 停止；适配器必须固定 release 并监控 breaking changes。
8. Bgee 16.0 官方下载页提供表达值、实验元数据与多物种文件；批量接入时需锁定 release 和 ontology 版本。

文献与官方文档见 `references.md`。这些信息用于工程设计；任何数量、版本及API在真实下载时均需再次核对。
