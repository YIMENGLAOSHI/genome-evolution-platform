# Phase 4 · 驱动基因跨物种可追踪性面板（第一版，2026-12-18）

方向①第一步：把 Phase 3 的「11 个 ctDNA 基因 × 8 物种」扩到 **102 个癌症驱动基因**，
用同一套 OMA 预计算同源 + UniProt accession 解析跑通，并用**独立实现**复算校验。

## 1. 方法与数据

| 环节 | 实现 | 产物 |
|---|---|---|
| 面板定义 | `config/driver_panel_100.csv`（102 个符号 + 12 类功能类别） | 面板清单 |
| 符号 → accession | UniProt REST：`gene_exact:<symbol> AND organism_id:9606 AND reviewed:true` | `uniprot_map.json` |
| 同源记录 | OMA browser API：`/api/protein/{acc}/orthologs/`（预计算，非现场建树） | `oma_compact_<acc>.json`（每基因的紧凑记录：物种、rel_type、group、score、distance） |
| 汇总 | `scripts/fetch_driver_panel.py`：每基因物种数、rel_type 分布、9 个模式物种命中 | `trackability.csv`、`presence_absence_panel.json` |
| 独立复算 | `scripts/recompute_trackability.py`：**不复用抓取代码**，从 compact 记录重算 7 个字段与 738 个矩阵格 | `recompute_diff.json` |

模式物种：人 9606、小鼠 10090、大鼠 10116、斑马鱼 7955、非洲爪蟾 8364、果蝇 7227、
线虫 6239、酿酒酵母 559292、拟南芥 3702。

## 2. 覆盖与结果

- 面板 **102** 个基因：解析并拿到 OMA 数据 **82** 个（80.4%），未拿到 **20** 个（19.6%）。
- 未拿到的 20 个全部是 `oma_empty`（OMA 该蛋白无预计算同源记录），**不是** accession 解析失败：
  ATM、BAP1、BRAF、BRCA1、BRCA2、CDH1、EZH2、FBXW7、FGFR1、FGFR2、GATA3、GNAS、
  HNF1A、KRAS、MEN1、MYD88、RAC1、ROS1、RUNX1、WT1。
- 82 个有数据的基因全部 `trackable=yes`，中位物种数 **265**。
- 9 个模式物种命中数分布：3 个物种 4 个基因、4 个物种 29 个、5 个物种 19 个、6 个物种 16 个、
  7 个物种 2 个、8 个物种 11 个、0 个物种 1 个（ATR）。
- 独立复算：**MATCH**，82 基因 × 7 字段 = 574 项、738 个矩阵格，差异 **0**。

### 为什么「未追踪」集中在特定的基因

`oma_empty` 并非随机缺失。本次命中的 20 个基因偏向三类：
大规模多拷贝/多结构域家族（BRCA1/2、ATM、BAP1）、短蛋白或快速演化（KRAS、BRAF、MEN1）、
以及 OMA 建组门槛未覆盖的转录因子（GATA3、HNF1A、RUNX1）。
这与 Phase 3 的 KRAS/BRAF 结论一致：**OMA group 的可建性反映的是家族结构与建组门槛，不是基因的生物学重要性**。
因此本表的 `not_fetched` 一律解释为「OMA 预计算数据不可用」，不得写成「该基因不可跨物种研究」。

## 3. 能回答与不能回答

- 能回答：某个驱动基因在 OMA 已建组范围内，有多少物种带有直系同源候选；在 9 个模式物种中的存在情况。
- 不能回答：直系同源 ≠ 功能保守；本表不含基因树、不含 HGT/多倍化判定、不做临床外推。
- 已知偏差：面板按符号解析到 **reviewed 人源** 条目，一个符号只取第一条，可能漏掉同义异构体；
  OMA 为预计算快照（API 无版本号），重跑可能随上游发布变化。

## 4. 复现

```bash
# 需网络（UniProt + OMA）；已有 compact 文件时自动复用，--refresh 强制重抓
python3 scripts/fetch_driver_panel.py
# 独立复算（离线）
python3 scripts/recompute_trackability.py --check
# 清单（离线）
make results && make results-check
```

许可：OMA 抓取数据按根目录 `NOTICE` 仅限本仓研究使用、不得再分发；
本目录的 compact 记录已去掉了原始响应体的冗余字段，仅为可复算所需的最小集合。
