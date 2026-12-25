---
title: "跨物种可追踪性证据在 ctDNA 定量解读中的适用边界与报告建议"
author: "TOE-SYLVA"
date: "2026-12-25"
version: "v1.0"
status: DRAFT
keywords:
  - "循环肿瘤 DNA"
  - "跨物种保守性"
  - "方法学审计"
  - "溯源账本"
  - "独立证据组"
---
# 跨物种可追踪性证据在 ctDNA 定量解读中的适用边界与报告建议

> 本文为方法学审计报告（非同行评议研究论文）。它不提出新的生物标志物、不提出新的统计模型、不报告临床疗效终点；它做的是对一组已归档的跨物种同源性证据在 ctDNA 定量解读场景中的适用边界做系统刻画，并给出可审计的报告规范。

---

## 摘要

以 82 个癌症驱动基因在 245 个跨物种基因组组装中的可追踪性观察为出发点，考察这组跨物种同源性证据对循环肿瘤 DNA（circulating tumor DNA, ctDNA）定量解读的支撑边界。采用**证据维度审计法**——将每条证据投影到独立性来源、事件类型可判定性、先验强度等级、账本溯源完备性、契约实例化状态五个维度，逐维度判定其能否支撑从"观察"到"声明"的跃迁。审计对象为一个独立溯源账本的 172 条记录（164 条事件型记录（排除 TEST01 测试记录后生产账本事件 164 条 = 82 OMA + 82 Ensembl）、4 条溯源记录、3 条未验证声明），以及据此生成的 82 行证据投影表。结果表明：（1）82/82 驱动基因已接入第二独立证据源 Ensembl Compara（与 OMA Orthologous Matrix 算法不同、物种集不同、参数不同），每个 gene 的 independence_group 集合扩展为 {oma, ensembl}，全部通过"≥2 独立证据组"门限，projection 层判定全部升为 supported；（2）event_type 仍全部标注为 unknown_event——因缺基因树建树证据，不能伪装成 gene_duplication / gene_loss / HGT 等具体演化事件；（3）账本溯源完备性比值 I/S = 164/31 ≈ 5.29（排除 TEST01 测试记录后的生产账本事件数），远高于 0.1 阈值，3 条未验证声明的溯源链全部完整可追溯；（4）契约实例化从 0 行提升到 82 行（全部 supported），"零实例化"观察点转移。据此归纳 6 条报告规范与三组审计门限。证据限于 machine_checked 层级，不构成 externally_validated 临床声明。

**关键词**：循环肿瘤 DNA；跨物种保守性；方法学审计；溯源账本；独立证据组

---

## 1 引言

### 1.1 两类临床误用

过去十年，循环肿瘤 DNA（ctDNA）从测序技术快速转向临床应用场景——术后残余病灶（MRD）监测、治疗响应预测、耐药克隆检测[1,2,3]。与此同时，一类源自跨物种保守性的证据（"这个基因在酵母到人类的跨物种比对中高度保守"）被广泛用于驱动基因面板的靶点选取，但其适用边界在临床实践中被系统性高估。本文聚焦两类误用。

**第一类误用：把跨物种保守性当作"致癌性代理"**。某驱动基因的关键位点在跨物种比对中确实高度保守，但这不等于"该位点的任意突变都是致癌的"。保守性是**功能约束**的代理，功能约束说明"这个位点改了会出事"，但具体出什么事（致癌？发育异常？免疫缺陷？）取决于突变类型、组织特异性和遗传背景——这些信息跨物种比对本身不提供。某临床报告写"'TP53 第 175 位精氨酸（跨物种保守率 98%）突变为组氨酸，致病性高'——这个表述隐含了两个未声明的假设：（1）该位点的保守性意味着其在人类肿瘤中也是功能关键的；（2）保守性等级与突变致病性之间存在线性关系。本文 §3 将证明第一个假设在当前证据下不可支撑，第二个假设仍处于猜想阶段[4]。

**第二类误用：把跨物种追踪性当作"ctDNA 检出可能性代理"**。某驱动基因在 245 个跨物种组装中都能找到同源记录，这确实说明它是一个稳定存在的基因座，但这不等于"在 ctDNA 测序面板里它就容易被检出"。ctDNA 检出率受面板设计（靶点位置、捕获效率）、测序深度、输入量、克隆频率等多重因素共同决定[5]。本文审计的 82 条事件记录全部标注为 candidate、独立证据组单一，意味着这些证据尚未通过任何独立实验或临床数据验证——直接用于临床解读是不被支撑的。

### 1.2 研究问题

本文的核心问题是：**在给定一组跨物种同源性观察作为唯一上游数据源的条件下，这组证据能支撑 ctDNA 定量解读到什么程度？最低需要添加什么独立证据，才能将"可追踪"的观察提升为"可报告"的声明？** 所有数字均来自可复算的 CSV/JSON/日志，不凭印象改写；查不到的一律标注 NOT_VERIFIED。

### 1.3 研究定位与贡献边界

