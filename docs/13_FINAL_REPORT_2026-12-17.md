---
title: "跨物种基因演化与 ctDNA 综合研究平台 — 本轮最终交付报告"
author: "TOE-SYLVA"
date: "2026-12-25"
version: "v1.0"
status: DRAFT
keywords:
  - "研究架构"
  - "本轮实际实现"
  - "实际验证"
  - "科学决策"
---
# 跨物种基因演化与 ctDNA 综合研究平台 — 本轮最终交付报告

日期：2026-12-17  
平台版本：Genome Evolution Platform 0.2.0  
Schema：Genome Evolution 1.0.0；Locus Symbolizer 2.0.0  
最终本地测试：见 release validation report；31/31 schema 文件校验通过（30 个 JSON Schema Draft 2020-12 meta-validation + `SCHEMA_VERSIONS.json` 索引一致性）；56 个 pytest 测试通过；追加 54 条 live public metadata records。

## 1. 研究架构

本次按双项目设计：

- `ctdna-modeling` 继续作为人类肿瘤、ctDNA、CHIP、MRD、测序误差和临床验证分支。
- `genome-evolution-platform` 建立跨物种身份、基因家族、系统发育、演化事件、人工构建来源、表型和相互作用的通用研究内核。
- 共享内容是版本化基因身份、Locus Symbolizer v2、证据等级、数据来源与 provenance；不共享未经验证的生物机制参数。

## 2. 本轮实际实现

- 31 个 schema 文件（30 份 JSON Schema + 1 个版本索引），涵盖物种、基因组组装、序列、基因/转录本/蛋白质、家族/同源、样本、变异、表达、拷贝数、表型观测与断言、调控、相互作用、蛋白结构域、泛基因组成员、演化速率、系统发育树/网络、祖先状态、演化事件、人工构建、证据、数据来源和位点符号。
- Assembly + Taxon scoped Gene Instance ID；Provider + Release scoped Gene Family ID；Gene Identity Registry。
- Taxonomy crosswalk 作为带方法和来源的映射断言保存，不自动折叠不同分类体系。
- Event Ledger 覆盖基因复制/丢失/融合/分裂、HGT、杂交、渐渗、多倍化、内共生转移、病毒重组/重配、一般重组、易位、人工构建、基因编辑和转录本融合。
- HGT/人工构建/表型因果等设置不同证据门槛；独立证据组计数，替代解释保留。
- Locus Symbolizer v2：SBS96、assembly/taxon 绑定、未知值显式保留、连续 GC/mappability、样本/时间/细胞状态与固定位点上下文分离。
- JSONL 与 SQLite WAL registry；支持图查询；支持来源/证据与交叉引用。
- NCBI Taxonomy 分页元数据客户端、NCBI Datasets assembly metadata 脚本、UniProtKB TSV metadata 客户端、ENA Portal TSV metadata 客户端、OrthoFinder Orthogroups.tsv 导入器。
- 外部程序 provenance runner：不使用 shell evaluation，记录 argv、输入 SHA-256、版本、执行状态、stdout/stderr。
- 28 项数据源/知识资源、16 项软件/工程、17 项代表性 taxon 启动面板、8 类基准任务。
- ctDNA bridge，保留原主线、不覆盖远端仓库。

## 3. 实际验证

| 检查 | 结果 |
|---|---:|
| Python tests | 50 passed |
| JSON Schemas | 31/31 files valid (30 meta-validated + index) |
| 数据资源目录 | 28 项、ID 无重复 |
| 软件目录 | 16 项、ID 无重复 |
| 代表性物种 | 17 项、ID 无重复 |
| 基准问题类别 | 8 项、ID 无重复 |
| Synthetic registry demo | 2 合成 gene instances + 1 candidate HGT |
| Python compileall | 通过 |
| External tool runner smoke test | 成功；输入 hash 和 stdout/stderr manifest 已生成 |

合成 HGT 保持 candidate，原因包括缺少污染评估、基因树/profile 证据和充分物种取样证据。这不是实际 HGT 发现。

## 4. 科学决策

