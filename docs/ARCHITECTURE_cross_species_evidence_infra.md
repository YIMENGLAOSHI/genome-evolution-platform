# 跨物种证据基础设施 — 架构设计

**版本**：v1 草案（仅架构，不含实现）

**日期**：2026-12-18

**事实基线（只读快照）**

- `yimeng2026/genome-evolution-platform` @ `d02294b`（version 0.2.1）
- `yimeng2026/ctdna-modeling` @ `4497c2a`

**范围**：只读两个公开仓的 README / docs / schemas / src 后给出目标架构、边界、接口契约、发布规范、质量门与路线。

**不在范围**：改仓库、写实现代码、建 issue、跑上游重计算。

---

## 0. 事实基线：现状与已发现的漂移

先把「已经有的」和「文档声称有的」分开，后面的架构只建立在可核实的现状上。

### 0.1 已核实的能力

| 项 | 现状 | 证据位置 |
|---|---|---|
| 身份模型 | taxon + assembly accession + source namespace + source gene ID 确定性生成 gene instance ID；gene/transcript/protein 分实体 | `src/genome_evolution/ids.py`、`registry/identity.py`、`docs/01_DATA_MODEL.md` |
| 存储 | 追加式 JSONL（`record_id` 幂等 + 内容哈希冲突即抛错）与 SQLite WAL（同语义） | `registry/store.py`、`registry/sqlite_store.py` |
| 断言账本 | 事件/表型/互作/同源分集合追加，写入前过证据门槛 | `registry/ledger.py`、`models/events.py`、`models/phenotype.py` |
| 证据策略 | 5 级量表 + 强制 `independence_group` + provenance 的 license/access_class 门（未知即 `redistribution_allowed=false`） | `src/genome_evolution/evidence.py` |
| 事件本体 | 17 类事件，每类有必需证据类型集合；`supported/validated` 需 ≥2 个独立证据组 | `models/events.py` |
| Schema | 30 个 `.schema.json`（Draft 2020-12）+ `SCHEMA_VERSIONS.json`，共 31 个 schema 工件；报告口径 30/30 通过 meta-validation | `schemas/`、`validation/VALIDATION_REPORT.md` |
| 测试 | 56 个 `def test_`；报告口径 56 passed | `tests/` |
| 只读桥接 | `add_locus_context()` 给变异记录补 v2 上下文，缺失值保持 unknown | `integration/ctdna_modeling/ctdna_bridge.py` |
| 实测面板 | 11 个 ctDNA 常用基因的跨物种可追踪性：9 TRACKABLE / 2（KRAS、BRAF）OMA_NO_GROUP；8 物种 presence-absence 矩阵 | `docs/18_PHASE3_ctDNA_PANEL.md` |
| 元数据 pilot | 59 条记录入 SQLite（taxonomy 24 / assembly 10 / UniProt 20 / NCBI Gene 5） | `docs/19_LIVE_DATA_HARVEST_2026-12-17.md` |

### 0.2 已发现的漂移与缺口（本架构要修的正是这些）

| 编号 | 现象 | 后果 | 归属章节 |
|---|---|---|---|
| D1 | 只有 **7/30** 个 schema 带 `$id` | 无法按 `$id` 做 record→schema 路由，校验只能靠文件名硬编码 | §2.2 / §5 G1 |
| D2 | `SCHEMA_VERSIONS.json` 的 `records` 列 **29** 条，目录里 **30** 个（缺 `protein_metadata_observation`） | schema 清单与文件系统不同步，发布清单会漏项 | §4.4 / §5 G1 |
| D3 | `docs/00_SCHEMA_V1.md` 写「平台 0.2.0 / Schema 1.0.0」，而 `pyproject.toml` 是 0.2.1、`SCHEMA_VERSIONS.json` 是 1.0.1 | 三处版本号互不一致，release 无法自证 | §4.1 |
| D4 | `tests/test_schema_validation.py` 顶部 `pytest.importorskip("jsonschema")`，且硬编码 `assert len(schemas) == 30` | 未装 `validation` extra 时**整个模块静默跳过**（本沙箱实测 56 defined / 53 collected）；新增 schema 即失败 | §5 G2 |
| D5 | 仓库无 CI 配置（无 `.github/`）、无 ruff 配置 | 质量门只存在于 Makefile 与人工纪律中 | §5 |
| D6 | `results/` 只有 `synthetic_demo/`；真实相位产物散在 `data/<date>_phaseN/` | 没有 `results/<phase>/` 与 `run_manifest`/`release.json`，产物不可引用、不可校验 | §4.2 |
| D7 | `Makefile` 的 `validate` 只跑 `validate_release.py` + `validate_catalogs.py`，不含 pytest、ruff、ledger 检查 | 「validate 通过」的含义过窄，容易被误当作发布就绪 | §5 |
| D8 | benchmark 目前是 `config/benchmark_panels.csv`（8 类问题）+ 文档里的手工评估，没有可执行评测器 | 「benchmark」还不是一件产品，无法回归 | §2.4 |
| D9 | GEP 的 5 级量表（`source_reported…externally_validated`）与 ctdna 的 5 级量表（`generated…externally_validated`）**同名不同义** | 直接对接会把 `machine_checked` 误读成 `independently_reproduced` | §3.5 |
| D10 | ctdna 仓没有任何 JSON Schema，契约以 CSV 台账（6 列 / 9 列）+ `run_manifest` 承载 | 接口必须由 GEP 侧定义并 pin，consumer 侧只做列级断言 | §3.2 |

---

## 1. 定位与红线

**一句话定位**：GEP 是「跨物种基因身份 + 演化事件证据」的**账本与发布基础设施**，输出的是带证据等级的**可引用断言与上下文**；它不是分析平台，也不是任何临床结论的产出方。

### 1.1 三件套各回答一个问题

| 组件 | 唯一回答的问题 | 绝不回答 |
|---|---|---|
| registry | 这个对象**是什么**、由谁在哪个 release 里说的、坐标绑在哪个组装上 | 它是否真实存在、是否有功能 |
| ledger | 这个**主张**目前有多少独立证据、到什么等级、有哪些替代解释 | 它是否重要、是否有临床意义 |
| benchmark | 方法在这个面板上的**表现**如何、和基线比差多少 | 任何生物学事实 |