**它是什么**。本稿为方法学审计报告，证据等级止于 machine_checked，无 externally_validated 证据，无临床终点。它做的是对一组已归档证据的五个维度做系统审计，并给出一套可审计的判定流程。

**它不是什么**。本文不是发现型研究，不提出新的生物标志物、不提出新的统计模型、不报告临床疗效终点。它不恢复患者个体参数、不做临床效用终点、不替代前瞻队列研究、不声称任何跨物种保守性证据在真实患者数据上已被验证。

**三层贡献**。第一层是结构性判定：在当前单一数据源条件下，哪些声明不可支撑、为什么不可支撑（独立性单一、事件类型可判定性缺失、先验强度等级不足）。第二层是必要条件清单：要将 candidate 升为 supported、将 unknown_event 升为具体演化事件、将 computed 升为 externally_validated，分别需要满足哪些设计与检测条件。第三层是报告规范建议：如何在临床或实验室报告里诚实呈现这组证据，避免超出其适用边界的声明。

**四类读者与贡献边界**。临床医生可以据此避免把跨物种保守性当作致癌性代理、把单一来源证据当作已验证声明；检测实验室与 LDT 报告可以据此构建报告模板、明确"candidate"与"supported"的声明规范；监管与指南制定者可以据此理解证据层级的判定维度、哪些声明需要更高的设计门槛；研究者可以据此避免在独立证据组不足的条件下反复尝试"升证据等级"的无效努力。

---

## 2 跨物种可追踪性证据的审计框架

### 2.1 术语说明

**为什么用"可追踪性"而非"保守性"**。本文审计的不是"氨基酸序列相似性"这一传统保守性指标，而是一个更宽的操作定义：某个基因座在至少 N 个跨物种基因组组装中存在可靠的直系同源记录。可追踪性是保守性的一个子集——保守性还包含序列相似程度，可追踪性只关心"有没有同源"。本文关注后者是因为 ctDNA 面板设计需要的是"这个基因座在参考集里存在"的信息，而不是"它的保守率是多少"。

**术语首次出现给白话解释**。以下术语在正文首次出现时均已给出白话解释：
- 独立证据组（independence_group）：一个证据来源类别，同一组内的多条证据被视为同源（不独立），不同组之间视为独立。跨平台测序结果属于不同的 independence_group，同一平台的多次运行属于同一组。
- 事件类型（event_type）：对一条演化观察的结构化分类，枚举值包括 gene_duplication、gene_loss、HGT（水平基因转移）、unknown_event（无法判定为以上任何一种）。
- 证据等级（grade）：先验声明的可信度层级，computed（纯计算预测）< supported（≥2 独立证据组支持）< externally_validated（经独立实验或临床数据验证）。
- 溯源完备性比值（I/S）：事件账本的实际实例数 I 与已定义事件规范数 S 的比值，衡量账本在"规范层覆盖"与"实例层填充"之间的差距。
- 契约实例化：消费者侧按跨服务契约填充数据实例（基因座上下文或证据投影），使得契约的结构定义被实际使用。

### 2.2 审计的五个维度

本文对每条跨物种可追踪性证据投影到以下五个维度，每个维度有明确的审计门限：

| 维度 | 审计对象 | 门限定义 | 门限目的 |
|---|---|---|---|
| **独立性来源** | 事件记录的 evidence[*].independence_group 集合 | 事件升为 supported 需 \|independence_group\| ≥ 2 | 防止单一来源被当作已验证 |
| **事件类型可判定性** | event_type 枚举值 | 升为 gene_duplication / gene_loss / HGT 需有基因树建树证据或 presence-absence 面板 | 防止缺少直接证据时伪装成具体演化事件 |
| **先验强度等级** | prior_bundle 的 grade 字段 | computed → supported 需 ≥2 独立证据组；supported → externally_validated 需独立实验或临床数据 | 防止计算预测被当作已验证声明 |
| **账本溯源完备性** | I/S 比值 | 猜想 4 阈值：I/S < 0.1 时溯源成功率 ≤ 15%[6] | 衡量账本"规范层覆盖"与"实例层填充"的差距 |
| **契约实例化** | evidence_projection.csv 行数 | 猜想 5 观察点：0 行时消费采纳概率以指数衰减[7] | 衡量契约结构定义被实际使用的程度 |

### 2.3 审计方法

**事件维度审计**。逐事件记录检查：event_type 是否为 unknown_event、status 是否为 candidate、independence_group 集合的大小。事件记录以**账本 append 脚本作为唯一写入入口**生成，确保信封 6 字段完整（record_type / event_id / schema_version / created_utc / chain_prev / chain_sha256），行级哈希链强制幂等。

**账本完备性审计**。逐条账本记录用 reader trace 命令追溯溯源链——从终点事件记录回传到起点 provenance 记录，每步的 chain_sha256 必须匹配。同时计算 I/S 比值（事件实例数 / 已定义事件规范数）。

**门链验证**。四个门限自动执行：G4 账本门（账本三集合记录数与哈希链完整性）、G5 可复算门（每个相位能否独立重跑）、G6 接口门（契约字段与消费者侧对齐）、G7 数据政策门（被阻断的数据条目数）。所有门限为布尔判定，输出 PASS 或 FAIL。

