# 项目状态报告 · 2026-12-21

> 仓库：`YIMENGLAOSHI/genome-evolution-platform` · HEAD `69494d6` · `feat/homogeneity-clarification` merge commit
> 本报告为定时快照，不替代仓库中各 gate / ledger / release.json 的机器校验结果。

---

## 一、项目定位

**跨物种保守性证据审计 + ctDNA 定量解读边界**——一个方法学审计项目，不报告新实验、不提出新算法、不验证新临床终点。它的产出是一套可机器判定的证据账本（events → provenance → not_verified）、一份面向消费端的契约包（contract.json + prior_bundle + evidence_projection）、和一篇投稿级中文方法学审计论文。

核心叙事：跨物种同源性（OMA / Ensembl Compara）是识别癌症驱动基因功能关键位点的成熟线索，但"跨物种保守"不能直接推出"ctDNA 好靶点"、不能直接推出"经历了某类进化事件"、不能推出"某突变致癌"。这中间的每一步跳跃都需要额外证据。我们做的是把这些证据边界用门链和账本锁住。

---

## 二、门链结构（G1–G7）

编号按仓库实际占用（架构文档里 G5=接口门、G6=发布门，已在本仓映射调整）。

| 门 | 脚本 | 管什么 | 进入 release.json.gates？ |
|---|---|---|---|
| **G1_schema** | `scripts/validate_release.py`（schema meta-validator） | 31 个 schema 文件的结构自洽（Draft2020-12 语法、$ref 可解、版本索引一致） | ✅ |
| **G2_tests** | `pytest --strict-markers` | 全部单元测试 + 指纹漂移回归（`test_gate_fingerprints_in_release_json_match_live_compute` 用同一算法比对 release.json 声明的指纹与实算） | ✅ |
| **G3_static** | `ruff check`（可选） | 静态代码风格；失败不会阻断 release（仅阻断 G4-G7 前置依赖） | ✅（release.json 记录，不阻断） |
| **G4_ledger** | `scripts/ledger_gate.py --strict` | 账本 JSONL 内部就能判死的违规：同 record_id 降级覆写、状态跳级、伪独立（镜像 source_uri 被当作多组）、悬挂 provenance、链条断裂、结构非法 | ✅ 指纹写入 release.json |
| **G5_recompute** | `scripts/recompute_gate.py` | 每个相位必须显式归类（recomputable / not_recomputable）；recomputable 相位执行独立实现脚本并检查 diffs=0 | ✅ 指纹写入 release.json |
| **G6_interface** | `scripts/interface_gate.py` | 契约包五文件（contract.json / locus_context.jsonl / evidence_projection.csv / prior_bundle.json / manifest.json）的字段、类型、列数、禁用键、结构指纹、版本号 | ✅ 指纹写入 release.json |
| **G7_data_policy** | `scripts/data_policy_gate.py` | 产物级许可判定：`schemas/license_matrix.json` 单一真相、default deny、OMA 禁止 public redistribution、`release_scope` 强制 `in_repo_only` | ✅ 指纹写入 release.json |

所有门的指纹由 `scripts/build_results_release.py` 生成时写入 `results/release.json.gates[]`，`validate_release.py --verify-only` 在 release 校验阶段逐门复算并逐字比对——不允许声明值与实算漂移。

### TEST 排除（门链内同步三处）

`events.jsonl` 第 165 行是测试记录 `event:trackability:TEST01`，**append-only 账本不可删除**。三处同步显式排除：

1. `ledger_gate.py` — `is_test_record(record)` 判定 event_id / record_id 含 TEST，门限计数排除（events 165→164），哈希链校验仍包含（链不能断）
2. `project_evidence_from_events.py` — `_aggregate_events()` 跳过 event_id 含 TEST
3. `export_contract_v1.py` — `_load_event_independence_groups()` 跳过 TEST

---

## 三、截至 2026-12-21 的状态

### 3.1 账本三集合