### 1.2 四条红线（写进 review checklist，不靠自觉）

1. **不碰患者级数据**：GEP 目录树里不出现逐变异/逐观测计数、原始 reads、采样日、任何可回溯个体的字段。参考 ctdna 的 `DATA_POLICY.md` 与 `scripts/check_data_policy.py` 的做法，GEP 需要一份同构但更窄的策略。
2. **不复制 ctdna 的原始分片**：只消费聚合结论。GEP README 已声明「不复制 `results/phase3` 原始分片」，这条要在接口层机器化（§3.6）。
3. **不做变异调用与临床建模**：GEP 不引入 variant caller、不引入 Stan/PyMC、不做疗效/剂量/终点。出现这类需求 → 属于 ctdna，直接拒绝或移交。
4. **候选不可自动升级**：任何 `candidate` 只能在证据门槛满足后由显式动作升级；benchmark 分数、provider 共识、下游引用次数都不是升级依据。

### 1.3 与 ctdna 的职责分工（所有权矩阵）

| 能力 | GEP | ctdna | 说明 |
|---|---|---|---|
| 跨物种身份、组装作用域 ID | 拥有 | 消费 | 只读 |
| 同源/家族断言 | 拥有（带 provider+release+method） | 消费为注释/先验 | 不得转为临床因果 |
| 演化事件状态机 | 拥有 | 不消费 | 与 ctDNA 无关 |
| locus 序列/技术上下文 | 拥有（symbolizer） | 消费 | 只补上下文 |
| 技术错误率/噪声模型 | **不拥有** | 拥有 | GEP 不产出 per-locus 错误率 |
| 变异调用、过滤、拷贝数、克隆分型 | **不拥有** | 拥有 | 不进 GEP |
| CHIP/克隆性/染色质状态 | **不拥有** | 拥有（样本-时间作用域） | 不是永久 locus 属性 |
| 临床声明、患者数据、预注册 | **不拥有** | 拥有 | GEP 无临床 claim_scope |

---

## 2. registry / ledger / benchmark 三件套

### 2.1 分层与依赖方向

```
provider --> adapter --> {registry, ledger} --> evidence policy --> release --> interface --> consumer
                             ^                      |
                             |                      v
                         benchmark ----------> scorecards（不回流为断言证据）
```

硬规则：**依赖只能向右/向下**。registry 不知道 ledger；ledger 不知道 benchmark；benchmark 只读 ledger 与 registry；release 只读前三者；interface 只读 release。反向 import 一律视为架构违规（可在 CI 用 import 图检查强制）。

### 2.2 REGISTRY：身份层

**边界**：只存「实体」与「provider 记录快照」。一个对象进 registry 的条件是它**可以被身份规则唯一定位**；无法定位的东西只能进 adapter 的原始落盘目录，不能进 registry。

**记录类型（集合名即 storage collection）**

| 集合 | 主键构成 | 关键字段 | 备注 |
|---|---|---|---|
| `taxa` | `ncbi:taxid` / `gtdb:…` / `ictv:…` | `taxon_id`、`namespace`、`rank`、`parent`、`merged_into` | 命名空间不互换；merged ID 保留为历史记录 |
| `assemblies` | accession + version | `assembly_accession`、`assembly_name`、`level`、`taxon_id` | 缺 accession/version 直接拒收 |
| `sequence_records` | assembly + sequence accession | `sequence_id`、`molecule_type` | 染色体/质粒/细胞器/病毒片段分开 |
| `organism_samples` | 本地样本 ID（非患者） | `sample_id`、`taxon_id`、`strain` | 只做物种级/株级 |
| `genes` | `gene_instance_id(taxon, assembly, namespace, provider_gene_id)` | `symbol`（非唯一）、`coords`（1-based closed） | symbol 永远不是 ID |
| `transcripts` / `proteins` | 各自 ID 规则 | `gene_instance_id` 外键 | 三者不合并 |
| `gene_families` | `gene_family_id(provider, release, family_id)` | `members[]`（必须是已注册 gene instance） | 现有实现已有该约束 |
| `record_snapshots` | `provenance.record_id` | provider 原始记录 + `content_sha256` | UniProt/Gene metadata 这类「provider 说了什么」的快照 |

**现状对齐**：现有实现只落 `genes`、`gene_families`（registry）与 `events`、`assertions`、`interactions`、`provenance`（ledger）六个集合；上表其余集合是目标命名，属增量，不推翻现有数据。

**不变量（必须由代码强制，不能只写文档）**

1. `record_id` 必填；同 ID 不同内容 → 立即失败（已有）。
2. 每条记录必须带 `record_type`、`schema_version`、`provenance_ref`、`created_utc`、`producer_run_id`（当前只有 `record_id`，属**兼容性新增**）。
3. 坐标必须同行携带 assembly accession + annotation release；liftover 产生**新记录**，不覆盖。
4. `symbol` 不参与任何 join、去重、合并。
5. 缺失值写 `unknown`/`null`，禁止默认成 `false`/`non_repeat`/`high_map`。

**存储**：JSONL 为权威（可 diff、可 review），SQLite 为查询索引与幂等导入后端；二者由同一写入口产生，禁止只写 SQLite。

### 2.3 LEDGER：断言层

**边界**：只存「关于 registry 对象的、有真值状态的主张」。判据是三条全中：① 有 `subject/predicate/object`；② 可能被反证；③ 需要证据等级。

**记录类型**

| 集合 | 断言 | 状态字段 | 证据门槛（要点） |
|---|---|---|---|
| `orthology_assertions` | A 与 B 同源/旁系同源 | `provider_asserted` / `computed` | 必须带 method + software version + release；冲突保留多条 |
| `taxon_mapping_assertions` | 两个 taxonomy 命名空间的对应 | `relation` | 不做无类型身份坍缩 |
| `events` | 17 类演化事件 | `candidate/supported/validated/rejected/uncertain` | 按事件类型必需证据（现 `REQUIRED_BY_EVENT`）；`supported+` 需 ≥2 个 `independence_group`；HGT 需 `independent_review`；人工构建/编辑需 `direct_documentary_provenance` |
| `phenotype_associations` | 基因-表型关联/因果 | `association` / `causal` | 因果需扰动/救援/分离/干预证据；必须带物种/组织/细胞/发育/环境上下文 |
| `interaction_assertions` | 物理/遗传互作、调控 | predicate 受限集合 | 物理互作需直接实验；遗传互作需上位性证据 |
| `regulatory_assertions` | 调控关系 | 同上 | — |
| `observations` | 拷贝数/表达/演化速率/结构域**测量值** | 无真值状态，只有等级 | 必须带 sample+time 或 run 作用域；拷贝数/克隆性**不得**写入 locus 永久属性 |

