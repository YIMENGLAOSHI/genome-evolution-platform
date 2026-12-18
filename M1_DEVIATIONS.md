# M1 实施偏差记录

依据：`M1_SPEC_contract_freeze.md`（v2 终版，SHA-256 `2722a21f…53ef4e2`）。
本文只记录**偏离 spec 或 spec 与现状不一致**的地方，以及对应处置；未列出的条目按 spec 执行。

## 1. 基线与计数口径

| 项 | spec 写的 | 实际 | 处置 |
|---|---|---|---|
| 基线 commit | `d02294b`（0.2.1） | `bbbd9cd`（PR #1–#4 已合入） | 用户指定用当前 main；分支从 `bbbd9cd` 切出 |
| pytest 基线 | ≥ 56 passed | 66 passed（PR #1 后） | `tests/BASELINE_COUNT = 66`；M1 结束时 75 passed |
| `SCHEMA_VERSIONS.records` | 29，缺 `protein_metadata_observation` | 已是 30 | 只补 `release.schema.json` → 31 条 |
| schema 工件数 | 32（31 schema + 1 索引） | 同左 | 不变 |

## 2. K3 采用方案 B（用户决策）

- **扁平布局**：`results/<phase>/` 下直接放数据文件，不建 `R-2026-12-17.1/` 子目录；
  `release_id` 写入 `results/<phase>/release.json`，`published_at` 为冻结常量 `2026-12-18T00:00:00Z`
  （数据实际抓取时间见各 phase 的 `harvest_manifest.json`；常量保证 `--check` 可重复）。
- **不写 `RELEASE_POINTER.json`**：6 个旧相位目录已在 PR #2 用 `git mv` 迁走，目录不存在，无处写指针；
  `data/live_harvest_2026-12-17` 与 `data/normalized_live_harvest_2026-12-17` 本轮不搬动（测试与脚本硬编码该路径），
  写指针会指向尚不存在的 canonical，故一律留空（`compat.pointer = null`）。
  因此 `release.json.compat.pointer` 与 spec §2.4 的指针文件不落地。
- **`LEGACY_MAP.json` 9 条 = 6 `absorbed_by_move` + 2 `legacy_mirror` + 1 `not_a_release`**。
  用户口述为「3 条 legacy_mirror」；按 spec §2.4，第 9 条 `data/registry_seed` 是账本状态而非发布产物，
  记为 `not_a_release`（canonical 目标为 M2 的 `data/registry/`），未强行归为 legacy_mirror。
- **`migrate_phase_dirs.py` 只有 `--dry-run` / `--verify`，没有 `--write`**：
  M1 不搬动、不删除任何文件；脚本从 `d02294b` git 树复算 legacy digest，并复算 LEGACY_MAP 的 file 级绑定。
- **生成器归属**：`release.json` / `checksums.sha256` / `INDEX.json` / `LEGACY_MAP.json` 由既有
  `scripts/build_results_release.py` 统一生成与 `--check` 校验（单一真相），而不是写在迁移脚本里。
- `compat.canonical_digest` 是「旧目录文件子集按 canonical 路径重算」的摘要，不等于整目录摘要；
  整目录摘要登记在 `results/INDEX.json`，由 `validate_release.py --release <dir>` 校验。

## 3. Pages 暂缓（用户决策）

- 不开启根目录 GitHub Pages：`archives/` 含患者级 zip，公网暴露不可接受。
- 验收项 **A7 = `BLOCKED: archives 处置后开启`**；A8（断网跑 G1）不受影响，已满足。
- 后续若启用，只通过 Actions 部署 `schemas/`，不改 `$id` 前缀。本 PR 不做。

## 4. ruff 拆成 K2a / K2b（用户决策）

- **K2a**：规则集 `["E","F","I","UP","B","SIM"]`（`ignore=[]`），一次性 `--fix` + `format` 清账到 0，
  清账过程记录在 `validation/RUFF_BASELINE.md`。格式化派生的改动因此落在 K2a。
