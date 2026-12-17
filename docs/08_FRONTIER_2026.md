# 2026 前沿方向补充

## Pangenome 与系统发育不可混淆
2026-10 的 pangenome 术语与方法综述建议建立跨分类层级的可复现比较基因组规范，并报告分析程序、数据结构和采样框架。2026-08 的宏演化综述强调，泛基因组/图路径呈现序列共享和变异，但无法单独区分共同祖先、不完全谱系分选、渐渗、独立起源和处理伪影。因此项目图谱要把“表示层”与“历史推断层”分开。

## HGT 应多证据并行
2026 年 HGT 方法比较提示，presence/absence 轮廓在研究场景中可能优于仅依赖 gene-tree reconciliation 的方法；2026 年 Kente 提出基于微生物泛基因组图的 HGT 检测思路。这意味着项目不应仅使用一棵基因树和物种树判定转移。建议对 HGT 候选集同时记录 presence-absence、局部图路径/片段、基因树拓扑、移动元件、样本污染和分类取样。

## 网络演化
杂交、渐渗、HGT 等网状过程无法完全由二叉树表达。2026 年系统发育网络综述讨论了显式概率网络、可辨识性和规模化问题。平台应同时保存 tree 和 network，不应将 network edge 简化成树枝。

## 当前关键论文
- Pangenome grammar: https://doi.org/10.1128/mmbr.00403-25 (2026-10-05)
- Macro-evolution in pangenome era: https://doi.org/10.1111/jse.70102 (2026-08-16)
- HGT method comparison: https://pmc.ncbi.nlm.nih.gov/articles/PMC12301182/
- Kente graph-based HGT: https://pmc.ncbi.nlm.nih.gov/articles/PMC13321334/
- Phylogenetic networks review: https://academic.oup.com/sysbio/article/75/6/1033/8729353
