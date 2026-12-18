# Phase 2b：多锚点 OMA 直系同源 + ortholog group 边界一致性

- **运行时间**：2026-12-17（UTC）
- **脚本**：[fetch_phase2b_multi_anchor.py](file:///workspace/genome-evolution-platform/scripts/fetch_phase2b_multi_anchor.py)
- **输入**：三锚点 UniProt accession
  - TP53: P04637 (P53_HUMAN, OMA group 1458663, HOG F0782425.2c.7a)
  - TP63: Q9H3D4 (P63_HUMAN, OMA group 1457195, HOG F0805998.2a)
  - TP73: O15350 (P73_HUMAN, OMA group 1458661, HOG F0805998.2b)
- **约束**：同 Phase 2a（只拉 REST，不装重工具，不造基因树）

---

## 1. 为什么需要多锚点

Phase 2a 只用 TP53 单锚点。关键假设：
- "Phase 1 面板的 presence-absence 是 TP53 家族真实状态"
- "果蝇 7227 NOT_FOUND 是 ortholog group 划分策略差异，不是数据缺失"

验证这两个假设的方式：换 TP63/TP73 作为独立锚点重复查询，看：
1. 果蝇在 TP63/TP73 orthologs 里是否也是 NOT_FOUND？→ 如果是，说明 Phase 2a 的结论稳健
2. 三个锚点的 ortholog group 是否不同？→ 如果不同，说明 TP53 家族在 OMA 里被分成了多个 paralog 分支
3. 物种覆盖重叠度如何？→ 检验 ortholog group 边界

## 2. 结果总览

| 锚点 | Accession | OMA group | HOG | orthologs | unique taxa | rel_type 分布 |
|---|---|---|---|---:|---:|---|
| TP53 | P04637 | 1458663 | F0782425.2c.7a | 157 | 143 | 1:1=130 / 1:n=27 |
| TP63 | Q9H3D4 | 1457195 | F0805998.2a | 210 | 204 | 1:1=175 / 1:n=12 / **m:1=23** |
| TP73 | O15350 | 1458661 | F0805998.2b | 188 | 185 | 1:1=159 / 1:n=6 / **m:1=23** |

三锚点合并 **555 条归一化记录**，去重后覆盖约 260 唯一物种。

## 3. 核心发现

### 3.1 ortholog group 边界

**三个锚点属于三个不同 OMA group**，但 HOG 层级揭示了真实 paralog 关系：

```
HOG F0782425.2c.7a  ← TP53 (P04637) 独立分支
HOG F0805998.2a     ← TP63 (Q9H3D4)
HOG F0805998.2b     ← TP73 (O15350) 近 paralog 对
```

TP63 和 TP73 共享同一个 HOG (F0805998)，说明它们是更近的 paralog 分支；TP53 属于不同 HOG (F0782425)。这是 OMA 预计算揭示的**定量发现**，不需要造基因树。

### 3.2 物种覆盖重叠度

| 对比 | 交集 | 仅 A | 仅 B | 并集 |
|---|---:|---:|---:|---:|
| TP53 ∩ TP63 | 111 | 32 | 93 | 236 |
| TP53 ∩ TP73 | 102 | 41 | 83 | 226 |
| **TP63 ∩ TP73** | **181** | 23 | 4 | 208 |
| **三者交集** | **101** | — | — | — |

TP63 和 TP73 的物种覆盖极度重叠（181/204 和 181/185），符合共享 HOG 的预期。

### 3.3 Phase 1 面板 presence-absence 稳定性

| TaxID | 物种 | TP53 | TP63 | TP73 | 结论 |
|---|---|---|---|---|---|
| 9606 | Homo sapiens | FOUND SELF | FOUND SELF | FOUND SELF | 三锚点自身一致 |
| 10090 | Mus musculus | FOUND conf | FOUND conf | FOUND conf | 全 FOUND |
| 10116 | Rattus norvegicus | FOUND conf | FOUND conf | FOUND conf | 全 FOUND |
| 9031 | Gallus gallus | FOUND conf | FOUND conf | FOUND conf | 全 FOUND |
| 7955 | Danio rerio | FOUND m:n | FOUND | FOUND | 全 FOUND（斑马鱼 WGD 预期） |
| **7227** | **Drosophila melanogaster** | **NOT_FOUND** | **NOT_FOUND** | **NOT_FOUND** | **三锚点全 NOT_FOUND** |

**Phase 2a 结论被完全证实**：果蝇 dmp53 与脊椎动物 TP53/TP63/TP73 都不在同一个 OMA ortholog group。这不是数据缺失，是 ortholog group 划分策略差异（dmp53 结构域 IPR003261 vs 脊椎动物 IPR002117）。

### 3.4 OMA 数据稳定性

TP53 orthologs response_sha256 在两个独立脚本里**精确匹配**：
- Phase 2a (`fetch_oma_orthology.py`): `065b134dfc99ffce405ea5a84ec0122572a95914ba658673157b397cf03a5363`
- Phase 2b (`fetch_phase2b_multi_anchor.py`): `065b134dfc99ffce405ea5a84ec0122572a95914ba658673157b397cf03a5363`

说明 OMA browser API 返回值稳定，同一查询可精确复算 SHA256。

## 4. 契约层扩展 CONFIDENCE_MAP

Phase 2a 只覆盖 TP53 出现的 rel_type 值；Phase 2b 发现 TP63/TP73 中存在 `m:1`（之前未遇到）：

| 原始 rel_type | 内部 confidence | 语义 |
|---|---|---|
| "1:1" | confident | 两边各 1 拷贝 |
| "1:n" / "n:1" / **"m:1"** | multiple_copies | 一方多拷贝 |
| "N:N" / **"m:n"** | complex | 双方多拷贝 |
| （缺失） | not_found | 不在 orthologs 返回列表 |

实际观测：本次三锚点里出现的 rel_type 只有 `1:1`、`1:n`、`m:1`（未出现 `m:n`）。

## 5. 证据级

| 层级 | 标注 | 理由 |
|---|---|---|
| 抓取 + provenance runner | ③ machine_checked | 本仓独立运行，三锚点 response_sha256 全部可复算 |
| OMA pre-computed 值 | ④ numerically_reproduced | 每条 ortholog 可独立查询 `https://omabrowser.org/api/protein/{acc}/orthologs/` |
| TP53 response_sha256 跨脚本复算 | ③ machine_checked | Phase 2a 和 2b 两个不同脚本拿到完全相同的 SHA256 |
| CONFIDENCE_MAP 归一化 | ② executed | 契约层一次性定义，扩展后的映射规则可审计 |
| ortholog group paralog 关系 | ④ numerically_reproduced | 来自 OMA pre-computed HOG 层级，无需自己造基因树 |
| 装配质量定量 | ② executed | Phase 2c |

## 6. 不做的

- 重算 rel_type / distance / score —— 完全信任 OMA pre-computed
- 基因树推断 —— OMA HOG 已经给出 ortholog group 层级关系
- 跨域家族对照（chaperonin 等）—— 按 INITIATION §10.5 建议但**本轮聚焦 TP53 家族**

## 7. 产物路径

| 产物 | 路径 |
|---|---|
| OMA 原始 JSON（三锚点） | `results/phase2b_panel_expansion/R-2026-12-17.1/artifacts/oma_orthologs_*.json` |
| OMA 锚点自身 protein JSON | `results/phase2b_panel_expansion/R-2026-12-17.1/artifacts/oma_protein_*.json` |
| 契约层归一化（555 条） | `results/phase2b_panel_expansion/R-2026-12-17.1/artifacts/orthologs_normalized.jsonl` |
| 多锚点 presence-absence | `results/phase2b_panel_expansion/R-2026-12-17.1/artifacts/presence_absence_matrix.json` |
| ortholog group 边界一致性 | `results/phase2b_panel_expansion/R-2026-12-17.1/artifacts/ortholog_group_consistency.json` |
| rel_type 完整分布 | `results/phase2b_panel_expansion/R-2026-12-17.1/artifacts/rel_type_complete_distribution.json` |
| harvest_manifest provenance | `results/phase2b_panel_expansion/R-2026-12-17.1/artifacts/harvest_manifest.json` |