- **K2b**：只新增 `ruff format --check` 门禁（CI + Makefile），无代码改动，可单独 revert。
- 未缩减任何规则；`E402` 仅在「脚本先注入 `sys.path` 再导入本地包」的 7 行上加 `# noqa: E402`。

## 5. 校验实现细节

- **C5 的 bundle 上限**：spec §3.2 要求「每个 per-file version ≤ `genome_evolution_schema`」，但 §1.4 同时规定
  `locus_symbol.schema.json = 2.0.0` 而 bundle 为 `1.0.1`，两者自相矛盾。实现取：
  `locus_symbol` 的上限是其自身 bundle `locus_symbol_schema`（2.0.0），其余文件上限为 `genome_evolution_schema`。
- **C8**：文档尚未引入 `<!-- VERSION:auto -->` 标记前，C8 状态为 `skip`（不伪装通过）；
  K5 落地标记与 `scripts/sync_doc_versions.py` 后转为强制。
- **C7**：`schema_digest` 由 gate 计算并输出；K3 之前没有任何 release 声明 `schema.digest`，C7 记录
  `release_declarations=0` 并通过；K3 之后与各 `release.json.schema.digest` 强制比对。
- **C1 的「31 个」不再写死**：一律用 `records` 与目录的双向集合比较（`grep "== 30"` 为 0）。

## 6. 发布字段的落地顺序

- `release.schema.json` 要求 `schema` / `gates` / `compat` 必填，故 **compat 在 K3 即填**（spec 把它放在 K6）。
- K3 的 `gates[]` 只含 `G1_schema`；**G2/G3 与 `output_sha256` 在 K6 补齐**（schema 只要求 `gate_id`/`passed`/`command`）。
- K4 修改 `evidence_item.schema.json`（新增可选字段）会改变 `schema.digest`，因此 K4 需重新生成 6 份
  `release.json` + `checksums.sha256` + `INDEX.json`；K6 再最终生成一次。

## 7. 验收项状态

| 项 | 状态 |
|---|---|
| A1–A6、A8 | 通过（`schema_gate.py --strict`，C1–C7/C9 pass，C8 skip 至 K5） |
| A7（Pages 31 条 URL） | `BLOCKED: archives 处置后开启` |
| B1–B6 | 通过（含 B5/B6 的故意破坏负例） |
| C1–C6 | 通过（基线 66，实际 75，0 skipped；ruff 与 format 均 0） |
| D1–D7 | 通过（方案 B 口径：6 条 release + checksums + INDEX + LEGACY_MAP；旧数据字节未变） |
| E1–E8（K4）、F1–F5（K6） | 见对应 commit |

## 8. 其他

- K2a 顺手修复 `scripts/fetch_phase2b_multi_anchor.py` 中 `per_label_entries` 引用未定义变量 `orths`
  （运行到该分支会 `NameError`），改为 `label/orths`，语义不变。
- `FILE_MANIFEST.json` / `SHA256SUMS.txt` 在 K3 重生成一次，K6 收口时再生成最终版。

## 9. K4 证据双轨的实现取舍

- schema 除 spec §4.2 的 4 个字段外，**额外**加入 `flag_evidence_ref`（`FLAG_UNBACKED` 检查需要它），
  并把 `verification_flags` 限定为三个已知键（`additionalProperties: false`）。
  `evidence_status` 未写入 schema，但 `additionalProperties: true` 允许其出现。
- spec §4.5 示例与 §4.3/§4.4 规则自相矛盾，fixture 以规则为准：
  - 示例 1 用 `level=computed` + `numerically_reproduced=true`，但 §4.4 要求该 flag 的最小 level 是
    `independently_reproduced`；fixture 04 改为 `level=independently_reproduced`。
  - 示例 1 同时写 `grade_cap=computed` 与 `consumer_level_hint=numerically_reproduced`，
    这会被自身的不变量判为 `HINT_OVER_CAP`；fixture 04 的 `grade_cap` 改为 `independently_reproduced`。