**状态机（唯一合法升级路径）**

```
candidate --(必需证据类型齐 + >=2 独立证据组)--> supported
          --(独立方法复算 或 实验/外部验证)----> validated
          --(反证)---------------------------> rejected
          --(证据无法区分替代解释)------------> uncertain
```

规则：
- 只允许 `candidate → supported/uncertain/rejected`，`supported → validated/rejected`；**禁止降级覆写**，降级通过新增 `supersedes` 记录表达。
- `independence_group` 是「原始数据来源」的指纹，不是「数据库」的名字。同一数据集的镜像不得算两组。
- 每条断言必须能回答「哪些替代解释被排除」（`alternative_explanations` + 排除依据）。

### 2.4 BENCHMARK：评测层

**当前状态（D8）**：只有 `config/benchmark_panels.csv` 的 8 类问题声明和 `docs/18` 里一次手工可追踪性评估。没有评测器、没有真值集版本、没有基线，因此**无法回归**。

**目标结构（三件独立的东西）**

| 部分 | 内容 | 变更规则 |
|---|---|---|
| `panels/` | 问题定义：评估对象、候选方法、真值来源、指标、切分规则、caveat | 版本化；切分规则改动必须整版替换 |
| `truth/` | 真值集（curated / simulated / provider-disagreement） | 只增不改；每个真值条目带 `origin` 与 `license` |
| `evaluators/` | 评测器：吃 panel + 方法输出 → `scorecard.json` | 评测器版本必须写进 scorecard |

**防泄漏与防自证（三条硬规则）**

1. 真值集不得由「被评测的 ledger 断言」反推；真值来源必须是外部 curated 集、独立软件输出或模拟。
2. 训练/评估切分不得落在同一基因家族内（现有 catalog 已写 caveat，需机器化）。
3. scorecard 可以进 ledger 作为 `evidence_type=benchmark_performance` 的**辅助**证据，但**永不**参与事件状态升级；`events` 的升级只看生物学证据类型。

**指标最小集**：precision / recall / F1（对 curated 集）、provider disagreement rate（对多 provider）、对抽样的敏感性（taxon sampling / assembly quality 分层报告）、以及**拒答率**（`unknown`/`uncertain` 占比，防止靠猜提分）。

### 2.5 边界歧义裁决表

| 容易放错的東西 | 应放 | 理由 |
|---|---|---|
| orthology 断言 | ledger | 它是带 method/release 的可反证主张，不是身份 |
| gene family 成员表 | registry | provider 定义的集合归属，作为家族实体的一部分 |
| 「该基因在 N 个物种可追踪」 | benchmark | 是对方法覆盖度的评测结论，不是生物学断言 |
| protein metadata 快照 | registry | provider 说「这个蛋白是这样」，不是我们的主张 |
| 拷贝数观测 | ledger（observation） | 样本-时间作用域的测量 |
| 系统发育树文件 | ledger 附件 + `phylogeny` 记录 | 树是结果产物，需带方法/参数；不是身份 |
| 事件证据条目 | ledger（与事件同记录或引用） | 证据必须可被单独定位与独立性分组 |

### 2.6 现有代码到目标边界的映射（最小改动路径）

| 目标 | 现有模块 | 需要新增的最小能力 |
|---|---|---|
| registry | `ids.py`、`registry/identity.py`、`registry/store.py`、`registry/sqlite_store.py`、`ingestion/normalize.py` | `record_type`/`schema_version`/`provenance_ref` 必填；schema 路由表 |
| ledger | `registry/ledger.py`、`models/events.py`、`models/orthology.py`、`models/phenotype.py`、`evidence.py`、`graph.py` | 状态机迁移表（含 supersedes）；`observations` 集合；门禁脚本 |
| benchmark | **缺失**（仅 `config/benchmark_panels.csv`） | 新包 `benchmark/`：panel loader、evaluator、scorecard writer |
| release | `scripts/make_file_manifest.py`、`scripts/validate_release.py` | `results/<phase>/<release_id>/` 写入器、`release.json` 生成/校验 |
| interface | `integration/ctdna_modeling/`、`symbolizer.py` | contract 文件、字段白名单校验、pin 校验 |
| CI | **缺失** | `.github/workflows/ci.yml` + `scripts/ledger_gate.py` |

---

## 3. 与 ctdna-modeling 的接口

### 3.1 拓扑：发布-订阅，不是共享库

```
GEP release bundle（不可变，逐文件 sha256）
        │  pin: release_id + contract_version + bundle_sha256
        ▼
ctdna-modeling（只读 consumer）
        │  自己写自己的台账（6 列 CSV），引用 GEP 的 anchor
        ▼
ctdna 的 results/phaseN/（不回写 GEP）
```

**为什么不是共享库**：ctdna 的分析链有严格的版本冻结习惯（`run_manifest` 记录 `code_commit_at_launch` 与 code_hashes，`--verify-only` 校验哈希漂移）。把 GEP 做成 pip 依赖会让「ctdna 的复现」依赖「GEP 的当前 HEAD」，破坏其冻结语义。因此：**GEP 以 release bundle 形式发布，consumer 以 pin 的形式引用**。

**接口三通道**

| 通道 | 方向 | 内容 | 消费方式 |
|---|---|---|---|
| `locus_context` | GEP → ctdna | 组装作用域 locus 的序列/技术上下文 | 逐变异补列 |
| `evidence_projection` | GEP → ctdna | 6 列台账投影（`id,statement,level,anchor,scope,forbids`） | append 到 ctdna `evidence_ledger.csv` |
| `prior_bundle` | GEP → ctdna | 同源/保守性/可追踪性先验，带声明强度 | 只作先验/注释，需 ctdna 侧显式启用 |

