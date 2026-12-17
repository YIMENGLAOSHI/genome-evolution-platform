# 研发路线图

## Sprint 0：Schema 与 registry
交付 taxon/assembly/gene/family/orthology/provenance/event/phenotype schemas；确定ID规则和证据账本。验收：fixtures通过、ID稳定、追加式账本幂等。

## Sprint 1：NCBI + GTDB 元数据
导入 3 个生命域的代表基因组 metadata；不得立即拉取所有 reads。验收：组装版本、TaxID、许可和SHA256完整。

## Sprint 2：基因家族/同源
接入 OMA May 2026 与 eggNOG v7 等固定版本；用 OrthoFinder 在一个受控子集独立复算。验收：provider disagreement report、precision/recall against curated benchmark。

## Sprint 3：系统发育事件
Gene tree / species tree / presence-absence 结合。HGT 与 gene duplication/loss 分开推断。验收：独立 HGT/duplication benchmark、污染与缺失敏感性。

## Sprint 4：融合/杂交/渐渗
建立独立事件分类器与已知阳性/阴性案例集。验收：断点/基因树/群体遗传证据组合，报告替代解释。

## Sprint 5：功能和表型
接入 GO、Bgee、Monarch、BioGRID、GWAS Catalog v2、Open Targets 当前版本。验收：上下文完备率、证据依赖去重、因果标签精度。

## Sprint 6：人工构建来源
接入 SBOL/SynBioHub、GenBank/ENA 构建记录和构建论文。验收：人工来源状态只有存在可追溯直接证据才确认。

## Sprint 7：ctDNA 回接
把 assembly-scoped gene identities、orthology assertions 和 sample-time-specific biology context 作为 ctDNA 附加注释；不把跨物种证据混成临床结论。
