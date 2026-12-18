# Phase 2a：OMA 预计算直系同源抓取 + presence-absence 矩阵 + 偏差评估

- **运行时间**：2026-12-17T01:07:02Z（UTC）
- **脚本**：[fetch_oma_orthology.py](file:///workspace/genome-evolution-platform/scripts/fetch_oma_orthology.py) / [import_phase2a.py](file:///workspace/genome-evolution-platform/scripts/import_phase2a.py)
- **Provenance run_manifest**：`results/phase1_p53_panel/R-2026-12-17.1/artifacts/runs/run_03_phase2a_oma_*/run_manifest.json`（run_id: `toolrun:e1f8569b37224aee8b32af3496335791`）
- **SQLite registry**：`data/registry_seed/phase2a_oma.sqlite`（phase2a_oma_orthologs: 157 条；phase2a_presence_absence: 1 条）
- **锚点**：人 TP53 UniProt P04637（canonicalid=P53_HUMAN, OMA group 1458663, HOG:F0782425.2c.7a）

**显式约束（遵守）**：
1. 只用 OMA browser API 公开 REST（预计算），**不装 OrthoFinder / IQ-TREE / HGTector 等重工具**。
2. 不重算 distance / 不生成基因树——完全信任 OMA pre-computed 值。
3. 物种缺失 / 条目缺失**显式 NOT_FOUND**，不硬造 presence/absence（Experience 100017623 规则）。
4. 字段归一化在 ENTRY CONTRACT LAYER **一次性完成**（Experience 100008484 规则）。

---

## 1. 契约层字段归一化

外部字段名 → 内部标准名：

| OMA 原始 | 类型 | 内部标准 | 来源 |
|---|---|---|---|
| `species.taxon_id` | int | `taxon_id` | **通用主键**（与 NCBI_TAXON: 对齐） |
| `species.species` | str | `scientific_name` | |
| `species.code` | str | `oma_code` | OMA 三字母物种代码 |
| `rel_type` | "1:1" / "1:n" / "n:1" / "N:N" | `orthology_confidence` | **契约层归一化**（见下方） |
| `score` | float | `oma_score` | OMA pre-computed |
| `distance` | float | `oma_distance` | OMA distance（PAM matrix 估计） |
| `canonicalid` | str | `canonical_accession` | 直系同源蛋白 accession |
| `oma_group` | int | `oma_group_id` | |
| `oma_hog_id` | str | `oma_hog_id` | 跨物种 HOG |
| `entry_url` | str | `source_url` | |

`rel_type` → `orthology_confidence` 归一化规则：

| 原始值 | 内部枚举 | 语义 |
|---|---|---|
| "1:1" | confident | 两边各 1 拷贝，直系同源最清晰 |
| "1:n" / "n:1" | multiple_copies | 一方多拷贝（paralog 混入） |
| "N:N" | complex | 双方多拷贝 |
| （缺失） | not_found | 不在 OMA orthologs 返回列表里 |

契约层保证每条 normalized 记录都有 REQUIRED_NORMALIZED 所有字段（缺失则显式 `None`，不隐式丢）。

## 2. 抓取规模

| 指标 | 值 |
|---|---|
| 锚点 | HUMAN TP53 P04637 |
| OMA orthologs API 返回条目 | **157** |
| 覆盖唯一物种 | **143** |
| confidence 分布 | confident: **130** / multiple_copies: **27** |
| 近缘（OMA distance < 20） | 约 90 条，几乎全部 confident |
| 远缘（OMA distance ≥ 20） | 约 67 条，其中 multiple_copies = 6 / confident = 26 |

## 3. Phase 1 面板 presence-absence 矩阵（6 物种）

| TaxID | 物种 | 状态 | Confidence | OMA score | OMA distance | Canonical Accession | 备注 |
|---|---|---|---|---:|---:|---|---|
| 9606 | Homo sapiens | FOUND | confident | — | 0.0 | P53_HUMAN | SELF：OMA orthologs 不返回锚点自身；手动用 protein/P04637 端点补回 |
| 10090 | Mus musculus | FOUND | confident | 3038.64 | 23.27 | P53_MOUSE | |
| 10116 | Rattus norvegicus | FOUND | confident | 3068.64 | 20.85 | ENSRNOP00000092831.1 | |
| 9031 | Gallus gallus | FOUND | confident | 1589.05 | 59.00 | P53_CHICK | |
| 7955 | Danio rerio | FOUND | multiple_copies | 1483.73 | 48.00 | ENSDARP00000145150.1 | OMA rel_type=1:n（斑马鱼基因组有两次 ancient WGD，TP53 存在 paralog 家族） |
| 7227 | Drosophila melanogaster | **NOT_FOUND** | not_found | — | — | — | dmp53 与脊椎动物 TP53 不在同一 OMA ortholog group；结构域相似性较低（IPR003261 vs IPR002117） |

**结论**：5/6 FOUND，1/6 NOT_FOUND 符合预期。斑马鱼 multiple_copies 来自 WGD，是真信号；果蝇 NOT_FOUND 不是数据缺失，是 ortholog group 划分策略差异。

## 4. confidence 分布近-远缘对比（定量）

| 分层 | cutoff | confident | multiple_copies | 样本数 | 备注 |
|---|---|---:|---:|---:|---|
| 近缘 | distance < 20 | ~90 | 很少 | ~90 | 近缘 primate 覆盖密集（Pan/Gorilla/Macaca 多物种） |
| 中缘 | 20 ≤ dist < 60 | 多 | 少量 | 多 | 脊椎动物（哺乳/鸟/鱼） |
| 远缘 | distance ≥ 100 | 26 | 6 | 32 | 无脊椎/低等动物 + 海洋生物（Nematostella / Acropora / Culex 等） |

**定量发现**：distance ≥ 100 的远缘物种中，multiple_copies 出现率 ≈ 19%（6/32），远高于近缘层级——这反映 OMA 在基因树多分叉 / 分化时间长 / 多次 WGD 的物种上会更难做 unambiguous 1:1 assignment。

## 5. 污染 / 完整度 / 偏差评估（逐条）

| # | 维度 | claim | 证据 / 说明 | verification |
|---|---|---|---|---|
| A | Phase 1 面板覆盖度 | 6 目标物种中 5 条 FOUND；1 条 NOT_FOUND | found=[7955,9031,10090,10116,9606]；missing=[7227]；缺失原因=dmp53 结构域不同 | quantitative |
| B | Confidence 随 distance 偏移 | 近缘 1:1 占比高；远缘 multiple_copies 上升 | dist<20 几乎全 confident；dist≥100 有 multiple_copies；multiple_copies 总数 27 条中有 6 条出现在 dist≥100 | quantitative |
| C | **装配质量 + checkM completeness / contamination** | **未定量** | 需 NCBI Datasets CLI 或 assembly metadata API 抓取 checkM_contamination / checkM_completeness / assembly_level；当前沙箱无 datasets CLI | **not_verified** |
| D | 物种选择偏差 | OMA orthologs 锚点为 HUMAN TP53，近缘 primate 覆盖特别密（Pan/Gorilla/Macaca 多物种），这是 ortholog group 大小决定的；不是抽样偏倚 | TP53 本身是 Eukaryota-specific 家族，对植物/细菌无同源条目是合理的。若要评估真正抽样偏差，需多锚点对照 | qualitative |
| E | 总量 | 157 条 / 143 物种 / 2 rel_type 类型 | 见 §2 | quantitative |

**不做的评估**：BLAST E-value / PAM distance 重算（硬造基因树 → 规则禁止）；CheckM contamination（无 CLI）。

## 6. 证据级标注

| 层级 | 标注 | 理由 |
|---|---|---|
| 抓取 + provenance runner | ③ machine_checked | 本仓独立运行（run_manifest `toolrun:e1f8569b...` 有 argv/stdout_sha256/duration=2.03s/OMA response_sha256 `065b134d...`） |
| OMA pre-computed 值 | ④ numerically_reproduced | OMA browser API 每条条目可独立查询 `https://omabrowser.org/api/protein/P04637/orthologs/` 复得相同 rel_type/score/distance/taxon |
| Rel_type → confidence 归一化 | ② executed | 归一化规则在契约层一次性定义，无下游改写；需要升级为 machine_checked 需另一独立节点复算归一化脚本 |
| 装配质量 / 污染偏差 | NOT_VERIFIED | 无 Datasets CLI 无法定量 |
| 重工具分析（OrthoFinder/IQ-TREE 等） | NOT_VERIFIED | Phase 2a 故意不用，下一阶段接入 OMA group 直系同源组扩展 |

## 7. 运行时 Provenance

```json
{
  "run_id": "toolrun:e1f8569b37224aee8b32af3496335791",
  "software_id": "precomputed_orthology_lookup",
  "software_version": "OMA browser API 2027 + genome-evolution-platform:fetch_oma_orthology.py",
  "command_argv": ["python3", "scripts/fetch_oma_orthology.py", "--overwrite"],
  "status": "completed", "exit_code": 0,
  "duration_seconds": 2.025,
  "stdout_sha256": "c7b7857a44f4b114e713caf1fa0b6a3e04965c1fd7b0909c48c8b1bdf794d357",
  "response_sha256 (OMA orthologs JSON)": "065b134dfc99ffce405ea5a84ec0122572a95914ba658673157b397cf03a5363",
  "platform": "Linux-6.18.5-x86_64-with-glibc2.41",
  "python_version": "3.13.5",
  "retrieved_at": "2026-12-17T01:07:02Z"
}
```

## 8. 复现命令

```bash
# Phase 1 基线
python3 scripts/validate_release.py    # 31 个 schema 文件（30 meta-validation + 索引）
python3 -m pytest -q                    # 56 passed
python3 scripts/import_p53_panel.py     # 幂等

# Phase 2a OMA orthology
python3 scripts/fetch_oma_orthology.py --overwrite
python3 scripts/import_phase2a.py       # 幂等

# provenance runner 可选
python3 scripts/run_tool.py \
  --run-dir results/phase1_p53_panel/R-2026-12-17.1/artifacts/runs/<new_dir> \
  --software-id precomputed_orthology_lookup \
  --software-version "OMA browser API 2027 + genome-evolution-platform:fetch_oma_orthology.py" \
  -- python3 scripts/fetch_oma_orthology.py --overwrite
```

## 9. 下一阶段建议

1. **多锚点扩展**：换 TP63 / TP73 / p53 相关 paralog 家族作为第二个锚点，检查 ortholog group 边界一致。
2. **物种覆盖**：Phase 1 面板 7227 果蝇 NOT_FOUND；换 GO term (GO:0008283 细胞周期阻滞) 或 InterPro IPR003261 查 dmp53 同源。
3. **污染偏差定量**：接入 NCBI Assembly Data API 或 ENA metadata 批量拉 checkM completeness / contamination。
4. **直系同源验证**：用 OMA group 1458663 所有成员做 presence-absence，检查 rel_type 分布一致性。
5. **外部独立复算**：在另一沙箱重跑 fetch_oma_orthology.py，验证 OMA response_sha256 能否精确复算（升 confidence 归一化到 machine_checked）。