- `FLAG_UNBACKED` 的口径取「任一 flag 为 true 时 `flag_evidence_ref` 必须非空」；
  §4.3 的「每个 flag 出现在 ref 中」与 §4.5 用 run ID 举例冲突，按 §4.5 的可操作性执行。
- `externally_validated` 当前无真实记录；fixture 05 显式标注为假想并用于验证导出必被拒。
- K4 修改 `evidence_item.schema.json` 会改变 `schema.digest`，本 commit 已同步重生成 6 份
  `release.json`、`checksums.sha256`、`INDEX.json` 与全仓清单。

## 10. K6 gates 的 output_sha256 口径

- `output_sha256` 记录的是**门的契约指纹**，不是运行日志哈希（日志含耗时，无法复现）：
  - `G1_schema` = gate JSON（`schema_gate.run_gate` 的规范化结果）；
  - `G2_tests` = 排序后的 pytest 收集节点 + `tests/BASELINE_COUNT`；
  - `G3_static` = ruff 版本 + `pyproject.toml` 里 `[tool.ruff]` / `[tool.ruff.lint]` 配置。
- `G2/G3` 的 `passed=true` 是生成时的声明；真实执行由 CI 的 G2/G3 步骤强制
  （`results-check` 会在同一 PR 里与生成物逐字节比对，声明不实会直接漂移报错）。
- 生成 release 时 `G1` 以 `ignore_release_digest=True` 运行 C7：否则「schema 变了但 release 还没重写」
  会让 C7 先失败，形成无法自举的死锁；生成完成后 CI 的普通 gate 会强制比对。

## 11. §2.2 布局回归（M2-G1，PR 单独提交）

§2 记录的「方案 B：results/ 保持扁平」是 M1 期间的临时决策，与本 spec §2.2 的目标目录不一致。
M2 第一组（发布管线）起按 §2.2 恢复嵌套布局，逐相位推进：

- **phase3_ctdna_panel 已完成**：`results/phase3_ctdna_panel/R-2026-12-17.1/{release.json, run_manifest.json, checksums.sha256, artifacts/}`；
  27 个数据文件以 `git mv` 迁入 `artifacts/`，字节未变（`LEGACY_MAP.content_match=true`）。
- **phase1_p53_panel 已完成（M2-G2）**：`results/phase1_p53_panel/R-2026-12-17.1/{release.json, run_manifest.json,
  checksums.sha256, artifacts/}`；14 个数据文件（含 `runs/` 3 个 run 目录）`git mv` 迁入 `artifacts/`，
  `runs/` 保持相对结构，字节未变（`LEGACY_MAP.entries[0..1].content_match=true`）。
- **phase2a_oma_anchors 已完成（M2-G3）**：8 个数据文件 `git mv` 迁入
  `results/phase2a_oma_anchors/R-2026-12-17.1/artifacts/`，字节未变。
- **phase2b_panel_expansion 已完成（M2-G4）**：11 个数据文件 `git mv` 迁入
  `results/phase2b_panel_expansion/R-2026-12-17.1/artifacts/`，字节未变。
- **phase2c_assembly_quality 已完成（M2-G5）**：10 个数据文件 `git mv` 迁入
  `results/phase2c_assembly_quality/R-2026-12-17.1/artifacts/`，字节未变。
- **phase4_driver_trackability 已完成（M2-G6）**：88 个数据文件 `git mv` 迁入
  `results/phase4_driver_trackability/R-2026-12-17.1/artifacts/`，字节未变；`.gitignore` 的
  `!results/phase4_driver_trackability/**` 例外同步改为 `R-2026-12-17.1/**`，迁移后文件仍被跟踪。
- **6 个相位全部为嵌套布局**：`results/INDEX.json` 的 `releases[].layout` 不再出现 `flat`；
  `LEGACY_MAP` 中 6 条 `absorbed_by_move` 的 `data_root` 均为 `artifacts`（phase1 的 `p53_panel_runs`
  仍以 `relocation=runs/` 落到 `artifacts/runs/`）。phase4 无 legacy 目录，`compat.legacy_paths` 为空。
