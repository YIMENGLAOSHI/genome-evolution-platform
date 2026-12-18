# 与 ctdna-modeling 的关系和迁移审计

对应 ctdna-modeling main commit: `3fb464f71202bac963b638d925f89b0c07ae0da4`

主仓库：<https://github.com/yimeng2026/ctdna-modeling>。

本轮为它建立的是跨物种身份与证据服务层的桥接，不尝试覆盖癌症主线。建议只向 ctDNA 变异记录补充 `taxon_id`、`assembly_accession`、`sequence_id`、`position_1based`、`reference_context`、`locus_context`、`schema_version` 和 `schema_fingerprint`。

## 需明确保留的边界

- 人类基因符号、RefSeq/Ensembl ID、NCBI GeneID、蛋白 ID 不是同一种身份。
- 同源关系必须来自带 release/method 的正交/同源工具，不能用 gene symbol 等同。
- COSMIC SBS96 仅作为突变上下文。它不提供测序平台的 per-locus 技术错误率。
- 技术错误模型必须使用 platform、library chemistry、UMI mode、read orientation、run/batch、阴性对照、分子计数与实测 LOD。
- CHIP、clonality、copy number、multiplicity、染色质状态属于样本/时间/细胞类型依赖数据，不作为永久 locus 标签。
- 跨物种功能保守性可以生成先验或注释，不构成患者级临床因果证据。

## 迁移方式

使用 `integration/ctdna_modeling/ctdna_bridge.py` 的 `add_locus_context()` 为已规范化 SNV 添加 v2 上下文。输入必须包含 genome_build、assembly_accession、chrom、pos、ref、alt；其余缺失值仍标 unknown/null。

## 仓库状态边界

当前容器没有外网 DNS，无法 `git clone` 或 push 到 GitHub。此前公开仓库审查记录可以帮助确定接口，但在本次工程交付中没有对远端 commit、CI 或 release 做任何改写。已准备本地可审查的集成代码；远端实施需要 GitHub 连接后创建 branch/PR，并在真实仓库结构上运行 CI。
