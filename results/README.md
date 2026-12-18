# results/ — 已提交的研究产物

本目录存放 **Phase 1–3** 的实算产物（抓取结果、归一化表、presence-absence 矩阵、装配质量过滤等），
按 phase 分目录，每个目录带 `run_manifest.json`（文件清单 + SHA-256 + 来源文档 + 生产脚本）。
顶层 `release.json` 汇总所有 phase 的清单哈希与总量。

| 目录 | 内容 | 文档 |
|---|---|---|
| `phase1_p53_panel/` | p53 家族 live metadata 面板 + provenance runs | `docs/14_PHASE1_LIVE_P53_PANEL.md` |
| `phase2a_oma_anchors/` | OMA 三锚点同源面板 | `docs/15_PHASE2A_OMA_ORTHOLOGY_PANEL.md` |
| `phase2b_panel_expansion/` | 多锚点面板扩展 | `docs/16_PHASE2B_MULTI_ANCHOR_PANEL.md` |
| `phase2c_assembly_quality/` | 装配质量过滤 | `docs/17_PHASE2C_ASSEMBLY_QUALITY.md` |
| `phase3_ctdna_panel/` | ctDNA 11 基因跨物种可追踪性 | `docs/18_PHASE3_ctDNA_PANEL.md` |

## 重建与校验

```bash
make results          # 重建全部 run_manifest.json + release.json（确定性，无时间戳）
make results-check    # 只校验：清单与磁盘任何漂移都会退出码 1
```

- 清单**不含时间戳**，同一份数据重复运行得到逐字节相同的 manifest，因此可用于 CI 漂移检测。
- 重新抓取上游数据（OMA/NCBI/UniProt）需要网络，命令见各 phase 文档；本目录只保证
  「已提交的数据 + 清单」可复算、可核对。
- 数据许可：OMA 抓取数据按 `NOTICE` 仅限本仓研究使用，不得再分发；
  患者级/受控数据一律不入库（参见 `ctdna-modeling` 的 `DATA_POLICY.md`）。

## 与原 `data/` 路径的关系

Phase 结果原先放在 `data/<name>_2026-12-17*`，2026-12-18 以 `git mv` 迁到本目录，
文件内容与哈希未变。旧路径 → 新路径的映射见 `data/README.md`。