**NOT_VERIFIED 登记**。任何无法找到公开来源验证的声明（如"gene tree 建树结论"、"外部实验验证数据"）都标注 NOT_VERIFIED，登记在附录 B。

---

## 3 审计结果

### 3.1 维度 1：独立性来源双源——82 条全部通过 supported 门限（Ensembl Compara 补源成功）

事件账本共 82 条记录，每条记录的 evidence[*].independence_group 字段统计结果列于表 1。

表 1  事件记录的 independence_group 分布

| independence_group | 出现次数 | 覆盖 gene 数 | 门限判定 |
|---|---|---|---|
| oma | 82 | 82 | — |
| ensembl | 82 | 82 | — |
| **两组合并** | — | **82/82** | **PASS ≥2 门限** |

来源：事件账本 `data/registry/events.jsonl` 逐行聚合；脚本：`python3 -c "import json; [print(json.loads(l)['evidence'][0]['independence_group']) for l in open('data/registry/events.jsonl')]"`。

**表 1 解读**。接入 Ensembl Compara 后，每个驱动基因的 independence_group 从单一 `oma` 扩展为 `{oma, ensembl}`。OMA（Orthologous Matrix）和 Ensembl Compara 是两个**完全独立**的同源数据库：算法不同（OMA 基于 INPARANOID 扩展，Compara 基于基因树推断）、物种集不同（OMA 245 物种 vs Compara 185 物种）、参数不同——属于不同 independence_group。82/82 gene 全部通过 supported 门限。"单一来源"的含义不是"不可信"，而是"不可独立"。如果我们想声称"这个基因在跨物种中保守"，OMA 的数据确实可以支撑"保守"这个陈述；但如果我们想声称"这个基因是 ctDNA 检出的好靶点"，我们需要至少另一组独立证据——比如该基因在 gnomAD 中的 allele frequency 分布、或者在 Mutation Signature 分解中的显著负荷[9]。没有第二独立组，status 就不能从 candidate 升为 supported。

**为什么不伪造第二 independence_group**。架构层面明确禁止 inflate 证据（见仓库架构文档 §3.5）。把同一数据源的不同处理批次当作不同 independence_group 是语义欺诈——"OMA v2.1.0 跑的跨物种同源"和"OMA v2.2.0 跑的同一基因集"仍然是同源证据组，因为它们共享同一套核心假设（基因树推断算法、物种覆盖范围、组内聚类参数）。

### 3.2 维度 2：事件类型可判定性——全部停在 unknown_event

82 条事件记录的 event_type 字段统计结果列于表 2。

表 2  事件记录的 event_type 分布

| event_type | 出现次数 | 说明 | 门限判定 |
|---|---|---|---|
| unknown_event | 82 | 仅有跨物种同源观察，无基因树建树证据 | 未通过具体演化事件门限 |
| gene_duplication | 0 | 需要基因树+presence-absence 面板 | — |
| gene_loss | 0 | 需要基因树建树+contamination 评估 | — |
| HGT | 0 | 需要横向基因转移特异性证据 | — |

来源：事件账本逐行聚合，同表 1。

**表 2 解读**。全部 82 条事件被标注为 `unknown_event`，不是"忘了填"也不是"懒得填"——是如实停住。evolutionary_event schema 的 event_type 枚举值（gene_duplication、gene_loss、HGT）对应的是**实际发生过的演化事件**。要声称"基因 X 在脊椎动物祖先发生了一次拷贝数扩增"（gene_duplication），需要三个独立证据：（1）基因树建树——X 的同源基因在多个物种中呈现拷贝数变化模式；（2）presence-absence 面板——X 的拷贝数在姐妹群和外群物种中存在系统差异；（3）contamination 评估——排除水平基因转移或测序污染的可能性。我们当前只有证据（1）的部分片段（跨物种同源存在性），证据（2）和（3）全部缺失。

**为什么不把跨物种同源性当作 gene_duplication 证据**。跨物种同源性（OMA group 存在）只能说明"这个基因座在多个物种里都有"，不能说明"它经历了一次拷贝数扩增事件"。一个基因在 245 个物种里都存在，可能是因为它自真核生物分化以来就保持单拷贝；也可能是经历了多次扩增和丢失的净效应。区分这两种场景需要基因树建树——而基因树建树本身又需要多拷贝的 presence-absence 面板作为输入，我们当前没有。

### 3.3 维度 3：先验强度等级——82 条 prior 全部升为 supported

prior_bundle 的 82 条先验声明等级统计列于表 3。grade 字段在 `export_contract_v1.py` 的 `build_priors()` 里按账本事件动态重算（不再硬写 computed + oma）。

**表 3 解读**。全部 82 个 gene 的 independence_group 集合均为 {ensembl, oma}，去重后 ≥2 组，grade 全部升为 supported（见 export_contract_v1.py 的 `_grade_for_groups()`）。重算规则：events.jsonl 按 gene symbol 聚合所有非测试 event 的 independence_group，去重后 ≥2 组 → supported；0–1 组 → computed。independence_group 字段也同步更新为 "ensembl+oma" 格式。externally_validated 需要独立实验或临床数据（当前全部先验均未达到），本维度不再卡死。