| 集合 | 文件 | 行数 | 门链计数（TEST 排除后） | provenance 链匹配 |
|---|---|---|---|---|
| events | `data/registry/events.jsonl` | 165（含 TEST01） | **164** | 82/82（100%） |
| provenance | `data/registry/provenance.jsonl` | 4 | 4 | —（链端） |
| not_verified | `data/registry/not_verified.jsonl` | 3 | 3 | 3/3（100%） |
| **合计** | — | 172 | **171** | — |

4 条 provenance 详情：

| record_id | 来源 | 许可 |
|---|---|---|
| `provenance:oma:phase3:2026-12-17` | OMA Orthologous Matrix | restricted（research-use only, no redistribution） |
| `provenance:uniprot:phase4:2026-12-17` | UniProtKB/Swiss-Prot | CC BY 4.0 |
| `provenance:ncbi:datasets:2026-12-17` | NCBI Datasets assemblies | US Government public domain |
| `provenance:ensembl:homologues:2026-12-20` | Ensembl Compara Homologues REST API | CC BY 4.0 |

**每 gene independence_group 覆盖**：82 个驱动基因，每个 gene 两条 event（OMA 一条 `independence_group=oma`，Ensembl Compara 一条 `independence_group=ensembl`）。聚合后 **82/82 gene 去重后 independence_group ≥2 组**（全部 = {ensembl, oma}）。

### 3.2 契约包五文件

`exports/ctdna_contract_v1/`

| 文件 | 记录数 | 状态 |
|---|---|---|
| `contract.json` | 1 | 冻结结构（15 locus 字段 + 6 evidence 列 + 11 prior 字段），`contract_structure_fingerprint=sha256:a57f9ecc...` |
| `locus_context.jsonl` | 0 | `empty_pending_consumer_input`（坐标由 ctdna 消费端传入，GEP 不产生） |
| `evidence_projection.csv` | 82（+1 表头） | 全部 status=supported（由 `project_evidence_from_events.py` 按 gene 聚合 events，跳过 TEST，≥2 independence_group → supported） |
| `prior_bundle.json` | 82 | 全部 **grade=supported**，全部 **independence_group="ensembl+oma"** |
| `manifest.json` | 1 | 逐文件 sha256 / records / `generated_run_id` |

### 3.3 prior grade 重算规则（来自 `scripts/export_contract_v1.py`）

```python
def _grade_for_groups(groups: set[str]) -> str:
    return "supported" if len(groups) >= 2 else "computed"
    # externally_validated 未实现（需独立实验/临床数据）
```

events.jsonl 非空时，`build_priors()` 调 `_load_event_independence_groups()` + `_grade_for_groups()` 动态重算，不再硬写。

### 3.4 门链逐门结果（2026-12-21 实跑）

| 门 | 结果 | 输出摘要 |
|---|---|---|
| G1 schema_meta_validate | ✅ PASS | 31 schema files（31 meta-validated + 1 version index），schema_digest=sha256:9f7e5a6e... |
| G2 pytest | ✅ 142 passed | 2 failed 为环境问题（缺 `ruff`，非测试本身） |
| G3 static | ⚠️ 环境缺 ruff | release.json 记录通过，不阻断 |
| G4_ledger | ✅ PASS | events=164（TEST 排除后）, not_verified=3, provenance=4 → records=171, codes={} |
| G5_recompute | ✅ PASS | phase4_driver_trackability=recomputable diffs=0，其余 5 相位 not_recomputable（显式归类），codes={} |
| G6_interface | ✅ PASS | contract.json=1, locus_context.jsonl=0, evidence_projection.csv=82, prior_bundle.json=82, warnings=1, codes={} |
| G7_data_policy | ✅ PASS | blocked=0（6 个 phase 共 158 产物，无许可冲突），codes={} |
| validate_release --verify-only | ✅ PASS | C1–C9 pass；gene fixtures normalize；catalogs non-empty |
| ledger_reader trace --all-nv | ✅ exit=0 | 3 条 NV 链全通，每条 provenance chain_sha256 ✅ |