1. 基因实例不是全球统一 ID；必须依赖物种、组装、来源命名空间和源基因 ID。
2. Orthology/Homology 是带 provider、release 和方法的断言；不能按基因符号相同就合并。
3. SBS96 是生物学序列上下文分类，不是测序技术错误率。技术误差要由特定平台/化学/UMI/读段方向/批次对照实测。
4. 基因树与物种树冲突不等于 HGT；需要污染、组装、分类采样、presence/absence、移动元件和替代机制排除。
5. 细菌 HGT、真核杂交、渐渗、多倍化、病毒重组/重配、肿瘤融合转录本和人工构建不能合并为同一个事件模型。
6. 表达相关、物理互作、遗传互作、因果效应分开存储，表型断言必须有组织、细胞、发育、环境和测定上下文。
7. 未知注释必须保留为 unknown/null；不得默认不存在重复或可比对性高。
8. 所有受控数据、许可未知数据和第三方软件需先核实访问权、许可和再分发条件。

## 5. 当前仍未完成的部分

- 没有批量下载 28 个数据源的全部基因组、蛋白组、reads、单细胞或表型数据。
- NCBI、UniProt 和 ENA 客户端的 parser/input guard 经本地测试；本轮没有执行 live API harvest。
- 未运行 OrthoFinder、IQ-TREE 3、HGTector2、SNaQ.jl、HyDe、PGGB 等真实大型任务；只提供导入器、运行模板和 provenance runner。
- 没有推断全物种的基因树、HGT 全景、杂交网络或人工构建全集。
- 没有取得临床受控数据，也没有完成临床验证。
- GitHub connector 连接尚未确认；没有修改/推送 `yimeng2026/ctdna-modeling` 远端仓库。

## 6. 推荐的下一阶段

1. 选择每个大类群代表性高质量基因组，先下载 metadata 和 protein annotation；记录 assembly quality、source release 和 license。
2. 用 OMA/eggNOG 建立 provider orthogroup baseline；在同一固定数据子集上用 OrthoFinder 独立复算。
3. 选有 curated truth 的 gene duplication/loss 与 HGT 案例，比较 gene-tree reconciliation、presence/absence、synteny、mobile-element 和污染敏感性。
4. 用有群体基因组/亲本样本的植物、真菌或动物杂交案例验证网络推断；不将网络边直接解释为确定历史。
5. 接入 Bgee、GO、Monarch、BioGRID、GWAS Catalog v2 和 Open Targets 当前 release，按物种/组织/细胞/环境分层。
6. 对人工构建只进行可追溯来源登记和来源证据评分，不凭序列相似性进行身份归因。
7. 在远端 GitHub 建立独立分支/PR，运行 CI 和 code review，再考虑合并到相关项目。

## 7. 参考入口

- NCBI Datasets summary genome CLI: https://www.ncbi.nlm.nih.gov/datasets/docs/v2/reference-docs/command-line/datasets/summary/genome/
- UniProt REST API: https://www.uniprot.org/api-documentation/
- ENA Portal API: https://ena-docs.readthedocs.io/en/latest/retrieval/programmatic-access/advanced-search.html
- OMA 2027 article (published 2026-11-24): https://doi.org/10.1093/nar/gkag1229
- COSMIC SBS96: https://cancer.sanger.ac.uk/signatures/sbs/sbs96/
- GWAS Catalog REST API v2: https://www.ebi.ac.uk/gwas/docs/programmatic-access/rest-api/
- Open Targets GraphQL current API: https://platform-docs.opentargets.org/data-access/graphql-api
- Pangenome grammar/reproducibility: https://doi.org/10.1128/mmbr.00403-25
- Pangenome-era macroevolution: https://doi.org/10.1111/jse.70102
- HGT method comparison: https://pmc.ncbi.nlm.nih.gov/articles/PMC12301182/
- Phylogenetic networks review: https://academic.oup.com/sysbio/article/75/6/1033/8729353


## Live public metadata pilot

The next validated release adds 24 NCBI Taxonomy records, 10 NCBI Datasets assembly metadata examples and 20 reviewed UniProtKB *E. coli* protein metadata rows; 54 normalized records are imported into SQLite. This remains a bounded metadata pilot: it does not contain a full species census, genome FASTA, raw reads or clinical cohort. See `docs/19_LIVE_DATA_HARVEST_2026-12-17.md`.