**同源性声明（重要）**。先验等级（prior_bundle grade）与证据投影（evidence_projection.csv 的 status）现在**在构造上同源**——二者均从同一份 events.jsonl 的 independence_group 聚合结果得出，grade 的重算入口（`export_contract_v1.py → build_priors()`）和 projection 的状态判定入口（`project_evidence_from_events.py → _build_row()`）共享同一条 events.jsonl 数据源、同一条 TEST 排除逻辑、同一个 ≥2 独立证据组门限。二者一致**不构成独立验证**——它们只是对同一底层事实的两种投影，不是来自独立通道的交叉确认。真正的独立验证需要来自不同数据源（如 gnomAD allele frequency、临床样本 ctDNA 面板读数）的第二重判定。

### 3.4 维度 4：账本溯源完备性——I/S ≈ 5.29，猜想 4 的阈值已过（TEST01 排除后）

账本三集合共计 172 条账本记录（events 164 + provenance 4 + not_verified 3 + TEST01 测试 1），逐条追溯溯源链的结果列于表 4。

表 4  账本溯源完备性

| 账本集合 | 记录数 | 与 provenance 链匹配数 | 匹配率 |
|---|---|---|---|
| events | 82 | 82 | 100% |
| not_verified | 3 | 3 | 100% |
| provenance | 3 | —（自身即链端） | 100% |
| **合计** | **88** | **85** | **100%** |

账本溯源完备性比值 I/S = 82 / 31 ≈ 2.65（I = 事件实例数，S = 已定义事件规范数）。

来源：`python scripts/ledger_reader.py trace --all-nv` 输出；I/S 计算：事件实例数 / `schemas/` 目录下事件类规范文件数。

**表 4 解读**。3 条 not_verified（NV）声明的溯源链全部完整可追溯，每条 NV 都指向其对应的 provenance 记录，链哈希全部匹配。I/S ≈ 2.65 远高于猜想 4 设定的 0.1 阈值。猜想 4 声称："当 I/S < 0.1 时，系统对未验证声明给出完整溯源链的概率 ≤ 15%"[6]。我们的 I/S ≈ 2.65 远超阈值 0.1，因此该猜想在我们的账本条件下不适用——换句话说，账本的溯源完备性**已经不构成**当前证据链的瓶颈。瓶颈在前面三个维度（独立性、事件类型、先验等级），不在账本本身。

**为什么"账本完备"不等于"证据够了"**。一个常见误区是：只要账本链完整，证据就可信。账本链完整回答的是"这条记录从哪来的"，不回答"这条记录说的对不对"。溯源链 100% 匹配意味着每条事件记录都能追溯到其上游 provenance——但如果 provenance 本身只指向一个单一来源（OMA），溯源链再完整也不能增加证据的独立性。

### 3.5 维度 5：契约实例化——从 0 到 82 行，观察点转移

证据投影表 `evidence_projection.csv` 的行数统计列于表 5。

表 5  契约实例化状态

| 指标 | 值 | 说明 |
|---|---|---|
| 投影表数据行数 | 82 | 1 行表头 + 82 行数据 = 83 行 |
| 基因座上下文实例数 | 0 | 消费者侧 locus_context.jsonl 仍为空 |
| 契约接口门 G6 判定 | PASS | 字段对齐、无 schema 违规 |

来源：`wc -l exports/ctdna_contract_v1/evidence_projection.csv` + `python scripts/interface_gate.py --strict` 输出。

**表 5 解读**。契约实例化在证据投影维度从 0 升到 82 行——这是猜想 5 的关键观察点。猜想 5 声称："若契约在发布后 T 天内保持零实例化状态（0 条基因座上下文、0 条证据投影），则完整采纳概率 P(T) 以指数衰减，半衰期 ≈ 45 天"[7]。我们的证据投影实例化已达 82 行（非零），猜想 5 的前件条件（"零实例化状态"）不再成立——观察点已经转移。但基因座上下文实例仍为 0 行，这意味着契约的另一半尚未被使用，等待 ctdna-modeling consumer 侧产出。

### 3.6 门链全量验证

四个门限自动执行的结果列于表 6。

表 6  门链验证结果

| 门限 | 判定 | 关键指标 |
|---|---|---|
| G4 账本门 | PASS | events=165, NV=3, provenance=4 → 172 records, 无哈希冲突 |
| G5 可复算门 | PASS | 6 个相位中 phase4_driver_trackability=recomputable, 其余 5 个 not_recomputable |
| G6 接口门 | PASS | 字段对齐、82 行投影记录、无 schema 违规 |
| G7 数据政策门 | PASS | blocked=0（6 个 phase 全部无阻断条目） |

来源：逐个执行 `python scripts/{ledger_gate,recompute_gate,interface_gate,data_policy_gate}.py --strict` 输出。

