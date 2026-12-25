---
title: "G4 账本门与写入器（M3 第一、二组）"
author: "TOE-SYLVA"
date: "2026-12-25"
version: "v1.0"
status: DRAFT
keywords:
  - "输入与用法"
  - "违规 code 与判据"
  - "故意注入的违规样本"
  - "写入器：唯一写入口"
---
<!-- VERSION:auto -->
- 平台版本：genome-evolution-platform 0.2.1
- Schema bundle：genome_evolution_schema 1.0.1
- Locus Symbolizer：locus_symbol_schema 2.0.0
<!-- /VERSION:auto -->

# G4 账本门与写入器（M3 第一、二组）

对应 `ARCHITECTURE_cross_species_evidence_infra.md` §5.1 的 G4 行与 §6.1 的 M3 交付物：
把「证据模型」从文档里的约定变成**机器判定**。

- **M3 第一组**：`scripts/ledger_gate.py`，只做同一批 JSONL 内部就能判死的检查。
- **M3 第二组**：`scripts/ledger_append.py`（唯一写入口 + 信封强制 + 行级 hash 链 + SQLite 同源索引）、
  NV 登记册与 `release.json.not_verified` 双向校验、`release.json.gates` 记录 G4。

## 1. 输入与用法

```bash
python scripts/ledger_gate.py --strict            # 默认扫 data/registry/
python scripts/ledger_gate.py --strict --json     # CI 用（机器可读）
python scripts/ledger_gate.py --ledger-dir tests/fixtures/ledger_gate/valid
```

- 集合名 = 文件名（`events.jsonl`、`assertions.jsonl`、`interactions.jsonl`、`observations.jsonl`、`provenance.jsonl`）。
- 退出码：`0` 通过（含空账本的 `skip`）；`1` 有违规；`2` 账本目录不存在。
- **空账本报 `skip` 而不是 `pass`**：不把「没数据」伪装成「已验证」。

## 2. 违规 code 与判据

| code | 判据 | 对应 §2.3 / §5.1 |
|---|---|---|
| `DOWNGRADE_OVERWRITE` | 同 `record_id` 的第二行状态更低（如 `supported → candidate`） | 禁止降级覆写，降级须新增 `supersedes` 记录 |
| `DUPLICATE_RECORD_ID` | 同 `record_id` 内容不同（状态未降） | 追加式：已存在行不得改写 |
| `DUPLICATE_RECORD` | 同一记录被原样重复追加 | 追加式（噪声，不是幂等） |
| `ILLEGAL_TRANSITION` | `supersedes` 链上 `candidate → validated` 这类跳级或回退 | 只允许 `candidate→{supported,uncertain,rejected}`、`supported→{validated,rejected}` |
| `DANGLING_SUPERSEDES` | `supersedes` 指向不存在的记录 | 降级/替换必须可追溯 |
| `PSEUDO_INDEPENDENCE` | `supported+` 的多个 `independence_group` 实际来自同一 `source_uri` | `independence_group` 是数据源指纹，镜像不算两组 |
| `EVENT_EVIDENCE_GATE` | 复用 `models.events.assess_event` 对 `supported+` 事件重放校验 | §2.3 事件必需证据类型 / HGT 独立复核 / 人工构建需文书 |
| `MISSING_PROVENANCE` / `DANGLING_PROVENANCE` | 断言类记录缺 `provenance_ref`，或指向不存在的 provenance | §5.1 G4 provenance 行 |
| `BAD_PROVENANCE` / `REDISTRIBUTION_OVERCLAIM` | provenance 字段不合法；未知许可却声明 `redistribution_allowed=true` | §5.1 G4 / G7 |
| `BAD_JSONL` / `MISSING_RECORD_ID` / `UNKNOWN_EVENT_TYPE` | 结构性错误 | — |

## 3. 故意注入的违规样本

`tests/fixtures/ledger_gate/` 下每个 `invalid_*` 目录只放一个集合文件，测试时把
`valid/provenance.jsonl` 一起拷进去，确保**每个样本只触发它自己那一类**：

| 目录 | 期望 code |
|---|---|
| `invalid_downgrade_overwrite` | `DOWNGRADE_OVERWRITE` |
| `invalid_duplicate_record_id` | `DUPLICATE_RECORD_ID` |
| `invalid_illegal_transition` | `ILLEGAL_TRANSITION` |
| `invalid_pseudo_independence` | `PSEUDO_INDEPENDENCE` |
| `invalid_dangling_provenance` | `DANGLING_PROVENANCE` |

`tests/test_ledger_gate.py` 对这 5 类逐条断言「注入即拦」，并断言合法样本 `codes == {}`。

## 4. 写入器：唯一写入口

```bash
python scripts/ledger_append.py --collection provenance --producer-run-id run:xxx \
    --record-json '{...}'
python scripts/ledger_append.py --verify     # JSONL 链 + SQLite 索引同源
```