### 3.2 契约文件（contract v1）

在 release 的 `exports/ctdna_contract_v1/` 下固定五个文件；consumer 只读这些，不读 GEP 的源码或 registry：

| 文件 | 作用 | 消费者校验 |
|---|---|---|
| `contract.json` | 契约版本、字段白名单、字段级证据等级上限、禁用字段、兼容 consumer commit | 版本与 `min_consumer_commit` |
| `locus_context.jsonl` | 每个 locus 一行（见 §3.3） | 逐行 schema 校验 + `schema_fingerprint` 一致 |
| `evidence_projection.csv` | 6 列台账投影 | 列名与 ctdna 现有台账完全一致 |
| `prior_bundle.json` | 先验条目（见 §3.4） | 每条带 `strength`、`grade`、`not_valid_for` |
| `manifest.json` | 逐文件 sha256、记录数、生成 run_id | 全量哈希比对 |

### 3.3 `locus_context` 字段级进出表

**IN（允许进入 ctdna 变异/位点记录）**

| 字段 | 来源 | 等级上限 | 备注 |
|---|---|---|---|
| `taxon_id` | registry.taxa | source_reported | 必须是 `namespace:taxid`，不接受裸数字 |
| `assembly_accession` | registry.assemblies | source_reported | 必填；缺失则整条不发 |
| `sequence_id`、`position_1based`、`ref`、`alt` | 调用方传入 | computed | GEP 只做规范化回显，不产生坐标 |
| `locus_id` | symbolizer | computed | assembly 作用域；相同 symbol 不同组装 → 不同 ID |
| `mutation_class`、`sbs96`、`cpg_context` | symbolizer | computed | SBS96 = 生物学上下文，**不是**技术错误率 |
| `gc_fraction` | symbolizer | computed | 连续值，可 null |
| `repeat_status`、`mappability_score` | symbolizer | computed | 未知必须 `unknown`/`null` |
| `schema_version`、`schema_fingerprint` | symbolizer | computed | 用于 consumer 侧漂移检测 |

**PASS-THROUGH（只回显，不产生）**

`platform`、`library_chemistry`、`umi_mode`、`read_orientation`：这些是**测序/建库属性**，所有权在 ctdna 的 run metadata。GEP 仅在 symbolizer 里作为分组键回显，且必须标 `echoed: true`，避免下游误以为 GEP 是这些事实的来源。

**OUT（永不进入 ctdna 记录）**

| 字段 | 归属 | 理由 |
|---|---|---|
| clone assignment、clonality | ctdna（样本-时间） | 不是 locus 属性 |
| CHIP tier | ctdna | 需配对 WBC 才能判定 |
| copy_number、multiplicity | ctdna（样本-时间） | 动态 |
| chromatin state | ctdna（细胞类型） | 动态 |
| 任何 per-locus 技术错误率 | ctdna | GEP 无此能力；COSMIC 不可替代实测对照 |
| 患者/样本级标识 | 谁都不放 | 数据边界 |
| orthology/保守性作为临床因果 | — | 只作先验（§3.4） |

### 3.4 先验通道（prior channel）

**允许的先验类型**（枚举，越界即拒）

| `prior_kind` | 语义 | 允许的用途 | 禁止的用途 |
|---|---|---|---|
| `orthology_conservation` | 该位点所在基因在物种 X 有直系同源候选 | 注释、候选基因过滤、跨物种比较 | 推断患者功能后果 |
| `functional_annotation` | 该基因在该谱系的功能注释 | 注释 | 因果结论 |
| `trackability` | 该方法在该基因上的跨物种可追踪性（如 11 基因面板） | 选择分析范围、报告局限性 | 当作检测性能或诊断指标 |
| `family_membership` | provider 定义的家族归属 | 分组、多重检验校正 | 同源判定替代 |

**先验条目的最小字段**

```
prior_id, prior_kind, subject{gene_instance_id 或 (taxon_id, family_id)},
value{categorical|quantitative}, strength{value, scale, method, source_release},
grade, independence_group, applies_to{lineage|taxon_scope},
limitations[], not_valid_for[], provenance_ref
```

**消费规则（必须写进 ctdna 侧文档，否则先验会变成隐性假设）**

1. 先验**只能**作为注释列或显式声明强度的先验项；进入似然/损失函数必须先改 ctdna 的预注册并记一条台账。
2. 每条先验必须带 `not_valid_for`；例如 `trackability` 必须写「不得用于检测性能、不得用于患者分型」。
3. 先验不改变 GEP 侧任何事件状态；也不因为被下游使用而升等级。
4. 先验冲突（如 OMA 与 eggNOG 不一致）→ 两条都发，带各自 `independence_group`，由 consumer 决定；GEP 不做「取共识」。

### 3.5 证据等级：两套量表的显式映射

两仓各有一套 5 级量表，**名字高度相似但语义不同**，这是最容易被误用的地方（D9）。

| ctdna 等级 | 含义 | GEP 等级 | 映射说明 |
|---|---|---|---|
| `generated` | 流程产出过一次，无任何校验 | `source_reported`* | 需配合 `provenance_origin=local_run|upstream_provider` 区分；仅等级相同，不表同一事实 |
| `executed` | 实际跑过、留了日志 | `computed` | 单次运行事实 |
| `machine_checked` | 程序化校验/聚合通过 | `computed` + `verification_flags.gate_passed=true` | **不得**借 `verification_flags` 升到 `independently_reproduced` |
| `numerically_reproduced` | 独立复算得到同值 | `independently_reproduced` | 唯一严格对应 |
| `externally_validated` | 外部独立验证 | `externally_validated` | 对应 |

**实现建议（不破坏现有 enum）**：GEP 侧**不改** `EVIDENCE_LEVELS` 五级枚举（改动即 breaking），而是新增可选字段：

- `verification_flags`: `{gate_passed, numerically_reproduced, externally_validated}`——布尔集合，保留 ctdna 三档细分；
- `provenance_origin`: `local_run` / `upstream_provider`——解决 `generated` 与 `source_reported` 的歧义；
- 接口导出时同时给 `level`（GEP 口径）+ `consumer_level_hint`（ctdna 口径，按上表机械转换），consumer 只允许用后者写自己的台账。

