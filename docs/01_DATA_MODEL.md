# 统一数据模型与身份规则

## 1. 身份分层

- Taxon：按提供方命名空间保留 TaxID；NCBI TaxID、GTDB taxonomy ID、ICTV ID 不做静默互换。
- Assembly：必须带 accession 和 version。染色体/contig 坐标绑定 assembly。
- Gene instance：由 taxon + assembly + source namespace + source gene ID 生成确定性 ID；同一 symbol 在不同物种、组装或来源下不是同一对象。
- Gene family：带 provider 和 release 的外部家族标识，不覆盖本地 gene instance。
- Orthology assertion：关系、方法、软件版本、数据库版本、置信度和来源必须保留。
- Protein/transcript：分别注册，不把 gene、transcript 和 protein 混成一个 ID。Sequence record 单独登记 chromosome、plasmid、mitochondrion、chloroplast、viral segment、scaffold/contig。

## 2. 坐标规范

内部基因区间采用 1-based closed；VCF/GFF/BED 等输入必须在 adapter 中明确转换并写入 audit。序列 accession、assembly accession、annotation release 必须同行保存。跨 assembly liftover 产生新断言，不能覆盖原始坐标。

## 3. 图谱边

所有边是有来源的 assertion，不是无来源事实。每条边最少含 subject、predicate、object、taxon、context、method、source/version、evidence level 和 independence group。

## 4. 表型上下文

物种、群体/品系、组织、细胞类型、发育阶段、环境、处理、实验平台和性别/年龄（适用时）作为上下文。不同上下文的关联不能直接合并成通用效应。
