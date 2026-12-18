# results/ — 已提交的研究产物

本目录存放 **Phase 1–4** 的实算产物（抓取结果、归一化表、presence-absence 矩阵、装配质量过滤等），
按 phase 分目录（**扁平布局**：数据文件直接在 phase 目录下，不建 `R-<日期>.<序号>/` 子目录）。
每个 phase 目录带四类清单文件：

| 文件 | 作用 |
|---|---|
| `run_manifest.json` | 文件清单 + SHA-256 + 来源文档 + 生产脚本 |
| `release.json` | 发布描述：`release_id`、数据日、schema 绑定与 digest、gates、compat |
| `checksums.sha256` | 目录内除自身外全部文件的 sha256（`sha256sum` 格式） |
| 顶层 `release.json` / `INDEX.json` / `LEGACY_MAP.json` | 汇总、release 状态表、旧路径映射 |

| 目录 | 内容 | 文档 |
|---|---|---|
| `phase1_p53_panel/` | p53 家族 live metadata 面板 + provenance runs | `docs/14_PHASE1_LIVE_P53_PANEL.md` |
| `phase2a_oma_anchors/` | OMA 三锚点同源面板 | `docs/15_PHASE2A_OMA_ORTHOLOGY_PANEL.md` |
| `phase2b_panel_expansion/` | 多锚点面板扩展 | `docs/16_PHASE2B_MULTI_ANCHOR_PANEL.md` |
| `phase2c_assembly_quality/` | 装配质量过滤 | `docs/17_PHASE2C_ASSEMBLY_QUALITY.md` |
| `phase3_ctdna_panel/` | ctDNA 11 基因跨物种可追踪性 | `docs/18_PHASE3_ctDNA_PANEL.md` |
| `phase4_driver_trackability/` | ~100 驱动基因跨物种可追踪性 | `docs/19_PHASE4_DRIVER_PANEL.md` |

## 重建与校验

```bash
make results                              # 重建 run_manifest/release/checksums/INDEX/LEGACY_MAP（确定性）
make results-check                        # 只校验：任何漂移都会退出码 1
python scripts/migrate_phase_dirs.py      # 只读：从 d02294b 树复算旧目录 digest
python scripts/migrate_phase_dirs.py --verify   # 只读：复算 LEGACY_MAP 的 file 级绑定
python scripts/validate_release.py --release results/phase3_ctdna_panel --verify-only
```

- 所有生成物**不含运行时间戳**（`published_at` 为 M1 冻结常量），同一份数据重复运行得到逐字节相同的结果，
  因此可用于 CI 漂移检测。
- 重新抓取上游数据（OMA/NCBI/UniProt）需要网络，命令见各 phase 文档；本目录只保证
  「已提交的数据 + 清单」可复算、可核对。
- 数据许可：OMA 抓取数据按 `NOTICE` 仅限本仓研究使用，不得再分发；
  患者级/受控数据一律不入库（参见 `ctdna-modeling` 的 `DATA_POLICY.md`）。

## 与原 `data/` 路径的关系

Phase 结果原先放在 `data/<name>_2026-12-17*`，2026-12-18 以 `git mv` 迁到本目录，文件内容与哈希未变
（逐字节由 `results/LEGACY_MAP.json` 的 file 级 sha256 与 `scripts/migrate_phase_dirs.py --dry-run` 复核）。
6 条 `absorbed_by_move` + 2 条 `legacy_mirror` + 1 条 `not_a_release` 共 9 条映射全部登记在
`results/LEGACY_MAP.json`；`data/live_harvest_2026-12-17`、`data/normalized_live_harvest_2026-12-17`
本轮**不搬动**（测试与脚本硬编码该路径），`data/registry_seed` 是账本状态而非发布产物。

M1 的布局与 spec 差异、Pages 暂缓等决策见仓库根目录 `M1_DEVIATIONS.md`。