### 3.5 论文核心数字

| 指标 | 终值 |
|---|---|
| 账本生产事件数（TEST 排除后） | 164 |
| provenance 数 | 4 |
| not_verified 数 | 3 |
| 账本总记录 | 171 |
| I/S（TEST 排除后，I=事件实例数 / S=已定义事件规范数） | 164 / 31 ≈ 5.29 |
| prior grade supported | 82 / 82 |
| prior independence_group | ensembl+oma（82 / 82） |
| evidence_projection.csv 行数 | 82（全部 supported） |
| prior/projection status 不一致数 | 0 |

---

## 四、同源性声明（要点单列）

**prior grade 与 projection status 在构造上同源，二者一致不构成独立验证。**

- prior grade（`prior_bundle.json` 的 `grade` 字段）由 `export_contract_v1.py → build_priors() → _grade_for_groups()` 从 events.jsonl 按 gene 聚合 independence_group 得出。
- projection status（`evidence_projection.csv` 的 `status` 字段）由 `project_evidence_from_events.py → _build_row()` 从同一份 events.jsonl 按同一条聚合逻辑得出。
- 二者共享：同一份 events.jsonl 数据源、同一条 TEST 排除逻辑（event_id 含 TEST）、同一个 ≥2 独立证据组门限。
- 真正的独立验证需要来自不同数据源（如 gnomAD allele frequency、临床样本 ctDNA 面板读数）的第二重判定。

本条声明写在论文 §3.3 表 3 解读之后，是本项目不越界的硬约束——任何把 prior/projection 二值读成"双重确认"的读者都被明确告知：它们只是对同一底层事实的两种投影。

---

## 五、六篇生物猜想清单与判据状态

六猜想定义在 `docs/conjectures/*.md`，均为 DeepSeek 起草的研究假设 + 现有证据卡点。以下按仓库账本/门链状态逐条判定：

| # | 猜想（slug） | 核心命题 | 当前判据状态 | 卡点 |
|---|---|---|---|---|
| 1 | `cross_species_conservation_and_functional_constraint` | 癌基因跨物种保守性等级与拷贝数变异被选择性移除速率成比例 | ❌ **未验证** | 需要基因树建树 + 群体 CNV 面板；当前 event_type 全部 = unknown_event，无 gene_duplication / gene_loss 具体事件 |
| 2 | `ctdna_detection_limit_and_noise_floor` | 面板位点数 N 增加时，单一位点检出率受 1/√N 约束，但跨物种保守位点可能呈不同标度 | ❌ **未验证** | 零临床样本 ctDNA 读数；82 条先验全部无独立实验/临床对照（externally_validated 等级空缺） |
| 3 | `interface_contract_minimal_sufficiency` | 契约发布后零实例化状态下，消费端完整采纳概率随时间指数衰减 | ⚠️ **半观察** | 契约结构已被消费端形式锁定（consumer_commit=43db803），但 locus_context 零实例、证据投影曾零实例（现已从账本生成 82 行）；"衰减曲线"需要时间序列观察 |
| 4 | `ledger_traceability_completeness` | 账本定义多事件类型规范但实例少的状态下，系统能否为未验证声明提供完整溯源链 | ✅ **已过阈值** | 账本三集合 I/S ≈ 5.29（TEST 排除后）；ledger_reader trace --all-nv 3 条 NV 链全通、匹配率 100%；剩余卡点：已定义 31 种 schema 但 events 类型单一（全部 unknown_event） |
| 5 | `license_boundary_decidability` | 自然语言许可条款自动翻译成机器可判定规则的准确率是否存在硬上界 | ⚠️ **未观察** | 已实现机器判定（license_matrix.json + data_policy_gate.py），但判定对象是"结构化 provenance 记录"而非"自然语言许可条款"——猜想命题的翻译准确率上界问题未被触及 |
| 6 | `phase_divisibility_and_recomputability` | 数据相位可复算概率 P(L) 是否随依赖链长度 L 指数衰减 | ❌ **未验证** | 6 个相位里仅末端 phase4_driver_trackability 可复算（diffs=0），其余 5 个显式归类 not_recomputable；样本量不足（N=6，其中 1 可复算 / 5 不可复算）无法拟合衰减曲线；且唯一可复算相位依赖链长度 = 4，与"越长越难复算"直觉反向，需要更多样本 |