**等级上限（grade cap）**：每个导出字段在 `contract.json` 里带 `grade_cap`。默认上限：所有 `locus_context` 字段 `computed`；`prior_bundle` 字段 `computed`；只有经过独立复算的 provider 断言才允许 `independently_reproduced`。本次只读核查未见任何 `externally_validated` 的**记录**（该词只出现在 schema 枚举、`evidence.py` 与 docs 说明中），因此接口层默认禁止导出该等级；需要时须先在账本登记并附外部验证证据。

### 3.6 接口门（机器化的禁止项）

必须能在 CI 里以退出码判定，不靠 review 记忆：

1. `locus_context` 行内出现 `clone|chip|clonality|copy_number|multiplicity|chromatin` 任一键 → 失败。
2. 出现 `alt_reads|depth|vaf|day|patient` 等逐观测/患者字段 → 失败。
3. `schema_fingerprint` 与当前 symbolizer 不一致 → 失败（consumer 侧漂移检测）。
4. `prior` 条目缺 `not_valid_for` 或 `strength.method` → 失败。
5. `grade=externally_validated` 或 `grade` 超出该字段 `grade_cap` → 失败。
6. consumer pin 的 `min_consumer_commit` 与 ctdna 当前 HEAD 不匹配 → 警告（不阻断，但写入 release 备注）。
7. 契约文件缺 sha256 或记录数与 manifest 不符 → 失败。

---

## 4. release / versioning

### 4.1 三个版本号必须分开且可互相推导

| 版本 | 载体 | 变更规则 | 现状 |
|---|---|---|---|
| 包版本 `pkg_version` | `pyproject.toml` | SemVer；行为/API 变化 | 0.2.1 |
| Schema 版本 `schema_version` | `schemas/SCHEMA_VERSIONS.json` | 主版本=不兼容语义/身份规则；次版本=可选字段新增；patch=描述/校验修复 | 1.0.1（与 docs 的 1.0.0 不一致，D3） |
| 发布号 `release_id` | `release.json` | `R-YYYY-MM-DD.N`，单调递增，永不复用 | 不存在 |

**一致性规则**：`release.json` 必须同时记录三者；任一不一致 → 发布门失败。`docs/` 里的版本号由脚本从 `pyproject.toml` + `SCHEMA_VERSIONS.json` 注入，禁止手写（消除 D3 类漂移）。

### 4.2 目录规范

```
results/
  <phase>/                      # phase3_ctdna_panel / phase2a_oma_panel / ...
    R-2026-12-18.1/             # release_id，一次发布一个目录，永不覆写
      release.json              # 发布契约（见 4.4）
      run_manifest.json         # 运行事实（见 4.3）
      checksums.sha256          # 本目录内所有文件（不含自身）
      artifacts/                # 本次发布的产物（规范化 JSONL、矩阵、评估结果）
        manifest.json           # artifact 清单 + 记录数 + schema 绑定
      exports/
        ctdna_contract_v1/      # 见 §3.2
      logs/
        stdout.txt / stderr.txt / error_index.csv
```

**与现有 `data/` 的分工**（沿用 `data/README.md` 的既有语义，不推翻）：
- `data/raw/`：不可变原始落盘 + sidecar manifest（adapter 产物，永不修改）；
- `data/normalized/`：中间规范化（可重生成，不作为引用对象）；
- `data/registry/`：追加式账本（跨 release 持续增长，不是某次发布的产物）；
- `results/<phase>/<release_id>/`：**一次发布**的完整快照，是唯一允许被外部引用的路径。

`release.json` 里的 `registry.head_digest` 指向 `data/registry/` 的当日快照摘要，使「发布的产物」与「账本状态」可对账。

### 4.3 `run_manifest.json` 字段（对齐 ctdna 的 `run_manifest` 习惯）

ctdna 的 `results/phase4/sbc_compact/run_manifest.json` 已经验证了一套字段形态（`schema_version`、`run_id`、`seed_base`+`seed_formula`、`sampling`、`gate`、`grid`、`code_commit_at_launch`、`code_hashes`、`counts{expected,json,ok,error,remaining}`、`batches[]`）。GEP 采用同构字段，便于两侧用同一套阅读习惯。

| 组 | 字段 | 必填 | 说明 |
|---|---|---|---|
| 标识 | `schema_version` | ✓ | 固定 `gep_run_manifest_v1` |
| | `run_id` | ✓ | `run:<phase>:<utc>:<shortsha>` |
| | `run_kind` | ✓ | `metadata_fetch` / `import` / `evaluate` / `export` |
| | `phase` | ✓ | 与目录名一致 |
| 时间 | `created_utc`、`updated_utc` | ✓ | ISO8601 UTC |
| 代码 | `code_commit`、`code_dirty`、`code_hashes{}` | ✓ | `code_dirty=true` 禁止发布 |
| 环境 | `python_version`、`platform`、`deps_lock_sha256` | ✓ | 无 lock 文件时记 `null` 并标 `reproducibility=limited` |
| 输入 | `inputs[{path,sha256,role}]` | ✓ | 含 adapter 落盘文件与 registry 快照 |
| 来源 | `sources[{provider,release,retrieved_at,license,access_class}]` | ✓ | 与 provenance 记录一一对应 |
| 参数 | `params{seed,seed_formula,gate{},grid{}}` | ✓ | 无随机性时 `seed=null` + `deterministic=true` |
| 计数 | `counts{expected,produced,ok,error,skipped,remaining}` | ✓ | 不允许只报 ok |
| 产物 | `artifacts[{path,sha256,bytes,record_count,schema,schema_version}]` | ✓ | 与 `artifacts/manifest.json` 互校 |
| 日志 | `logs{stdout_sha256,stderr_sha256,error_index}` | ✓ | 错误必须归档，不得删除重跑（沿用 ctdna 的 22 error 处理先例） |
| 结论 | `gate_verdict{gate_id,passed,reason}` | ✓ | 失败也要落盘，`reason` 为机器可读枚举 |
| 边界 | `limitations[]`、`not_verified_refs[]` | ✓ | 指向 NV 登记册 |
| 导出 | `exports[{path,sha256,contract_version}]` | 条件 | 仅当有 consumer 导出 |