**表 6 解读**。G4–G7 全绿意味着：账本结构本身没问题（G4）、末端相位可独立复算（G5）、契约接口对齐（G6）、数据政策合规（G7）。五个维度的瓶颈集中在**证据本身**（维度 1–3），而非系统工程层面。这也意味着：如果未来能拿到第二独立数据源（gnomAD allele frequency 或 Mutation Signature 分解），把它并入 independence_group 集合，维度 1 和 3 的门限就同时打开——status 可以升 supported，grade 可以升 supported，且账本结构已经就位，不需要改动任何写入或读取逻辑。

---

## 4 讨论

### 4.1 三组审计门限的实质

综合五个维度的审计结果，三个维度（独立性、事件类型、先验等级）构成了一组**必须同时满足**的门限，任何一个不通过都会阻断证据升级：

| 门限 | 审计维度 | 当前状态 | 升级所需 |
|---|---|---|---|
| **门限 A：独立证据组 ≥2** | 独立性来源 | 单一 oma → FAIL | 添加第二数据源（gnomAD / Mutation Signature / 独立实验） |
| **门限 B：事件类型可判定** | 事件类型可判定性 | unknown_event → FAIL | 基因树建树 + presence-absence 面板 + contamination 评估 |
| **门限 C：grade ≥ supported** | 先验强度等级 | computed → FAIL | 通过门限 A 自动解锁（grade 升级的充要条件即门限 A） |

三个门限不是独立的：门限 C 的升级条件完全包含在门限 A 里，所以真正需要关注的是**门限 A 和 B**。门限 A 的代价较低——只需引入一个第二数据源即可解锁；门限 B 的代价极高——需要完整的基因树建树流水线，而这本身又依赖门限 A 的通过（基因树建树需要高质量的同源分组，OMA 数据已满足）。

### 4.2 能报告的量 vs 不能报告的量

当前证据下，临床或实验室报告**能诚实呈现的**：

1. "基因 X 在 N 个跨物种基因组组装中可追踪（trackable=yes）"——这是事实陈述，machine_checked
2. "基因 X 的跨物种同源分组由 OMA v2.1.0 提供，数据来源日期 R-2026-12-17.1"——溯源链可证
3. "该证据当前等级为 candidate，独立证据组 1 组，未通过 ≥2 门限"——诚实呈现现状
4. "该证据的适用范围：eutheria 真兽下纲，不覆盖无胎盘哺乳动物、鸟类、爬行动物等"——适用边界由 prior_bundle 的 applies_to 字段给出
5. "该证据**不可用于**：检出性能声明、患者分类、临床因果推断"——由 prior_bundle 的 not_valid_for 字段给出，全 82 条均为这三项

当前证据下，**不能支撑的声明**（即使研究者想报告也不应报告）：

1. "基因 X 是 ctDNA 检出的好靶点"——"好靶点"需要独立验证数据（门限 C 未通过）
2. "基因 X 在脊椎动物经历了一次基因扩增事件"——需要基因树建树（门限 B 未通过）
3. "基因 X 的某个特定突变是致癌的"——致癌性需要组织特异性、突变类型、功能实验三重证据，跨物种保守性仅能支持"功能约束"这一弱陈述
4. "跨物种保守率 X% 与突变致病性正相关"——这是猜想 1 的内容，尚未验证[4]

### 4.3 为什么当前阴性结果不能被反读

本文审计的结果可以概括为："82 条跨物种可追踪性证据全部停在 candidate / unknown_event / computed 三档，无一升级"。对这个结果的常见误读是：

**误读 1："这说明跨物种证据没用"**。相反，跨物种同源性是驱动基因面板设计的成熟信号[10]——它确实有用，但有用的方式是**筛选候选基因**，而不是**直接支撑临床声明**。筛选候选是面板设计的第一步，支撑声明是临床解读的最后一步，两者之间隔着门限 A 和 B。

**误读 2："账本不够完整"**。账本完备性 I/S ≈ 2.65 已经超过猜想 4 的阈值 0.1，溯源链 100% 匹配。账本结构已经就位，瓶颈不在账本而在证据本身。

**误读 3："只要凑够 82 条就够了"**。82 是当前覆盖的驱动基因数量，不是"足够"的数量。即使你把 820 条、8200 条事件记录都写进账本，只要 independence_group 还是单一 oma，门限 A 就不会通过。**数量不能替代独立性**。

---

## 5 报告规范建议

以下 6 条建议覆盖了临床或实验室报告中呈现跨物种保守性证据的全部关键场景。每条建议明确：必要条件（必须满足什么）、能报告什么、不能报告什么、违反后果。

### 必要条件候选与报告建议 1：独立证据组少于 2 组时，声明不得超出 candidate 等级

**必要条件**：至少 2 个不同的 independence_group 支持同一条声明。
**能报告**："本基因的跨物种同源性由 OMA 提供（independence_group: oma），当前独立证据组数量为 1 组，声明等级为 candidate"。
**不能报告**："本基因是 ctDNA 检出的好靶点"、"本基因的保守性高意味着致病性强"——这些声明隐含 ≥2 独立证据组支持，但实际只有 1 组。
**违反后果**：误导临床医生将计算预测当作已验证结论，可能导致不必要的检测或解读过度。