- **强制信封**：`record_id` / `record_type` / `schema_version` / `provenance_ref` /
  `producer_run_id` / `created_utc` 缺一即拒（`provenance` 集合自身不需要 `provenance_ref`，
  它是信任链的根）；`record_type` 必须等于集合名。
- **追加式**：同 `record_id` 内容相同 → `unchanged`（幂等）；内容不同 → 拒收，不做改写。
- **行级 hash 链**：`chain_sha256` = 载荷（去掉 `chain_sha256`/`prev_sha256` 后）的规范化 sha256；
  `prev_sha256` = 上一行的 `chain_sha256`，首行为空串。改写中间行触发 `BAD_CHAIN`，删除首行触发
  `BROKEN_CHAIN`。
- **同源索引**：同一份记录同时写 `data/registry/<collection>.jsonl`（权威、入库）与
  `data/registry/registry.sqlite`（查询索引、`.gitignore` 忽略）。`--verify` 比对两者逐条一致。

## 5. NV 登记册与 release 双向校验

- 登记册：`data/registry/not_verified.jsonl`，每条 `{id, statement, reason, owner}` +
  信封字段；只能经写入器追加。
- 双向：`release.json.not_verified[].id` 必须在登记册中（否则 `NV_UNREGISTERED`）；
  登记册中的 id 必须至少被一个 release 引用（否则 `NV_UNREFERENCED`）。
- `release.json.not_verified` 的正文由生成器从登记册取，不手写副本；`validate_release.py`
  在单 release 校验时也会核对 id 是否在册。

## 6. G4 进入 `release.json.gates`

生成器为每份 `release.json` 增加 `G4_ledger` 条目（command + `output_sha256`），
`validate_release.py` 要求 `G1_schema`/`G2_tests`/`G3_static`/`G4_ledger` 四项全部 `passed=true`。

生成阶段调用门禁时 `check_nv=False`：此时 `release.json` 正在被重写，若同时校验 NV 引用会自锁
（与 M1 的 C7 同一类问题）。跨文件引用由 CI 的独立 G4 步骤强制。

## 7. schema 路由（M3 第三组）

写入器在信封检查通过后，按集合做**整车记录校验**：

| 集合 (`record_type`) | schema |
|---|---|
| `events` | `evolutionary_event.schema.json` |
| `assertions` | `phenotype_association.schema.json` |
| `interactions` | `interaction_assertion.schema.json` |
| `provenance` | `provenance.schema.json` |
| `not_verified` | 无 schema（登记册，字段由本门 `NV_REQUIRED_KEYS` 校验） |

未知集合直接拒收（`no schema route`）；校验对象是去掉链字段后的载荷，报错带 `schema routing:` 前缀与
`schema/字段路径`。这样「字段在场」与「字段合法」由同一道关卡住。

## 8. G4 与 G6 联动（M3 第三组）

- `ledger_gate.fingerprint(result)` 是唯一指纹函数：生成器写入 `release.json.gates[G4_ledger].output_sha256`，
  `validate_release.py` 复算后逐字比对。
- `--verify-only` 现在会重跑账本门（`check_nv=False`，与生成阶段同参），指纹不符报
  `G4 指纹漂移：声明 … 复算 …`；缺 `G4_ledger` 条目报 `gates 缺少 G4_ledger 条目`。

## 9. 产物级 provenance 关联（M3 第四组第一步）

- `run_manifest.json.artifacts[]` 逐条给出 `path` / `sha256` / `provenance_ref`，与 `files[]` 一一对应；
  `provenance_summary` 记录 `linked` / `total` / `unresolved`。
- 关联规则在 `build_results_release.py::ARTIFACT_PROVENANCE`：每个相位一个默认来源 + 文件名覆盖；
  派生产物（汇总 / 矩阵 / 差异）继承**更严格**的上游来源。
- `validate_release.provenance_link_errors()` 只校验关联，**不做许可判定**：
  缺引用报 `MISSING_PROVENANCE_REF`，指向不存在记录报 `DANGLING_PROVENANCE`，
  `artifacts[]` 与 `files[]` 不一致直接失败。
- 当前：6 个 release、158 个产物 **100% 关联**（14+8+11+10+27+88），`unresolved` 全为空。
- 生成顺序修正：manifest 先落盘再算 `dir_digest`，否则单次生成会读到旧 manifest 造成 INDEX 漂移。

## 10. G7 数据与许可门（M3 第四组第二步）

- 矩阵：`schemas/license_matrix.json`（`license × access_class × use_scope`），单一真相；
  `data_policy_gate.py` 只读矩阵，不改写数据。
- **default deny**：许可或访问级别未命中规则 → 三个 scope 全 false；`controlled` 连 `in_repo_research` 都拒绝。
- **OMA**：`OMA-research-use` 仅 `in_repo_research` 可用；release 若声明 `release_scope: public`，
  其 OMA 产物判 `PRODUCT_LICENSE_BLOCKED`。
- **`release_scope`**：6 个 release 全部为 `in_repo_only`（仓库 public ≠ 数据可再分发）。
- **`redistribution_allowed` 为派生值**：由矩阵按 `redistribution` scope 复算；
  声明与矩阵不符时判 `REDISTRIBUTION_OVERCLAIM`（已从 G4 的记录级迁到本门的产物级）。
