<!-- VERSION:auto -->
# Genome Evolution Schema v1.0.1

本平台的跨物种数据契约采用 JSON Schema Draft 2020-12。Schema 版本独立于 Python 工程版本：当前平台 0.2.1，Genome Evolution Schema 1.0.1，Locus Symbolizer 2.0.0。
<!-- /VERSION:auto -->

## 实体类型

Taxon、Assembly、Sequence、Organism Sample、Gene Instance、Transcript、Protein、Gene Family、Orthology Assertion、Taxonomy Mapping Assertion、Phylogeny Artifact、Ancestral Gene State、Evolutionary Event、Reticulation Edge、Expression Observation、Copy Number Observation、Phenotype Association、Interaction Assertion、Synthetic Construct Provenance、Evidence Item、Data Provenance。

## 身份与坐标

Gene instance ID 由 taxon ID、assembly accession、source namespace 和 source gene ID 确定性生成；它不是跨组装通用 ID。Gene、transcript、protein 分开登记。内部区间为 1-based closed，原始格式转换必须留下来源和转换规则。

## 版本政策

不兼容的字段语义或身份规则改变升主版本；向后兼容的可选字段增加升次版本；描述/校验 bug 修复升 patch。每一批数据同时记录 JSON Schema 文件名、版本、来源 release 和输入 SHA-256。