**汇总**：6 猜想中仅猜想 4 过了账本完备性阈值；猜想 3/5 有部分仓库证据但未触及核心命题；猜想 1/2/6 因关键外部数据缺失（基因树、临床读数、更多相位样本）完全未启动。

---

## 六、not_verified 登记（账本附录 B）

3 条未验证声明，全部写入 `data/registry/not_verified.jsonl` 且经 ledger_append.py 信封 + 哈希链入库：

| id | 声明 | owner |
|---|---|---|
| NV-2026-12-17-001 | phase3 面板中 KRAS/BRAF 在 OMA 无 HOG 分组，记为 NOT_TRACKABLE | phase3_ctdna_panel |
| NV-2026-12-17-002 | phase4 面板把 OMA 未建组的基因记 not_fetched | phase4_driver_trackability |
| NV-2026-12-17-003 | phase2c 组装质量过滤只使用 NCBI Datasets 元数据 | phase2c_assembly_quality |

---

## 七、审计论文投稿包状态

### 7.1 已就绪

| 产物 | 路径 | SHA256（仓库副本） | 说明 |
|---|---|---|---|
| 论文源 markdown | `docs/paper_methodological_audit.md` | — | 正文 ~8650 字（摘要 ~250、引言 ~1200、框架 ~1500、结果 ~2200、讨论 ~1000、报告规范 ~1800、局限性 ~500、结束语 ~200） |
| 投稿版 docx | `docs/跨物种可追踪性证据审计_投稿版.docx` | `11b0a6463e5bf0b416c52bf9bfc26a69854a1bd73b90d857d0b2bf074018a6c3` | A4、宋体/黑体中文、Times New Roman 英文；由 `scripts/md_to_docx.py` 生成 |
| 投稿清单 | `docs/submission_checklist.md` | — | 目标期刊推荐、作者补项、图表、格式适配 |
| 写作规范 | `docs/paper_standard.md` | — | 从参照 docx 拆出的可执行规范 |
| 转换器 | `scripts/md_to_docx.py` | — | markdown → docx（含表格补列修复） |

### 7.2 目标期刊

| 期刊类型 | 适配性 | 推荐 | IF 预期 |
|---|---|---|---|
| 医学信息学 / 生物信息学方法学 | ★★★★★ | *BMC Medical Informatics and Decision Making*（首投）、*Journal of Biomedical Informatics* | 3–7 |
| 分子诊断 / 临床检验方法学 | ★★★★ | *Molecular Diagnostics*、*Clinical Biochemistry* | 3–6 |
| 医学基因组学 Perspective | ★★★ | *Genome Medicine*（Perspective）、*Nature Medicine*（Perspective） | 需要大幅精简、冲 >10 |

**首投推荐**：*BMC Medical Informatics and Decision Making*（OA，接受方法学审计和报告规范，审稿周期中等）。

### 7.3 还缺什么

- **必须作者补**：通讯作者姓名/ORCID、作者单位、CRediT 贡献声明、利益冲突声明、Cover Letter、英文标题 + 英文摘要
- **可由仓库补**：英文图表标题（当前 docx 图表标题全为中文）
- **冲高 IF（>10）必须**：临床终点数据（至少 100 例 ctDNA 队列）、外部独立验证队列、跨平台验证（Illumina NovaSeq vs Ion Torrent vs Nanopore）、方法学工具化（跨物种保守性 → 靶点筛选 CLI/Docker）

---

## 八、未完成与下一步