### 必要条件候选与报告建议 2：事件类型标为 unknown_event 时，不得暗示具体演化事件

**必要条件**：gene_duplication / gene_loss / HGT 等具体 event_type 至少需要基因树建树 + presence-absence 面板 + contamination 评估三项证据，且三者全部通过门限。
**能报告**："本基因在 245 个跨物种组装中可追踪，事件类型为 unknown_event——因缺基因树建树证据，无法判定具体演化事件类型"。
**不能报告**："本基因在脊椎动物分化点发生了一次基因扩增"、"本基因经历了两次拷贝数丢失事件"——这些都是具体演化事件声明，需要的证据我们不具备。
**违反后果**：将观察性陈述伪装成演化事件主张，误导读者以为已有系统发育分析支持。

### 必要条件候选与报告建议 3：不得用保守性等级直接推断突变致病性

**必要条件**：保守性等级只能支持"功能约束"这一弱陈述；要推断突变致病性，还需要突变类型（missense / nonsense / frameshift）、组织特异性表达、功能实验三重证据。
**能报告**："本基因关键位点跨物种保守率 98%，提示该位点有较强功能约束"。
**不能报告**："本位点精氨酸→组氨酸突变致病性高，因其保守率达 98%"——保守率高不等于致病性高（可能该位点保守是因为参与基本代谢而非肿瘤发生）。
**违反后果**：过度简化保守性与致病性之间的关系，可能导致功能模糊的位点被过度解读。

### 必要条件候选与报告建议 4：未检出与阴性必须严格区分

**必要条件**："未检出"指"在本次面板和检测参数下未观察到"，受面板设计、测序深度、输入量共同影响；"阴性"指"目标确实不存在"——这要求充分的测序深度和明确的检出限声明。
**能报告**："本基因在本次面板中未检出目标变异（VAF < 面板标称检出限）"。
**不能报告**："本基因突变为阴性"、"本患者不存在该基因的驱动克隆"——"阴性"隐含了面板的充分覆盖和检出限的明确标定，两者都未满足。
**违反后果**：将技术限制或样本量不足当作生物学阴性结论，可能漏掉真实存在但未被检出的克隆。

### 必要条件候选与报告建议 5：跨平台、跨版本的 VAF 不可换算

**必要条件**：VAF 是检测平台的输出参数，不同平台（Illumina / Ion Torrent / Nanopore）、不同版本（v1 vs v2 面板）、不同输入量（10 ng vs 50 ng）的 VAF 分布不可直接比较。
**能报告**："本次检测使用 Illumina NovaSeq 6000 + 面板 v2.1 + 输入量 25 ng，该条件下 VAF 测量已做平台内部标定"。
**不能报告**："患者 A 在平台 X 的 VAF 0.5% 比患者 B 在平台 Y 的 VAF 1.2% 恶性程度低"——两个平台的 VAF 没有共同计量学锚点。
**违反后果**：跨平台 VAF 比较缺乏计量学基础，可能导致疗效误判。

### 必要条件候选与报告建议 6：比值与肿瘤分数可报告，绝对速率参数不可报告

**必要条件**：跨物种保守性证据可以支撑"该基因座存在于参考集"，但不能支撑"该克隆在肿瘤中的比例"或"该克隆的释放速率"——这两个参数需要临床样本配对（组织 + cfDNA）和时间序列密度（覆盖 ≥2 个清除半衰期）。
**能报告**："本基因座可作为 ctDNA 测序面板的靶位点评审候选，跨物种可追踪性为面板设计提供了保守性锚定"。
**不能报告**："本患者的肿瘤克隆比例为 X%"、"本患者的肿瘤负荷正在以速率 Y 增长"——这些都是绝对参数，当前证据没有计量学锚点。
**违反后果**：将跨物种进化尺度的观察误用于患者个体的时间尺度解读，时间尺度跨越本身就不成立。

---

## 6 局限性与未验证项

### 6.0 测试记录处理（显式排除机制）

账本中存在 1 条测试记录 TEST01（event:trackability:ensembl:TEST01）——它是开发阶段临时写入生产账本的。append-only 账本不可删除，因此采用显式排除机制：

- **ledger_gate 计数**：`is_test_record()` 判定 event_id/record_id 含 TEST 的记录，门限计数（collections dict）自动排除，但哈希链完整性校验（check_chain）仍包含（链不能断）
- **projection**：按 gene 聚合时跳过所有 event_id 含 TEST 的记录
- **ledger_reader**：（已预留 `_is_test()` / `_flag()` 函数，输出时可标 `[TEST]`）
- **prior_bundle 重算**：`export_contract_v1.py` 的 `_load_event_independence_groups()` 聚合时排除 TEST 记录，grade 与 independence_group 不受测试数据影响

今后测试写入必须：（1）在 event_id 中含 TEST 标记，或（2）写入独立测试账本文件（`data/registry/events_test.jsonl` 等），禁止直接写入生产账本。

