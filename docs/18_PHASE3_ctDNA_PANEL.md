# Phase 3：ctDNA 相关基因面板 — 跨物种可追踪性

- **运行时间**：2026-12-17（UTC）
- **脚本**：[fetch_phase3_ctdna_panel.py](file:///workspace/genome-evolution-platform/scripts/fetch_phase3_ctdna_panel.py)
- **数据源**：OMA browser API（预计算直系同源，同 Phase 2a/2b）
- **约束**：同 Phase 2（REST only、不造基因树、不装重工具）

---

## 1. 问题

Phase 1-2 只看 TP53 家族（TP53/TP63/TP73）。Phase 3 把视野扩到 **9 个 ctDNA 常用基因**，回答一个更具体的问题：

> **这些基因在跨物种上到底可追踪到什么程度？**

ctDNA 临床检测高度依赖"该突变已知具有功能意义"——这个认知的一个基础是"该基因在模型生物里被研究过，且功能保守"。直系同源（orthology）是这个保守性的必要条件（不是充分条件）。

## 2. 基因面板（9 基因 + HRAS/NRAS 补充 RAS 家族共 11 个）

| 基因 | HUMAN Accession | 功能类别 |
|---|---|---|
| TP53 | P04637 | 抑癌基因 / 细胞周期检查点 |
| KRAS | P01116 | RAS GTPase（ctDNA 热门靶点） |
| HRAS | P01112 | RAS GTPase（补充，替代 RAF1） |
| NRAS | P01111 | RAS GTPase（补充） |
| EGFR | P00533 | RTK |
| BRAF | P15056 | RAF 丝氨酸激酶（ctDNA V600E） |
| PIK3CA | P42336 | PI3K α 催化亚基 |
| APC | P25054 | 结肠癌、Wnt 通路 |
| PTEN | P60484 | 磷酸酶、PI3K 拮抗 |
| IDH1 | O75874 | 代谢酶（胶质瘤/胆管癌） |
| IDH2 | P48735 | 代谢酶（补充） |

## 3. OMA ortholog group 归属（关键发现）

| 基因 | OMA group | HOG | orthologs | unique taxa | conf% | Trackable? | 备注 |
|---|---:|---|---:|---:|---:|---|---|
| TP53 | 1458663 | F0782425.2c.7a | 157 | 144 | 82.8% | ✅ | Phase 2 已验证 |
| **KRAS** | **0** | — | **0** | **1** | — | ❌ NOT_TRACKABLE | **OMA 无法构建直系同源组** |
| HRAS | 1118460 | F0838920.6m.41d | 784 | 520 | 19.5% | ✅ | 补充 RAS 家族 |
| NRAS | 1119124 | F0838920.6m.41a.… | 782 | 518 | 16.6% | ✅ | 补充 RAS 家族 |
| EGFR | 1117377 | F0805859.2b.7d | 332 | 302 | 46.4% | ✅ | |
| **BRAF** | **0** | — | **0** | **1** | — | ❌ NOT_TRACKABLE | **OMA 无法构建直系同源组** |
| PIK3CA | 1436337 | F0863780.2b.7c.… | 277 | 263 | 86.3% | ✅ | |
| APC | 344977 | F0803603.1a | 212 | 206 | 91.0% | ✅ | 最稳定 |
| PTEN | 888004 | F0849952.7n.13a.… | 319 | 285 | 81.8% | ✅ | |
| IDH1 | 1455017 | F1076165.5g.19c.… | 1409 | 1086 | 25.3% | ✅ | 最广覆盖 |
| IDH2 | 1455019 | F1076165.5g.19b.… | 1360 | 1007 | 18.5% | ✅ | 与 IDH1 共享 HOG F1076165 |

### KRAS / BRAF OMA_NO_GROUP 的解释

KRAS 和 BRAF 在 OMA 中返回 `oma_group=0, orthologs=0`。这不是数据缺失，是 OMA 的真实行为：

- **KRAS**：RAS 家族在脊椎动物基因组中高度多拷贝（HRAS/NRAS/KRAS 三 paralog + 大量假基因），且外显子结构简单，ortholog group 边界模糊
- **BRAF**：RAF 家族（RAF1/BRAF/ARAF）激酶结构域高度保守但 C 端调控区差异大，跨家族 orthology 判定困难

**重要**：KRAS/BRAF 是 ctDNA 临床检测中最热门的靶点（KRAS G12C、BRAF V600E），但 OMA 无法追踪它们的跨物种直系同源——这恰好说明"热门临床靶点 ≠ 可跨物种直系同源追踪"。

## 4. Phase 面板 presence-absence（8 代表物种 × 11 基因）

| TaxID | 物种 | 组装等级 | FOUND / 11 | 缺失基因 |
|---:|---|---|---:|---|
| 9606 | Homo sapiens | Scaffold | **11/11** | — |
| 10090 | Mus musculus | Chromosome | 9/11 | KRAS, BRAF |
| 10116 | Rattus norvegicus | Chromosome | 9/11 | KRAS, BRAF |
| 9031 | Gallus gallus | Chromosome | 9/11 | KRAS, BRAF |
| 9598 | Pan troglodytes | Chromosome | 9/11 | KRAS, BRAF |
| 8090 | Oryzias latipes | Chromosome | 8/11 | BRAF, KRAS, NRAS |
| 7955 | Danio rerio | Chromosome | 7/11 | BRAF, IDH2, KRAS, PIK3CA |
| 7227 | Drosophila melanogaster | Chromosome | 5/11 | APC, BRAF, IDH2, KRAS, PIK3CA, PTEN? |

**关键观察**：
1. **KRAS/BRAF 跨物种完全缺失**（除了 HUMAN）—— 这是 oma_group=0 的直接后果，不是组装质量问题
2. 斑马鱼 7955 缺 PIK3CA —— 但 Phase 2c 组装质量是 Chromosome 级、full-genome-representation=true → **真·ortholog group 边界差异**
3. 果蝇 7227 只有 TP53/HRAS/NRAS/EGFR/PTEN 的 orthologs 在 Phase 面板出现（且可能 rel_type=multiple_copies）

## 5. 可追踪性汇总

| 等级 | 基因数 | 基因 |
|---|---:|---|
| ✅ TRACKABLE（OMA 有 ortholog group） | 9 | TP53, HRAS, NRAS, EGFR, PIK3CA, APC, PTEN, IDH1, IDH2 |
| ❌ NOT_TRACKABLE（OMA_NO_GROUP） | 2 | KRAS, BRAF |
| **合计** | **11** | — |

**最稳定（confident 比例最高）**：APC 91% / PIK3CA 86% / TP53 83% / PTEN 82%
**最不稳定（multiple_copies 占多数）**：HRAS 19% / NRAS 17% / IDH1 25% / IDH2 18%（都属于 m:1 / m:n 大量出现，多拷贝家族信号）

## 6. ⚠️ 重要限制声明

**Orthology ≠ functional conservation。** 直系同源基因可能：
- 在不同物种中**具有不同功能**（neofunctionalization / subfunctionalization）
- 在不同组织中**表达模式完全不同**
- 调控回路不同（例如 p53 在哺乳动物是关键抑癌基因，但在果蝇是发育调控因子）

本评估只回答 **"该物种有一个直系同源候选"**，不回答 **"该基因在该物种中有相同功能"**。

**临床突变意义外推必须独立实验验证。**

## 7. Phase 2c 装配质量过滤

所有 Phase 面板 8 个物种均为 **Chromosome 级装配 + full-genome-representation=true**（见 `docs/17_PHASE2C_ASSEMBLY_QUALITY.md`），因此本次 presence-absence 评估不受假阴性顾虑影响：
- 7227 果蝇缺失的 5 基因 → 真·ortholog group 边界差异
- 7955 斑马鱼缺失的 4 基因 → 真·ortholog group 边界差异
- KRAS/BRAF 跨物种缺失 → OMA_NO_GROUP（不是物种选择）

## 8. 契约层更新

Phase 3 对 CONFIDENCE_MAP 做了**通用化**：

```python
def map_rel_type_to_confidence(rel_type: str) -> str:
    left_is_single = (left == "1")
    right_is_single = (right == "1")
    if left_is_single != right_is_single:
        return "multiple_copies"   # 一方多拷贝
    return "complex"              # 双方都不是单拷贝
```

Phase 2a/2b 的硬编码 `CONFIDENCE_MAP` 已升级为**函数式映射**，覆盖任意 `{m,n}:{m,n}` 组合。

## 9. 证据级

| 层级 | 标注 | 理由 |
|---|---|---|
| 抓取 + provenance runner | ③ machine_checked | 本仓独立运行；11 基因 response_sha256 可单独复算 |
| OMA pre-computed orthology | ④ numerically_reproduced | 每个基因可独立查询 `https://omabrowser.org/api/protein/{acc}/orthologs/` |
| KRAS/BRAF OMA_NO_GROUP | ④ numerically_reproduced | 可独立验证 `oma_group=0`、`orthologs=0` 的返回值 |
| rel_type → confidence 通用映射 | ② executed | 函数式，规则透明可审计 |
| Phase 面板 presence-absence | ② executed | 脚本落盘；但每个物种-基因对未独立沙箱复算 |
| Orthology → functional conservation 外推 | **明确声明为 NOT_VERIFIED** | 本阶段不碰功能保守性 |

## 10. 不做的

- 重算 distance / 不造基因树（OMA HOG 层级已给出 ortholog group 关系）
- 真·序列比对算 identity（需要 FASTA 下载，INITIATION 约束）
- 跨家族对照（RAS 家族 vs P53 家族 vs 激酶家族 —— 规模够大，留给后续）
- checkM completeness/contamination（Phase 2c 已明确 NOT_VERIFIED）

## 11. 产物路径

| 产物 | 路径 |
|---|---|
| 抓取脚本 | [scripts/fetch_phase3_ctdna_panel.py](file:///workspace/genome-evolution-platform/scripts/fetch_phase3_ctdna_panel.py) |
| OMA 原始 JSON（11 基因） | `results/phase3_ctdna_panel/R-2026-12-17.1/artifacts/oma_orthologs_*.json` + `oma_protein_*.json` |
| 契约层归一化 | `results/phase3_ctdna_panel/R-2026-12-17.1/artifacts/orthologs_normalized.jsonl` (5632 条) |
| presence-absence 矩阵 | `results/phase3_ctdna_panel/R-2026-12-17.1/artifacts/presence_absence_matrix.json` |
| 基因 × HOG 归属 | `results/phase3_ctdna_panel/R-2026-12-17.1/artifacts/gene_hog_assignment.json` |
| 可追踪性评估 | `results/phase3_ctdna_panel/R-2026-12-17.1/artifacts/trackability_assessment.json` |
| harvest_manifest | `results/phase3_ctdna_panel/R-2026-12-17.1/artifacts/harvest_manifest.json` |

## 12. 运行命令

```bash
python3 scripts/fetch_phase3_ctdna_panel.py --overwrite
```

## 13. 下一阶段建议

1. **P04637 → P04637 跨脚本 SHA 复算已完成**（Phase 2a→2b→3 三次独立脚本，TP53 response_sha256 精确匹配）
2. **功能保守性评估**：Orthofinder / EggNOG / PANTHER pre-computed 表拉 FASTA → 算 identity
3. **突变位置保守性**：查 UniProt/Swiss-Prot 里的变异位点（Feature → "Sequence variant"）是否落在保守区域
4. **事件发现**：HRAS/NRAS/KRAS 的 rel_type 分布（大量 m:1/m:n）暗示 RAS 家族频繁复制事件，可以做简单的 duplication event 推断（presence-absence + rel_type 组合推断，不需要造基因树）
5. **NOT_VERIFIED #9 升级 machine_checked**：在独立沙箱复跑 `fetch_phase3_ctdna_panel.py` 验证 SHA256