- **digest 口径**：嵌套相位的 `canonical_digest` 以 `artifacts/` 为根复算（`LEGACY_MAP.entries[].data_root`
  显式声明该后缀），因此与 legacy 目录的 `legacy_digest` 仍逐条相等。
- **§2.4 指针**：不落地独立文件，语义并入 `results/LEGACY_MAP.json`（见 §12）。
- `scripts/migrate_phase_dirs.py` 仍**没有** `--write`：搬迁由 `build_results_release.py` 负责生成物，
  迁移脚本保持只读审计语义。

## 12. §2.4 `RELEASE_POINTER.json` 改为并入 `LEGACY_MAP`（M2-G1b，用户决策）

**偏离**：spec §2.3 M2 与 §2.4 要求在 8 个旧目录各写一个 `RELEASE_POINTER.json`；实际**不写任何指针文件**，
指针语义并入 `results/LEGACY_MAP.json` 的 `entries[].pointer`，并升级 `map_version` 为 `gep_legacy_map_v2`。

- **为什么不能照写**：旧相位目录（6 个 `data/<phase>` 与 `data/p53_panel_runs`）已在 PR #2 用 `git mv` 迁走，
  工作树里没有目录可以承载指针文件；`data/live_harvest_2026-12-17` 与 `data/normalized_live_harvest_2026-12-17`
  虽仍在，但按 §2.3 M5 本轮不切换 tests/scripts 的硬编码路径，写一个指向「尚不存在的 canonical」的指针是自相矛盾的。
  唯一能落地指针的做法是**恢复已删除的 legacy 目录**（复制回旧文件），这与 §2.3 M1「只复制不移动」叠加后
  会造成同一批数据两份实体并存、且旧目录重新进入 `FILE_MANIFEST`，反而扩大漂移面。
- **取舍理由**：指针的唯一消费者是「想知道旧路径现在去哪了」的人/脚本。`LEGACY_MAP` 已经是全仓唯一的
  路径映射真相，且搬运 `migrate_phase_dirs.py --verify` 与 CI 都从它复算；把指针字段挂到同一张表的条目上，
  读者一次查询即得，不需要跨目录扫 8 个文件，也不引入「表里的指针与目录里的指针不一致」这类第二次真相。
  代价是 §2.4 的「8 个目录各有一个文件」这一形式验收项（D3 的文件形态）不成立，此处如实记录为偏离。
- **保留的字段**：`pointer` 对象逐字对齐 §2.4 —— `pointer_version`=`gep_release_pointer_v1`、`legacy_path`、
  `status`=`legacy_mirror`、`canonical`、`release_id`、`phase`、`created_utc`、`legacy_digest`、`canonical_digest`、
  `content_match`、`digest_recipe`、`read_only_after`、`note`；`p53_panel_runs` 按 §2.4 双目标写法额外带
  `canonical_also = results/phase2a_oma_anchors`。
- **覆盖面**：8 条（6 个相位目录 + `p53_panel_runs` + `normalized_live_harvest_2026-12-17`）；
  `data/live_harvest_2026-12-17` 亦在 8 条内（`legacy_mirror`，`canonical` 记 `null` 并注明 M2 后再指）；
  `data/registry_seed` 是账本状态而非发布产物，按 §2.4 不建指针。
- **digest 口径不变**：仍取「相对路径 + 文件 sha256」排序聚合（§2.4 唯一口径），`RELEASE_POINTER.json` 不存在，
  故排除项为空操作；`migrate_phase_dirs.py --dry-run/--verify` 行为与 M1 完全一致（未改一行）。
- **回滚**：删掉 `entries[].pointer` 与 `pointer_semantics`、`map_version` 退回 `v1` 即可，不涉及任何数据文件。