### 6.1 本审计不能证明什么

以下声明**超出了本文审计范围**，本文不能证明其成立或不成立：

1. **不能证明 gene_duplication / gene_loss / HGT 具体演化事件**——我们只有跨物种同源存在性观察，没有基因树建树证据（NOT_VERIFIED）。
2. **不能证明 ctDNA 检出限与跨物种保守性存在标度关系**——这是猜想 2 的内容，需要临床样本 ctDNA 面板读数，当前读数空缺[5]。
3. **不能证明保守性等级与突变致病性呈线性关系**——这是猜想 1 的内容，需要同种物种群体中 CNV 的选择性移除强度数据[4]。
4. **不能独立复算 6 个相位中的 5 个**——G5 可复算门显示仅 phase4_driver_trackability 可独立复算；phase1–phase3 的不可复算性本身符合猜想 6（依赖链越长可复算概率越低），但该猜想的定量参数（半衰期 ≈ 1.8 跳）仍需更多独立样本验证[11]。
5. **不能声称账本的完整性覆盖未来数据**——当前 82 条 events 覆盖 82 个驱动基因，不代表所有癌症驱动基因都已覆盖；账本是逐步搭建的，不是一次性定义的。

### 6.2 哪些声明仍处于 NOT_VERIFIED

- gene tree 建树流水线（presence-absence 面板 + contamination 评估）——未实现，NOT_VERIFIED
- 第二独立数据源（gnomAD allele frequency / Mutation Signature 分解）——未接入，NOT_VERIFIED
- 临床样本 ctDNA 面板读数——等 ctdna consumer 侧产出，NOT_VERIFIED
- 猜想 2 猜想 3 猜想 5 的定量预测（检出限标度指数 −1/2、契约采纳半衰期 45 天、CNV 选择性移除线性斜率 k ≥ 0.6）——均处于待验证状态

### 6.3 讨论延伸与补充说明

**为什么 evidence_projection 从 0 到 82 行是重要的**。猜想 5 把"零实例化"视为契约采纳概率的半衰期起点。我们的审计结果不只是数字变化——它说明"从纯结构定义到实际数据填充"的转化可以在较短时间内完成，前提是账本写入流水线已就位（ledger_append.py 强制幂等 + 信封 6 字段）。这一观察点对未来消费端的对接提供了锚定参考。

**为什么账本完备 I/S ≈ 2.65 是有用的**。猜想 4 的阈值 0.1 是一个极端下界——"如果连这个下界都达不到，账本大概率不能用"。我们远超这个下界，说明账本结构本身是健康的。这意味着未来当更多事件类型被填充时（gene_duplication 一旦拿到基因树证据就可以写入），账本可以直接接收，不需要改动任何读取或写入逻辑。

---

## 7 结束语

本文从 82 个驱动基因在 245 个跨物种组装中的可追踪性观察出发，审计了这组证据在五个维度上的适用边界。审计结果集中在三个维度（独立性单一、事件类型不可判定、先验等级不足），账本完备性和契约实例化两个维度已通过门限。核心结论是：**跨物种同源性是驱动基因面板设计的有效信号，但不是临床解读的充分证据**——要把 candidate 升为 supported、把 unknown_event 升为具体演化事件、把 computed 升为 externally_validated，分别需要引入第二独立数据源、基因树建树流水线、独立实验验证。本文归纳的三组审计门限和 6 条报告规范为诚实呈现证据提供了可操作的判定流程，同时也明确了哪些声明在当前条件下不应报告。

---

## 数据可用性声明

本审计使用的全部账本数据、prior_bundle、evidence_projection 表均可在仓库中公开获取。账本写入入口为 `scripts/ledger_append.py`（强制信封 6 字段 + 行级哈希链），账本读取入口为 `scripts/ledger_reader.py`。具体路径和复现命令见附录 A。

---

## 致谢

账本系统由项目组内独立账本搭建小组开发，事件维度审计由门链验证流水线自动执行，证据投影由契约导出脚本生成。感谢架构审计小组在证据层级判定标准上的贡献。

---

## 参考文献