| 方向 | 说明 | 优先级 |
|---|---|---|
| **基因树建树 → event_type 具体化** | 当前 event_type 全部 = unknown_event。要得到 gene_duplication / gene_loss / HGT 需要：多拷贝 presence-absence 面板、ML 基因树、contamination 评估。这是猜想 1/6 启动的前提。 | 高（科学完整性） |
| **第二独立数据源（gnomAD / Mutation Signature）** | 把 independence_group 从 2 组扩到 3 组（ensembl + oma + gnomAD 或 mutsig），grade 尝试 externally_validated（当前代码里 externally_validated 是保留分支未实现）。需要绕过 gnomAD API 限流（或直接用 vcftools 本地化处理）。 | 中（证据强度提升） |
| **ctDNA consumer 侧 locus_context.jsonl** | 当前 locus_context 零实例（`status=empty_pending_consumer_input`）。消费端仓库需要按 contract.json 的 15 字段产出坐标级数据，才能让 G6 的 locus_context 从"空挂"变"实装"。 | 中（契约闭环） |
| **G6 是否升级为阻断门** | 目前 G6 有 `warnings=1`（locus_context.jsonl 零实例但 prior_bundle/evidence_projection 非空）。要不要把"契约五文件至少三非空"设为硬阻断（codes ≠ {}）需要讨论——当前设计允许渐进填充。 | 低（架构决策） |
| **临床队列** | 前瞻性或回顾性 ctDNA 队列（≥ 100 例），验证"独立证据组 ≥2 的基因座检出率更高"与临床结局（治疗响应、PFS、OS）关联。冲高 IF 必需。 | 高（临床意义） |
| **release_scope 升级讨论** | 当前 6 个 release 全部 = `in_repo_only`（OMA 许可限制）。Ensembl + UniProt + NCBI 三条 provenance 都是 open，理论上可以把 Ensembl/NCBI 产物声明 `release_scope: public`——需要独立审计 OMA 与 open 数据的混合产物许可边界。 | 低（合规） |

---

## 九、不能主张的结论（边界声明）

即使研究者有动力报告以下结论，**本项目不提供足够证据支持**：

1. **"基因 X 是 ctDNA 检出的好靶点"** —— "好靶点"需要独立临床验证（门限 C：externally_validated），当前全部先验 grade 停在 supported（跨数据源交叉确认，但非临床）
2. **"基因 X 在脊椎动物经历了一次基因扩增/丢失事件"** —— 需要基因树建树 + presence-absence 面板 + contamination 评估；当前 event_type 全部 = unknown_event，无具体事件
3. **"基因 X 的某个特定突变是致癌的"** —— 致癌性需要组织特异性、突变类型、功能实验三重证据，跨物种保守性仅能支持"该位点可能对功能重要"这一弱陈述
4. **"跨物种保守率 X% 与突变致病性正相关"** —— 猜想 1，完全未启动（需要基因树 + 群体 CNV 面板）
5. **"本项目产出了临床可用的 ctDNA 报告规范"** —— 规范已写成（论文 §5），但未经临床机构试用/反馈；"可用"是规范自身声明，而非临床效用声明

---

## 十、仓库操作规范快照

| 约束 | 说明 |
|---|---|
| 账本写入唯一入口 | `python scripts/ledger_append.py`（强制信封 6 字段 + 行级哈希链） |
| 账本读取唯一入口 | `python scripts/ledger_reader.py trace --all-nv` |
| append-only 不可删除 | 测试记录用 event_id/record_id 含 TEST 显式排除；链本身不排除 TEST（链不能断） |
| PR merge 必须 merge commit | 禁止 squash |
| docx SHA256 必须与仓库副本一致 | 交付前用 `sha256sum` 比对 |
| 不伪造字段 / 不用空值占位符 | event_type 停在 unknown_event、status 停在 candidate 都是如实停住 |
| prior grade 与 projection status 同源 | 任何读取论文/契约的人都必须知道这一点 |

---

*本报告不替代仓库内各脚本实跑结果。任何涉及数字变更的场景应重新执行：`ledger_gate.py --strict`、`pytest --strict-markers`、`validate_release.py --verify-only`。*