### 4.4 `release.json` 字段

| 组 | 字段 | 必填 | 说明 |
|---|---|---|---|
| 标识 | `release_id` | ✓ | `R-YYYY-MM-DD.N` |
| | `phase`、`status` | ✓ | `active` / `superseded` / `retracted` |
| | `supersedes`、`superseded_by` | 条件 | 只能单向新增 |
| 版本 | `pkg_version`、`genome_evolution_schema`、`locus_symbol_schema`、`json_schema_draft` | ✓ | 三者一致性检查 |
| | `schema_fingerprint` | ✓ | symbolizer 指纹，consumer 用 |
| 运行 | `run_id`、`run_manifest_path`、`run_manifest_sha256` | ✓ | 反向引用 |
| 产物 | `artifacts[{path,sha256,bytes,records,schema,grade_cap}]` | ✓ | `grade_cap` 是本 release 允许声称的等级上限 |
| 账本 | `registry{snapshot_id,collections{name:count},head_digest}` | ✓ | 与 `data/registry/` 对账 |
| | `ledger_summary{by_status{...},by_event_type{...}}` | ✓ | 便于阅读，不替代账本 |
| 接口 | `interface{contract_version,exports[],compatible_consumers[{repo,commit,pin}]}` | 条件 | 有导出时必填 |
| 声明 | `claims[{claim_id,statement,grade,grade_cap,scope,evidence_refs,not_valid_for}]` | ✓ | **每条都要有 `not_valid_for`** |
| 未验证 | `not_verified[{id,statement,reason,owner}]` | ✓ | 与 NV 登记册同源 |
| 许可 | `licensing{access_class,redistribution_allowed,license_summary}` | ✓ | 任一未知 → `redistribution_allowed=false` |
| 溯源 | `provenance{sources[],tool_runs[]}` | ✓ | 外部软件调用必须带 argv/sha256/version |
| 校验 | `verification{command,result,verified_by,verified_at}` | ✓ | 可复算的只读校验命令 |

**不可变性**：`release_id` 目录一经发布不得修改；错误通过 **新增** `R-…(N+1)` 并标 `supersedes` 修正，同时把旧目录 `status` 改为 `superseded`（状态字段由发布工具改写 `release.json` 的一个受控字段，或更稳妥：状态记在 `results/<phase>/INDEX.json` 中，避免改动已发布文件）。**推荐后者**：已发布文件零改动，状态外置到 `INDEX.json`。

### 4.5 与现有 `FILE_MANIFEST.json` / `SHA256SUMS.txt` 的关系

现状是全仓扫描式清单（`scripts/make_file_manifest.py`），适合交付打包，不适合发布对账（会被 `archives/`、`data/raw/` 污染，且随任意文件变化而失效）。目标：**保留全仓清单用于交付**，新增**按 release 的作用域清单**（`results/<phase>/<release_id>/checksums.sha256`）用于引用与校验；`release.json.artifacts` 必须与该清单逐条一致。

---

## 5. CI / quality gates

### 5.1 门禁序列（fail fast，顺序固定）

| 门 | 名称 | 命令（目标形态） | 失败即阻断 | 现状 |
|---|---|---|---|---|
| G0 | 环境完整性 | `pip install -e ".[test,validation]"`；`python -c "import jsonschema"` | ✓ | 无 CI，本地靠 README 手动 |
| G1 | Schema 门 | `python scripts/validate_schemas.py` | ✓ | 部分具备（`validate_release.py`），缺 `$id`/清单一致性 |
| G2 | 单元测试 | `PYTHONPATH=src python -m pytest -q` | ✓ | 56 定义 / 53 收集（D4） |
| G3 | 静态检查 | `ruff check .` + `ruff format --check .` | ✓ | 无 ruff（D5） |
| G4 | 账本门 | `python scripts/ledger_gate.py --strict` | ✓ | 无 |
| G5 | 接口门 | `python scripts/interface_gate.py --contract exports/ctdna_contract_v1` | ✓ | 无 |
| G6 | 发布门 | `python scripts/validate_release.py --release results/<phase>/<id>` | ✓ | 只有仓级校验 |
| G7 | 数据与许可门 | `python scripts/data_policy_gate.py` | ✓ | 无（ctdna 有同类脚本可参照） |

**G1 具体检查项**

1. 每个 `.schema.json` 通过 Draft 2020-12 `check_schema`。
2. **每个** schema 必须有 `$id`（D1），且 `$id` 唯一、稳定（host 方案见 §8 Q2）。
3. `SCHEMA_VERSIONS.json.records` 与目录文件集合**双向相等**（D2）。
4. 每个记录类 JSONL 必须按 `record_type → schema` 路由校验；未知 `record_type` 直接失败。
5. `schema_fingerprint` 与当前 symbolizer 代码一致（防止无意的语义漂移）。

**G2 具体要求**

1. 移除 `pytest.importorskip("jsonschema")` 的静默跳过（D4）：改为 `pytest.importorskip("jsonschema", reason=...)` 不够——CI 必须显式安装，并在收集数为 0 时失败。建议 `--strict-markers` + `-p no:cacheprovider` + 一个 `test_jsonschema_available` 的显式断言。
2. 删除 `assert len(schemas) == 30` 的硬编码，改为「目录集合 == `SCHEMA_VERSIONS.records`」。
3. 测试数不得下降（用收集数基线文件，而非硬编码在测试里）。
4. 单元测试禁止联网；联网只允许在 nightly 的 bounded smoke（见 5.3）。

**G3 建议规则集**（新增，不动业务逻辑）：`E,F,I,UP,B,SIM`；对 `archives/`、`data/`、`conversation_archive/` 做 exclude。格式检查先只对 `src/ tests/ scripts/ integration/` 生效，避免一次性 diff 爆炸。

**G4 账本门（核心，必须有）**