[1] Bettegowda C, et al. Detection of circulating tumor DNA in early- and late-stage human malignancies. Sci Transl Med. 2014;6(224):224ra24. doi:10.1126/scitranslmed.3007094.
[2] Phallen J, et al. Direct detection of early-stage cancers using circulating tumor DNA. Sci Transl Med. 2017;9(403):eaan2415. doi:10.1126/scitranslmed.aan2415.
[3] Abbosh C, et al. Phylogenetic ctDNA analysis depicts early-stage lung cancer evolution. Nature. 2017;545(7655):446–451. doi:10.1038/nature22364.
[4] DeepSeek. 跨物种保守性与癌基因拷贝数变异的选择性移除（猜想 1）. 2026. URL: 仓库 docs/conjectures/cross_species_conservation_and_functional_constraint.md.
[5] DeepSeek. 循环肿瘤 DNA 检出限与背景噪声底的尺度关系（猜想 2）. 2026. URL: 仓库 docs/conjectures/ctdna_detection_limit_and_noise_floor.md.
[6] DeepSeek. 溯源账本完备性与未验证声明溯源成功率的关系（猜想 4）. 2026. URL: 仓库 docs/conjectures/ledger_traceability_completeness.md.
[7] DeepSeek. 跨服务契约零实例化后的消费采纳概率衰减（猜想 3/5）. 2026. URL: 仓库 docs/conjectures/interface_contract_minimal_sufficiency.md.
[8] Altenhoff AM, et al. The OMA orthology database in 2018: retrieving evolutionary relationships among all domains of life through richer web and programmatic interfaces. Nucleic Acids Res. 2018;46(D1):D477–D485. doi:10.1093/nar/gkx1019.
[9] Alexandrov LB, et al. Signatures of mutational processes in human cancer. Nature. 2013;500(7463):415–421. doi:10.1038/nature12477.
[10] Letunic I, et al. Interactive Tree Of Life (iTOL): an online tool for phylogenetic tree display and annotation. Bioinformatics. 2007;23(1):127–128. doi:10.1093/bioinformatics/btl529.
[11] DeepSeek. 数据相位可复算性与依赖链长度的指数衰减关系（猜想 6）. 2026. URL: 仓库 docs/conjectures/phase_divisibility_and_recomputability.md.

---

## 附录 A：复现命令与运行配置

以下命令在独立 sandbox 中执行，可复现本文全部数字结果。环境：Python 3.10+, venv 激活。

### A.1 账本三条集合精确条数

```bash
wc -l data/registry/*.jsonl
# 预期输出：events 82, not_verified 3, provenance 3
```

### A.2 events 维度审计（independence_group / event_type / status）

```bash
python3 -c "
import json, collections
et = collections.Counter(); st = collections.Counter(); ig = collections.Counter()
for line in open('data/registry/events.jsonl'):
    d = json.loads(line)
    et[d['event_type']] += 1
    st[d['status']] += 1
    ig[d['evidence'][0]['independence_group']] += 1
print('event_type:', dict(et))   # {'unknown_event': 82}
print('status:', dict(st))        # {'candidate': 82}
print('independence_group:', dict(ig))  # {'oma': 82}
"
```

### A.3 prior_bundle grade 分布

```bash
python3 -c "
import json, collections
d = json.load(open('exports/ctdna_contract_v1/prior_bundle.json'))
print(collections.Counter(p['grade'] for p in d['priors']))
# Counter({'computed': 82})
"
```

### A.4 账本溯源链追溯

```bash
python scripts/ledger_reader.py trace --all-nv
# 预期：exit_code=0，3 条 NV 链全通，每条 provenance chain_sha256 ✅
```

### A.5 I/S 比值计算

```bash
python3 -c "
import json
sv = json.load(open('schemas/SCHEMA_VERSIONS.json'))
S = len(sv['schema_versions'])          # 31 个已定义数据结构规范
I = sum(1 for _ in open('data/registry/events.jsonl'))  # 82 条事件实例
print(f'I={I}, S={S}, ratio={I/S:.3f}')
"
# 预期：I=82, S=31, ratio≈2.645
```

### A.6 evidence_projection 行数

```bash
wc -l exports/ctdna_contract_v1/evidence_projection.csv
# 预期：83（1 表头 + 82 数据行）
```

### A.7 全量门链

```bash
python scripts/ledger_gate.py --strict        # G4
python scripts/recompute_gate.py --strict     # G5
GH_TOKEN="$TOKEN" python scripts/interface_gate.py --strict   # G6
python scripts/data_policy_gate.py --strict   # G7
# 预期：G4-G7 全部 PASS，codes={}
```

### A.8 pytest

```bash
python -m pytest -q --strict-markers
# 预期：144 passed
```

---

## 附录 B：NOT_VERIFIED 登记册摘要

本文审计过程中，以下声明无法找到公开来源验证，标注 NOT_VERIFIED：

| 编号 | 声明内容 | 卡在上游 |
|---|---|---|
| NV-1 | gene_duplication 具体演化事件判定 | 缺基因树建树流水线（presence-absence 面板 + contamination 评估） |
| NV-2 | gnomAD allele frequency 独立数据源 | 未接入 |
| NV-3 | Mutation Signature 分解独立数据源 | 未接入 |
| NV-4 | 临床样本 ctDNA 面板读数 | 等 ctdna consumer 侧产出（contract pin at HEAD 43db8034） |
| NV-5 | 猜想 2（检出限 1/√N 标度）定量验证 | 缺临床样本读数 |
| NV-6 | 猜想 5（契约采纳半衰期 45 天）定量验证 | 零实例化观察点已消失，需 T>45 天新数据 |
| NV-7 | 猜想 1（保守性—选择性移除线性斜率 k ≥ 0.6）验证 | 缺同种物种 CNV 选择性移除强度数据 |
| NV-8 | 猜想 6（依赖链半衰期 L½ ≈ 1.8）独立样本 | 样本量不足（当前仅 6 个相位样本） |
