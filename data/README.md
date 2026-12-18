# Data storage rules

`raw/` stores immutable source files and manifests; `normalized/` stores schema-versioned transformations; `registry/` stores append-only JSONL identity/event/assertion ledgers. Never check controlled human data into this repository. Examples ending in `.synthetic` are fabricated fixtures only.

## 目录调整（2026-12-18）：Phase 结果已提升到 `results/`

Phase 1–3 的抓取/分析产物已从 `data/` **移动**（`git mv`，内容与哈希未变）到 `results/<phase>/`，
每个目录带 `run_manifest.json`，汇总见 `results/release.json`。原路径不再存在，
下表是兼容映射（脚本默认参数与文档已同步更新）：

| 旧路径（2026-12-17） | 新路径 |
|---|---|
| `data/p53_panel_2026-12-17/` | `results/phase1_p53_panel/R-2026-12-17.1/artifacts/` |
| `data/p53_panel_runs/` | `results/phase1_p53_panel/R-2026-12-17.1/artifacts/runs/` |
| `data/p53_panel_2026-12-17_phase2a/` | `results/phase2a_oma_anchors/R-2026-12-17.1/artifacts/` |
| `data/p53_panel_2026-12-17_phase2b/` | `results/phase2b_panel_expansion/R-2026-12-17.1/artifacts/` |
| `data/assembly_quality_2026-12-17/` | `results/phase2c_assembly_quality/R-2026-12-17.1/artifacts/` |
| `data/ctdna_gene_panel_2026-12-17_phase3/` | `results/phase3_ctdna_panel/R-2026-12-17.1/artifacts/` |

仍留在 `data/` 的是**输入/种子**而非 phase 结果：
`live_harvest_2026-12-17/`、`normalized_live_harvest_2026-12-17/`、`registry_seed/`。
重新抓取上游数据（OMA / NCBI / UniProt）需要网络与 API 访问，命令见 `docs/14`–`docs/18`；
`make results` 只重建清单并校验哈希，不访问网络。