- 判定码：`PRODUCT_LICENSE_BLOCKED` / `MISSING_PROVENANCE_REF` / `FORBIDDEN_KEY` /
  `UNKNOWN_LICENSE` / `NONCOMMERCIAL_ONLY_VIOLATION` / `REDISTRIBUTION_OVERCLAIM` /
  `MISSING_RELEASE_SCOPE`。
- G7 指纹写入 `release.json.gates[G7_data_policy]`，`validate_release --verify-only` 复算比对；
  生成时显式传 `release_scope`，避免与磁盘旧值自锁（同 G4 的 `check_nv=False`）。

## 11. G5 复算门（M3 第五组）

- 每个相位必须显式归类，**不留空当通过**：未归类 → `UNCLASSIFIED_PHASE`；归类表里有、磁盘上没有 →
  `UNKNOWN_PHASE`；`not_recomputable` 缺原因 → `MISSING_REASON`。
- 可复算相位执行独立实现脚本并读 `recompute_diff.json`：`differences != 0` 或退出码非 0 →
  `RECOMPUTE_MISMATCH`，门直接 fail。
- 当前状态：

| 相位 | 分类 | 说明 |
|---|---|---|
| phase4_driver_trackability | `recomputable` | `recompute_trackability.py --check`，diffs=0 |
| phase1_p53_panel | `not_recomputable` | 复算等价于重抓 live API，结果随上游快照变化 |
| phase2a_oma_anchors | `not_recomputable` | OMA 快照汇总无独立实现 |
| phase2b_panel_expansion | `not_recomputable` | 同上（多锚点扩展） |
| phase2c_assembly_quality | `not_recomputable` | 质量阈值判定未抽出独立实现 |
| phase3_ctdna_panel | `not_recomputable` | `trackability_assessment.json` 单次生成，待补第二套实现 |

- G5 指纹写入 `release.json.gates[G5_recompute]`，`validate_release --verify-only` 复算比对。

## 12. G6 接口门与编号映射（M4）

**编号映射**：架构 §5 的门表把「接口门」记为 **G5**、「数据与许可门」记为 **G7**；
本仓 G5 已用于**复算门**（§11），故接口门改为 **`G6_interface`**
（架构的 G6「发布门」由 `validate_release.py` 承担，从未占用 `gate_id`）。
即：`G1_schema / G2_tests / G3_static / G4_ledger / G5_recompute / G6_interface / G7_data_policy`。

### 12.1 五文件（`exports/ctdna_contract_v1/`）

| 文件 | 记录数 | 说明 |
|---|---|---|
| `contract.json` | 1 | 契约版本、三版本号、`field_policy`、禁用键、结构指纹 |
| `locus_context.jsonl` | 0 | 坐标由 consumer 传入，GEP 不产生；`status=empty_pending_consumer_input` |
| `evidence_projection.csv` | 0 | 仅表头 `id,statement,level,anchor,scope,forbids`；账本尚无 events |
| `prior_bundle.json` | 82 | 来自 phase4 可追踪性，每条带 `strength.method` 与 `not_valid_for` |
| `manifest.json` | 1 | 逐文件 sha256 / records / `generated_run_id`（确定性常量） |

字段名、类型、顺序由 `scripts/export_contract_v1.py` 的常量定义，门按同一份 `contract.json` 校验，
**不临时加字段**。

### 12.2 版本策略

| 版本 | 载体 | 变更规则 |
|---|---|---|
| `pkg_version` | `pyproject.toml` | SemVer |
| `schema_version` | `schemas/SCHEMA_VERSIONS.json` | 主/次/patch 语义 |
| `release_id` | `results/release.json` | `R-YYYY-MM-DD.N`，单调不复用 |
| `contract_version` | `contract.json` | **只随五文件结构性变化升**；纯数据刷新不升 |

`contract.json` 同时记录前三者，任一与来源不符 → `VERSION_MISMATCH`；
结构指纹（字段集合 + 类型 + 列名 + `field_policy` + 文件清单）登记在
`scripts/contract_registry.json`，与登记值不符 → `CONTRACT_VERSION_STALE`（结构变了没升版本）。

### 12.3 判定码

`MISSING_FIELD` / `EXTRA_FIELD` / `TYPE_MISMATCH` / `FORBIDDEN_FIELD` / `FINGERPRINT_DRIFT` /
`CONTRACT_VERSION_STALE` / `VERSION_MISMATCH` / `MANIFEST_MISMATCH` / `PRIOR_INCOMPLETE` / `GRADE_OVER_CAP`。

接口门以退出码判定，`--json` 输出 `records`（各文件记录数）与 `counts`。

## 13. 仍未做（留给后续小组）

- 跨文件的总链（每个集合各自一条链，集合之间的先后不设全局顺序）。
- 逐产物的许可变更留痕（目前按 provenance 记录的快照判定，不追踪上游许可更新）。
