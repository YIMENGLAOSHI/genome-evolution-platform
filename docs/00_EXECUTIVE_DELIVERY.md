# 跨物种基因演化平台：本轮完整工程交付

**日期：2026-12-17；项目版本：0.2.1；状态：可测试研究原型。**

## 目标

在 `ctdna-modeling` 癌症研究分支之外建立一个跨物种遗传信息内核，涵盖物种/菌株/样本、组装、基因实例、转录本、蛋白质、基因家族、同源关系、演化事件、人工构建来源、功能互作和表型。所有结论均作为带来源/方法/版本/证据等级的断言管理。

## 本轮实际交付

1. 30 个机器可读 JSON Schema：Taxon、Assembly、Gene、Transcript、Protein、Gene Family、Orthology、Taxonomy Crosswalk、Organism Sample、Expression、Copy Number、Evolutionary Event、Provenance、Phenotype、Interaction、Construct、Locus Symbol v2。
2. 稳定且组装绑定的 Gene Instance ID；provider/release 绑定的 family ID。
3. JSONL append-only registry 和 SQLite WAL 后端；事件账本会阻止证据不足的 supported/validated 事件。
4. HGT、杂交、渐渗、复制/丢失、融合/分裂、内共生转移、病毒重组/重配、人工构建/基因编辑等独立事件类型。
5. 功能/表型关系区分相关、表达、调控、物理互作、遗传互作和因果效应；因果断言必须附实验或遗传证据。
6. Locus Symbolizer v2：完整 SBS96；assembly/taxon 绑定；未知注释不伪装成阴性；技术上下文与样本时变生物学属性拆分。
7. 数据资源目录 28 项、软件工程目录 16 项、跨细菌/古菌/病毒/真菌/原生生物/植物/动物的 17 个代表性 Taxon 启动面板、8 类基准问题。
8. 分页式 分页式 NCBI Taxonomy/UniProtKB/ENA metadata adapters、NCBI Datasets metadata-only 脚本、OrthoFinder Orthogroups.tsv 导入器、无 shell 的外部程序 provenance runner、ctDNA 桥接适配。
9. 证据审计、许可边界、运行手册、研究路线和对话范围记录。

## 测试

- Python pytest：56 项通过。
- JSON Schema：28 个文件全部通过 Draft 2020-12 meta-validation。
- 合成基因记录：2 条成功标准化。
- SBS96：96 类标签自动测试唯一。
- 合成事件账本：HGT 候选被正确保留为 candidate；supported/validated 需要至少两个独立证据组，因缺少污染筛查/物种取样/基因树或 profile 证据而不升级为确认事实。物理互作与遗传互作采用不同证据门槛。
- SQLite：追加幂等、ID 冲突检测通过；live public metadata 59 条（Taxon 24 + Assembly 10 + Protein metadata 20 + Gene metadata 5）。

## 未完成、不能夸大之处

本轮未从互联网批量下载 28 个来源的数据、未克隆/运行 16 个外部软件、未构建全球物种基因树/全局演化网络、未训练跨物种 phenotype 因果模型，也未远端修改 `ctdna-modeling`。容器网络无法直接访问 GitHub；GitHub 连接器已建议连接但尚未确认连接，因此本轮没有远端分支/PR。

## 下一阶段建议

先选 3 个细菌菌株、2 个古菌、2 个真菌/酵母、2 个植物（含多倍体）、2 个动物、2 个原生生物、3 个病毒分节段/非分节段案例。先拉 assembly 和 annotation metadata；用 OMA/eggNOG 与 OrthoFinder 对照建立 gene family baseline；再用 IQ-TREE/PGGB 做少量基准；HGT 结合 presence-absence、gene tree、mobile element 和 contamination screen；杂交/渐渗用群体基因组与网络方法。完成 benchmark 后才扩至更广物种。