| 检查 | 判定 |
|---|---|
| 追加式 | 对 `data/registry/*.jsonl` 逐行校验 `content_hash` 与顺序；已存在行不得被改写（逐行 hash 链为可选增强） |
| 冲突 | 同 `record_id` 不同 `content_hash` → 失败 |
| 状态迁移 | 只允许 §2.3 的合法边；降级必须有 `supersedes` |
| 证据门槛 | 复用 `models/events.validate_event`，对全量账本重放校验 |
| 独立性 | `supported+` 事件必须 ≥2 个不同 `independence_group` |
| provenance | 每条记录 `provenance_ref` 必须存在；license/access 未知 → `redistribution_allowed=false` |
| NV 一致性 | `release.json.not_verified` 的 `id` 必须存在于 NV 登记册，反之亦然（未登记不得引用） |
| 边界字段 | 扫描禁用键（患者级/逐观测/动态 locus 属性） |

**G5 接口门**：§3.6 七条，全部以退出码判定。

**G6 发布门**：`release.json` 自身 schema 校验；`artifacts` 与 `checksums.sha256` 互校；`code_dirty=false`；`run_manifest` 与产物计数互校；`grade_cap` 未被越权使用；`release_id` 目录名与字段一致；`INDEX.json` 中不存在重复 `release_id`。

**G7 数据与许可门**：参照 ctdna `scripts/check_data_policy.py` 的思路（字段白名单 + 禁用键 + 报告文本扫描），GEP 侧更窄：只允许合成/公开元数据；`license=unknown` 或 `access_class∈{controlled,restricted,unknown}` → 阻断再分发。

### 5.2 分支与发布纪律

- `main` 保护：G0–G7 全绿才可合并；禁止直推。
- 发布只能从绿的 `main` commit 构建：先在该 commit 上生成 `release.json`、`checksums.sha256` 与 `INDEX.json` 条目，再打 tag；tag 指向的 commit 必须与 `release.json.code_commit` 一致。
- 发布工具必须支持 `--verify-only`：对已发布目录做只读重算（复用 ctdna 的 `run_sbc_validation.py --verify-only` 模式），任何哈希漂移即失败。

### 5.3 网络与外部依赖策略

| 场景 | 是否联网 | 限制 |
|---|---|---|
| PR CI | 否 | 全部使用仓库内 fixtures |
| nightly smoke | 是 | 每个 adapter 有硬上限（条数/页数/超时），产物不入库，只报差异 |
| 发布 | 否 | 只读本地账本与已落盘 adapter 产物 |

理由：`docs/19` 的 live harvest 已经证明外部 API 会给出意外结果（TaxID 合并、菌株级 vs 物种级），这类不确定性必须留在 nightly 的可观察区，不能污染 PR 门禁。

---

## 6. 演进路线（6 / 12 个月）

### 6.1 前 6 个月：把「有 schema 的脚本仓」变成「能发布的基础设施」

| 月 | 目标 | 交付 | 验收（可机器判定） |
|---|---|---|---|
| M1 | 契约冻结 + 消除全部 D1–D5 | `$id` 覆盖 30/30；`SCHEMA_VERSIONS` 与目录一致；版本号单源；CI 骨架（G0–G3） | CI 全绿；`pytest` 收集数 ≥ 56 且无静默跳过；`ruff` 零告警 |
| M2 | 发布管线 | `results/<phase>/<release_id>/` 写入器；`run_manifest` 生成器；首个 `R-…` 发布（重放 phase3 面板） | 发布目录可被 `--verify-only` 复算；`release.json` 通过自身 schema |
| M3 | 账本门机器化 | `ledger_gate.py`；状态迁移表；`supersedes` 语义；NV 登记册与 release 双向校验 | 故意注入的 5 类违规全部被拦（含降级覆写、伪独立性） |
| M4 | 只读 consumer 落地 | contract v1 五文件；`interface_gate.py`；ctdna 侧以 PR 引用 pin（不改其分析链） | 接口门 7 条全绿；consumer 侧台账可 append 且 anchor 可解析 |
| M5 | benchmark v1 | `benchmark/` 包：orthology disagreement、11 基因可追踪性回归、HGT 负对照三个 panel + scorecard | scorecard 可重跑且数值稳定；真值集带 `origin/license` |
| M6 | 面板扩展 + 首个小版本 | 11 → ~50 基因面板；多 provider 交叉报告；`0.3.0` 发布 | 新面板可追踪性报告与旧版差异逐项可解释（不只看总数） |

**M1–M2 的取舍**：先冻结契约再扩数据。理由：schema 与 ID 规则一旦被 consumer pin 住，再改就是 breaking；而数据扩展是可重复劳动。反过来做会导致「面板翻倍但接口返工」。

### 6.2 后 6 个月：从「能发布」到「可被引用」

| 月 | 目标 | 交付 | 验收 |
|---|---|---|---|
| M7 | 事件证据按类型落地 | 每类事件的证据模板 + 反例集；`independent_review` 的留痕结构 | 每类事件有 ≥1 个 `supported` 正例与 ≥1 个 `rejected` 反例演示 |
| M8 | 多 provider crosswalk | taxon/assembly/family 的 crosswalk 断言集；冲突报告 | 每个冲突可定位到两侧原始响应 sha256 |
| M9 | 许可与访问矩阵 | provider × license × access_class 矩阵；再分发判定表 | 未知一律 false；受控数据零落地 |
| M10 | consumer 兼容矩阵 | 至少两个 consumer pin 形态（含 version 升/降级演练） | 升级演练不破坏 consumer 台账 |
| M11 | schema 1.1 / 1.0 稳定线 | 1.1（可选字段）与 1.0 兼容声明；弃用策略 | 旧 release 在 1.1 工具链下仍可校验 |
| M12 | 节奏化 | 月度 release cadence；`release.json` 历史可查询；`1.0.0` 或 `0.4.0` | 连续 3 个 release 全部通过 `--verify-only` |

### 6.3 路线的前置依赖与退出条件

- **硬前置**：M2 之前不能对外宣称「release」；M4 之前不能对外宣称「和 ctdna 已对接」。
- **退出条件（kill criteria，沿用 `docs/05` 的精神）**：
  - 若 M5 的 benchmark 显示复杂事件推断不优于简单基线 → 停止复杂模型，只保留身份+账本+评测。
  - 若 M3 的账本门无法在不人工介入的情况下通过 → 说明证据模型设计过度，退回「只记录证据条目、不做状态机」的简化版。
  - 若 M4 需要修改 ctdna 的分析链才能对接 → 说明接口设计错误，重做接口而不是改 consumer。

---

## 7. 风险与「不要变成第二个 ctDNA 平台」的边界

### 7.1 主要风险

| ID | 风险 | 早期信号（可观测） | 缓解 |
|---|---|---|---|
| R1 | **范围漂移成第二个 ctDNA 平台** | 出现变异调用/误差模型/疗效终点需求；`release.json.claims` 出现 `clinical` scope | 所有权矩阵（§1.3）+ 机械检查（§7.2）+ review 一票否决 |
| R2 | 两套证据量表混用（D9） | consumer 台账出现 `independently_reproduced` 但无独立复算 | `consumer_level_hint` 机械转换 + `flag` 不升等级 |
| R3 | 身份漂移（provider release 变更） | 同一 symbol 在不同 release 得到不同 ID 且无记录 | assembly+namespace 作用域 ID；provider release 必须入 provenance；弃用走 `supersedes` |
| R4 | benchmark 自证 / 泄漏 | 真值集来自被评测账本；同一家族跨切分 | panel 切分规则版本化；真值 `origin` 审计；家族级切分 |
| R5 | 追加式账本膨胀与镜像虚增证据 | 同一数据集多镜像被算作多组独立证据 | `independence_group` 必须是数据源指纹；定期出「证据独立性报告」 |
| R6 | 受控数据/许可泄漏 | `access_class` 为 `unknown` 却被打包分发 | G7 门；未知即 false；受控数据零落地 |
| R7 | **测试通过被误读为科学结论** | 引用「56 tests passed」当作生物学证据 | 在 release 与 README 固定一句：测试只验证软件契约；`claims` 与测试分离 |
| R8 | 发布不可复现（本沙箱已见类似事故） | `code_dirty=true`、无 lock、错误被删后重跑 | `run_manifest` 冻结 + `--verify-only` + 错误归档（沿用 ctdna 的 22 error 先例） |
| R9 | 单点与沙箱丢失（ctdna 已发生过历史丢失） | 只有单副本、无 tag、清单漂移 | 发布目录 + checksums + tag + 仓外底本；清单由脚本生成 |
| R10 | schema 生态碎片化 | consumer 各自 fork schema | `$id` + 契约文件 + 兼容矩阵（M10） |

### 7.2 「不要变成第二个 ctDNA 平台」的六条机械边界

1. **代码边界**：GEP 不引入 `cmdstan`/`pymc`/variant caller 依赖；CI 检查 `pyproject.toml` 依赖白名单，越界失败。
2. **路径边界**：GEP 目录树不出现患者级字段；G7 门扫描禁用键。
3. **声明边界**：`release.json.claims[].scope` 只允许 `cross_species_identity|evolutionary_event|annotation|method_performance`；出现 `clinical|diagnostic|prognostic|dosing` 即失败。
4. **产物边界**：不复制 ctdna 的 `results/phase3|phase4` 原始分片；接口只引用其**聚合结论**与 SHA。可在 G5 检查 `exports` 中不含 ctdna 路径。
5. **责任边界**：任何「只服务于 ctDNA 临床管线」的功能需求，默认拒绝或移交 ctdna；若确需在 GEP 侧，必须在 `release.json.not_valid_for` 明确写「不得用于临床」。
6. **语言边界**：文档与 release 文案禁止「有望/初步显示/可用于指导用药」等表述；只能用「已执行/已机器校验/未验证」。

### 7.3 与 ctdna 的「单向」纪律

- ctdna → GEP 的唯一允许输入是**问题与需求**（issue/邮件），不是数据或断言。
- GEP → ctdna 的唯一允许输出是**已发布 bundle**（带 pin 与哈希），不是分支代码或「请合并我的改动」。
- 两侧共享的只有**证据等级映射表**与**术语表**（`contract.json` 的一部分），且由 GEP 单方维护、consumer 只读。

---

## 8. 需要决策的开放项（给出建议，等确认）

| # | 决策 | 选项 | 建议 |
|---|---|---|---|
| Q1 | `results/<phase>/` 是否接管现有 `data/<date>_phaseN/` | 迁移 / 并存 / 只对新相位生效 | **只对新相位生效**，旧目录标 legacy 并在 `release.json` 里登记，不重写历史 |
| Q2 | schema `$id` 的 host | `https://example.org/...`（现状 7 个）/ 真实域名 / `urn:` | 改为 `urn:genome-evolution:schema:<name>:<version>`，不依赖 DNS 可解析 |
| Q3 | 证据等级是否合并两套量表 | 合并 / 保持双轨 + 映射 | **保持双轨 + 映射 + `verification_flags`**，避免 breaking |
| Q4 | benchmark 真值集从哪来 | 自建 curated / 只用 provider 分歧 / 模拟 | 三者都要，但**provider 分歧**先做（成本最低、可立即回归） |
| Q5 | release 频率 | 每月 / 每相位 / 按需 | 前 6 个月**按相位**，M12 后转**每月** |
| Q6 | 是否给 ctdna 提供 pip 包 | 提供 / 只给 bundle | **只给 bundle**，保住 consumer 的冻结语义 |

---

## 附：一页速查

- **三件套**：registry 管身份，ledger 管主张与证据等级，benchmark 管方法表现；三者禁止反向依赖。
- **接口**：GEP 发布不可变 bundle，ctdna 只读并 pin；只给上下文、台账投影、声明强度的先验。
- **绝不外流**：克隆性/CHIP/拷贝数/多重性/染色质、per-locus 错误率、患者级字段、临床 claim。
- **发布**：`results/<phase>/R-YYYY-MM-DD.N/` + `run_manifest.json` + `release.json` + `checksums.sha256`，零改写、可 `--verify-only`。
- **门禁**：G0 环境 → G1 schema → G2 pytest → G3 ruff → G4 账本 → G5 接口 → G6 发布 → G7 数据/许可。
- **边界**：出现临床 scope、变异调用、患者数据、ctdna 原始分片 → 一律拒绝。
