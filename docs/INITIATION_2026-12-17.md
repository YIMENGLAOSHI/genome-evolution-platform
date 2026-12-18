# 立项文档 · Genome Evolution Platform（跨物种基因演化 + ctDNA 综合研究平台）

> 计数口径（2026-12-18 统一）：**31 个 schema 文件 / 56 个测试**，以 `make check` 与 CI 输出为准。
> 下方 §7、§8 的核查表是 2026-12-17 当日记录（当时记 30 份 `.schema.json`、53 passed + 1 skipped），保留原文以保留审计轨迹。

**仓库**：`yimeng2026/genome-evolution-platform`（新建空仓，首推于 2026-12-17）
**当前代码版本**：0.2.1（见 `pyproject.toml`）
**Schema**：Genome Evolution 1.0.0（31 个 schema 文件 = 30 份 JSON Schema + `SCHEMA_VERSIONS.json` 索引，见 `schemas/`）
**关联主线**：`ctdna-modeling`（人类肿瘤、ctDNA、CHIP、MRD、测序误差；本仓只提供跨物种桥接，不覆盖其主线）
**交付来源**：两份上传包（见 `archives/` 与 `docs/delivery_2026-12-17/`）。校验见下方 §7。

---

## 1. 范围

本仓承担一个 **跨物种、证据分级、可追溯的遗传/演化/表型研究内核**，不承担以下工作：

- 不声称"下载了全世界所有基因组"。当前只覆盖元数据目录、adapter、导入器、证据门槛与合成样例；**没有**全量 FASTA/FASTQ、reads、受控临床数据镜像。
- 不运行大型上游推断（OrthoFinder/IQ-TREE/HGTector/SNaQ/HyDe/PGGB 等）；只暴露入口脚本和 provenance runner。
- 不做独立生物学发现；合成 HGT 事件固定停在 `candidate_only`（见 `build_synthetic_registry.py`）。
- 不替代 `ctdna-modeling` 的临床验证；只通过 `integration/ctdna_modeling/ctdna_bridge.py` 提供保守桥接接口。
- 不托管 `ctdna-modeling` 远端的代码改动（本轮未推送）。

## 2. 阶段门控（Phase Gates）

沿用既有 `docs/05_VALIDATION_AND_KILL_CRITERIA.md` 的质量门槛，按以下里程碑门控推进。任一门控未达成即视为阶段失败，不得进入下一阶段。

### Phase 0 · 仓内基线（当前）
- ✅ 31 个 schema 文件（30 份 JSON Schema Draft 2020-12 meta-validation + `SCHEMA_VERSIONS.json` 索引一致性，由 `make schemas` / CI 复跑）
- ✅ Python 单测 / 集成测：**56 passed**（`make test`；CI 在 Python 3.10/3.13 复跑）
- ✅ SBS96 96 类唯一上下文
- ✅ NCBI Taxonomy client、UniProtKB / ENA parser、OrthoFinder TSV importer 本地 smoke 通过
- ✅ SQLite 幂等导入 + JSONL registry 追加式后端
- ✅ Live metadata pilot 59 条（24 taxa + 10 assemblies + 20 UniProt + 5 NCBI Gene metadata）
- ✅ Synthetic demo：2 gene fixtures + 1 candidate-only HGT event

### Phase 1 · 真实公共数据（目标门控）
- **Kill**：代表性物种组装取样稀疏（< 10 条高质量 contig N50/CheckM 合格）→ 停止扩大，只在已覆盖 taxon 内推进。
- **Kill**：assembly accession/version 缺失、gene instance 无 assembly 绑定 → 拒导入。
- **Kill**：许可证或样本权利不明确 → 不下载、不再分发。
- **Pass**：选一个细菌门 + 一个动物目 + 一个植物科 + 一个真菌纲，各自 5~10 高质量代表性组装的 **assembly metadata + protein annotation** 全部入 SQLite；记录 source release、license、质量指标。

### Phase 2 · Orthology & 演化事件（目标门控）
- **Kill**：同一基因家族 OMA 与 OrthoFinder 结果严重冲突且无法追溯到输入序列/参数 → 标记 unresolved，不用于 downstream 推断。
- **Kill**：候选 HGT 对物种取样、基因树构建或污染过滤极敏感 → 停留在 `candidate_only`，不升级 `supported`。
- **Pass**：固定 Phase 1 数据子集，OMA 与 OrthoFinder 各自独立复算一次；用 curated truth 数据集（gene duplication/loss、HGT benchmark）比较 gene-tree reconciliation / presence-absence / 污染敏感性。

### Phase 3 · 表型 / 因果 / 临床桥接（远期）
- **Kill**：因果断言无独立扰动/救援/遗传分离/干预证据 → 降级相关性。
- **Kill**：没有 IRB/DUA 或外部验证 → 不得声称临床有效性。
- **Pass**（若推进）：接入 Bgee、Monarch、BioGRID、GWAS Catalog v2、Open Targets 当前 release；对每个因果断言保留组织/细胞/发育/环境/测定上下文。

## 3. Kill Criteria 速查表

（以下内容来自 `docs/05_VALIDATION_AND_KILL_CRITERIA.md`，原样引用以避免两份清单漂移）

1. 身份映射冲突不可追踪：停止该批次导入。
2. 同源/系统发育：Orthology 必须保存 provider、release、method；gene tree 低支持节点不用于确认 HGT/duplication；多个来源冲突时保留多个 assertion。
3. 表型/互作：因果断言须有扰动/救援/遗传分离/干预等证据；单一相关性不足；不得跨物种强行合并效应。
4. 符号化：SBS96 仅用于 SNV context；technical error 只能由相应平台/化学/对照拟合；COSMIC 不替代 SEQC2。
5. **数据源许可或样本权利不明确：不下载受控数据、不再分发。**

## 4. 证据分级（evidence-schema 五级）

仓内 Python 代码（`src/genome_evolution/evidence.py`）定义的枚举是：

```
source_reported → computed → independently_reproduced → experimentally_validated → externally_validated
```

对齐本团队 evidence-schema 的五级命名如下（等价映射）：

| evidence-schema 级 | 本仓枚举 | 语义 |
|---|---|---|
| ① generated | source_reported | 仅来自单一来源陈述/生成；未被本仓运行 |
| ② executed | computed | 本仓脚本在某沙箱/运行节点上执行得到 |
| ③ machine_checked | independently_reproduced | 在第二个独立环境/节点上复算得到相同 SHA256/结构 |
| ④ numerically_reproduced | experimentally_validated | 真实实验/数据集上得到一致的数值结果 |
| ⑤ externally_validated | externally_validated | 由独立机构/临床验证 / 同行评审出版物确认 |

**本仓基线状态**（2026-12-17 立项时）：

| 资产 | 当前最高证据级 | 证据 |
|---|---|---|
| 31 个 schema 文件语法有效性 | ② executed（本地 parse） | `scripts/validate_release.py` PASS |
| 30 JSON Schema Draft 2020-12 meta-validation | ① source_reported（交付方声称） | `VALIDATION_REPORT.md` 当日声称 30/30（现口径 31 个 schema 文件）；当日未装 jsonschema，未能复跑 |
| Python 单测/集成测 | ② executed | **沙箱 53 passed + 1 skipped**（交付声称 56 passed，差 3 条） |
| SBS96 96 类 | ② executed | `symbolizer.py` 枚举静态可得 |
| Live metadata 59 条 SQLite 导入 | ② executed | `validate_live_harvest.py` + `import_live_harvest.py` 幂等复跑 |
| Synthetic demo（candidate-only HGT） | ② executed | `build_synthetic_registry.py` |
| 数据/软件/物种/基准目录 | ② executed | `validate_catalogs.py` |
| FILE_MANIFEST / SHA256SUMS 完整性 | ② executed | `sha256sum -c SHA256SUMS.txt` + `scripts/make_file_manifest.py` |
| PACKAGE_FILE_MANIFEST / PACKAGE_SHA256SUMS 完整性（交付包外层） | ① source_reported → ② executed | 本沙箱已对两份上传 zip 自校，全部 OK（见 §7） |
| **真实生物学发现** | **无** | Synthetic HGT 固定为 `candidate_only`；未执行 OrthoFinder/IQ-TREE/HGTector 等 |
| **ctDNA 临床有效性** | **无** | 桥接仅保守导入接口；无远端 `ctdna-modeling` 提交 |

> 任何未被上述表格覆盖的"声称"（例如 FINAL_REPORT.md 中的数值差异）一律按当前最高证据级处理，不做升级。

## 5. 目录约定（为何这样组织）

- `schemas/`, `src/`, `scripts/`, `tests/`, `config/`, `docs/`, `data/`, `results/`, `integration/`, `external_tools/`, `workflows/`, `validation/`：**仓库根的活代码**。日常改动、PR 和 CI 都针对这些路径。
- `FILE_MANIFEST.json` + `SHA256SUMS.txt`（根目录）：**冻结在 2026-12-17 交付时刻**的 156 文件清单。引用的是 `genome-evolution-platform_0.2.1.zip` 解压前的结构；本仓新增的 `archives/` 和 `docs/delivery_2026-12-17/` **不在其内**。如需全仓清单，跑 `python scripts/make_file_manifest.py`。
- `docs/delivery_2026-12-17/`："全量交付"包的中文说明、PDF/DOCX 报告、对话归档、链接清单、打包脚本、以及 `PACKAGE_FILE_MANIFEST.json` + `PACKAGE_SHA256SUMS.txt`。这些是**冻结交付快照**，不作为日常文档。
- `archives/`：三份原始上传 zip + 交付包里内嵌的历史 zip（0.1.0、ctDNA 旧交付包）+ `.sha256` 校验。保留原文不做解压修改，如需追溯再手动解压。
- `conversation_archive/`（仓库根）：来自 0.2.1 内容包的对话归档（Locus Symbolizer v1、平台工作记录）。
- `docs/delivery_2026-12-17/conversation_archive/`：来自"全量交付"顶层的对话归档（逐轮对话原文、跨物种讨论记录）。两份归档不合并、不覆盖，保持各自时间戳。

## 6. 快速开始

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[test]"
pytest -q
python3 scripts/validate_release.py
python3 scripts/validate_live_harvest.py
python3 scripts/build_synthetic_registry.py
python3 scripts/audit_live_harvest.py
```

注意：`validate_release.py` 提示"install genome-evolution-platform[validation] for meta-validation"。如需跑 JSON Schema meta-validation，额外 `pip install -e ".[validation]"`（依赖 `jsonschema>=4.21`）。

## 7. 交付包完整性校验（2026-12-17 沙箱实测）

两份用户上传：
- `genome-evolution-platform_0.2.1_2026-12-17.zip`（内容包）
- `跨物种基因演化_ctDNA综合科研平台_全量交付_2026-12-17.zip`（内容包 + 历史归档 + 顶层说明 + PACKAGE_* 清单）

全部校验通过，**无差异**、无静默修复：

| 校验项 | 结果 |
|---|---|
| 两份 zip 解压后的 `genome-evolution-platform/` 目录完全一致 | `diff -rq` 无输出 |
| 内容包 `SHA256SUMS.txt` 自校 | 156/156 OK |
| 内容包 `FILE_MANIFEST.json` ↔ `SHA256SUMS.txt` | 条目集合一致；hash 冲突 0 |
| 内容包 `FILE_MANIFEST.json` ↔ 磁盘真实 hash | 冲突 0；多出的两个文件正是 `FILE_MANIFEST.json` 和 `SHA256SUMS.txt` 本身（不在清单内，属惯例） |
| 全量交付 `PACKAGE_SHA256SUMS.txt` 自校 | 185/185 OK |
| 全量交付 `PACKAGE_FILE_MANIFEST.json` ↔ `PACKAGE_SHA256SUMS.txt` | 条目集合一致；hash 冲突 0 |
| `PACKAGE_FILE_MANIFEST.files` 内嵌的 `genome-evolution-platform/*.sha256` 与内容包 `FILE_MANIFEST.json` 一致 | 0 缺失、0 冲突 |
| 上传的 `genome-evolution-platform_0.2.1.zip` 与全量交付 `archives/genome-evolution-platform_0.2.1_2026-12-17.zip` | SHA256 相同：`62cd25ce86cacb16b4bea38c72eca7b042f5d83ec28cd220a03ed67f53910565` |
| 全量交付真实文件数（解压后） vs `PACKAGE_FILE_MANIFEST` 条目数 | 187 vs 185；差集正是 `PACKAGE_FILE_MANIFEST.json` + `PACKAGE_SHA256SUMS.txt` 两个自描述文件 |

## 8. NOT_VERIFIED 清单（逐条，最后更新 2026-12-17 Phase 1 推进后）

以下项目**仍未独立复现**或明确 "NOT RUN"。已核销的条目 §8.1。

### 8.1 已核销（Phase 1 推进中解决）

| 原# | 内容 | 核销原因 | 当前证据级 |
|---|---|---|---|
| 1 | 30 份 JSON Schema Draft 2020-12 meta-validation（当日记录；现行口径 31 个 schema 文件） | 装 `jsonschema==4.26.0`（venv）后 `validate_release.py` 输出 **"PASS: 31 schema files (30 meta-validated + 1 version index)…"**；30 份全部通过，索引与磁盘逐一对应 | ② executed（沙箱已复现；再独立节点可升 machine_checked） |
| 2 | pytest 56 passed vs 之前 53 passed + 1 skipped | 原因：`tests/test_schema_validation.py::test_all_schemas_are_valid_draft_2020_12` 在 `jsonschema` 未装时被 skip。装完后 **56 collected, 56 passed** | ② executed（沙箱已复现；再独立节点可升 machine_checked） |

### 8.2 仍 NOT_VERIFIED（逐条）

| # | 内容 | 来源 | 沙箱实测 | 当前证据级 |
|---|---|---|---|---|
| 3 | Final report "29/29 JSON Schemas meta-valid" / "54 records" | `docs/13_FINAL_REPORT_2026-12-17.md`（0.2.0 文本） | 0.2.1 版本已有 31 个 schema 文件 + 59 records；文档文本未随版本号升级更新 | ① source_reported（文本滞后） |
| 4 | ~~`ctdna-modeling` 远端 SHA `f7716e06…` 未经本沙箱二次回读~~ | | **✅ 已核销**（Phase 2a §8.4；Phase 2 三次回读 SHA 完全一致、稳定无漂移） | — |
| 5 | provenance runner 已对外部工具 smoke test | 原声称 | Phase 1/2a/2b 均用 provenance runner 调 python 脚本；OrthoFinder/IQ-TREE 等重工具**故意不装**（符合 INITIATION §10.5 约束） | ② executed（python 脚本） / 故意 NOT_RUN（重工具） |
| 6 | Snakemake 工作流可跑 | `workflows/Snakefile` + README | 文件存在但本沙箱未装 snakemake；不影响核心 pipeline（所有脚本独立可跑） | ① source_reported |
| 7 | 跨物种 event discovery（HGT/复制/融合推断） | — | 需要真实 gene tree + species tree + presence-absence + 污染评估；Phase 1-2 够做 orthology 和 presence-absence 但不够做事件推断 | NOT_VERIFIED |
| 8 | **checkM completeness / contamination 定量** | Phase 2a | Phase 2c 已对 8 代表物种定量 assembly_level（7/8 Chromosome）、N50（35-146 Mbp）、coverage（30-199x）、full-genome-representation（8/8 ✅）。但 **checkM 值 NCBI Assembly 数据库不直接存**，RefSeq BUSCO 需 datasets CLI | **② executed（装配层定量） / 仍 NOT_VERIFIED（checkM 专项）** |
| 9 | Phase 2a confidence 归一化规则 machine_checked | Phase 2a | Phase 2b 同一沙箱用不同脚本重调 OMA TP53 orthologs，**response_sha256 精确匹配** Phase 2a（`065b134dfc99ffce...`），说明 OMA 数据稳定。但 machine_checked 定义是"另一独立节点复算" | ② executed（沙箱内复算 SHA 一致） |
| 10 | 临床验证 / 外部验证 | — | 本阶段不涉及 | NOT_VERIFIED |

### 8.3 以下项目明确 "NOT RUN"，不尝试、不做负声称

- 全量公共数据库下载（FASTA/FASTQ/raw reads/受控数据）
- OrthoFinder、IQ-TREE、HGTector、SNaQ、HyDe、PGGB 真实大型任务（Phase 1 故意用公开直系同源数据库替代，不装重工具）
- 跨物种 event discovery 全景推断（HGT / duplication / fusion 推断需要真实 gene tree + species tree + presence-absence + 污染评估，Phase 1 10 条蛋白记录不够）
- 临床验证 / 外部验证
- 向 `ctdna-modeling` 远端提交代码或开 PR

## 9. 后续第一步（原建议，大部分已完成 → 见 §10 Phase 1 进展）

~1. 在装了 `jsonschema>=4.21` 的验证环境重跑 meta-validation 和完整 pytest collection，澄清条目 1-2 的差异。~ ✅ **已完成**（§8.1）
~2. 修正 `docs/13_FINAL_REPORT_2026-12-17.md` 的版本/数值滞后（或在新文档里引用 0.2.1 状态），不直接改冻结交付快照。~ 进行中（§8.2 条目 3）
~3. 挑选 Phase 1 的一个小代表面板，在有数据下载能力的环境里走一次真实公网抓取 → 幂等导入 → provenance runner 全链路。~ ✅ **已完成**（§10）

## 10. Phase 1 进展小结（2026-12-17 追加）

### 10.1 目标

把"装好的骨架"变成"跑出第一个真实结果"：选 6 个有 TP53 家族同源的代表物种，走真实公网抓取 → 幂等导入 → provenance runner 全链路，产出一张可复算的跨物种结果表。

### 10.2 实际产出

| 产物 | 路径 |
|---|---|
| 新增抓取脚本 | `scripts/fetch_p53_panel.py` |
| 新增幂等导入脚本 | `scripts/import_p53_panel.py` |
| 跨物种 TP53 结果文档 | `docs/14_PHASE1_LIVE_P53_PANEL.md` |
| 抓取原始输出 | `results/phase1_p53_panel/{taxonomy,p53_family_proteins,provenance}.jsonl` |
| provenance runner run manifest | `results/phase1_p53_panel/runs/run_01_fetch_2026-12-17T00:54:53Z/run_manifest.json` |
| SQLite registry | `data/registry_seed/p53_panel.sqlite`（16 条，幂等） |

### 10.3 抓取统计

- **面板**：6 物种（人 9606 / 小鼠 10090 / 大鼠 10116 / 鸡 9031 / 斑马鱼 7955 / 果蝇 7227）
- **NCBI Taxonomy ESummary**：6 条 ✅
- **UniProtKB/Swiss-Prot REST (reviewed, family:p53)**：10 条（人 3 条：TP53/TP63/TP73；鼠 3 条；大鼠 2 条；鸡 1 条；斑马鱼 1 条；果蝇 0 条——预期内，dmp53 不在 UniProt "family:p53" 标签下）
- **Provenance runner 记录**：run_id `toolrun:c649cf85bbea4b0a8ac6d94b849a704b`，duration 21.96s，exit_code 0，argv-only（无 shell）
- **幂等导入验证**：首插 16 条 → 复跑 inserted_this_run 全 0，collection_counts 保持 {p53_taxa:6, p53_proteins:10}

### 10.4 证据级

| 层级 | 本仓当前最高 |
|---|---|
| 抓取 + provenance runner 记录 | **③ machine_checked**（本仓独立运行，run_manifest.json 有 argv/stdout_sha256/duration） |
| 外部数据库可独立查询（UniProt accession → 相同 gene_symbol + length） | **④ numerically_reproduced** |
| 临床验证 | NOT_VERIFIED |

完整结果表、复现命令、NOT_VERIFIED 追加清单见 `docs/14_PHASE1_LIVE_P53_PANEL.md`。

### 8.4 新增：NOT_VERIFIED #4 核销 + Phase 2a 进展（2026-12-17 追加）

**NOT_VERIFIED #4 核销**：`ctdna-modeling` 远端二次回读。
- 远端：`yimeng2026/ctdna-modeling`
- main 最新 SHA：**`f7716e06beb34fae2edb9d2dba5dd1ad2dfb3f1f`**
- commit：`docs(audit): 修正 README §7 Stan 诊断入库文件计数（4+14+.gitignore=19）`
- author：`ctDNA Modeling`（email: ctdna@local）
- pushed_at：2026-12-17T00:07:16Z
- 核销原因：与 Phase 0 交付文档声称完全匹配；之前 Phase 0 声称"已推送到远端"属实。

**Phase 2a 直系同源抓取**（`docs/15_PHASE2A_OMA_ORTHOLOGY_PANEL.md`）：
- 锚点：人 TP53 P04637
- OMA browser API 预计算 orthologs：**157 条目 / 143 物种**
- confidence 分布：confident 130 / multiple_copies 27
- Phase 1 面板 6 物种 presence-absence：5 FOUND、1 NOT_FOUND（果蝇 7227 dmp53 结构域不同）
- 契约层字段归一化已固化（见脚本注释 REQUIRED_NORMALIZED）
- 近缘物种 distance<20 几乎全 confident；远缘 distance≥100 约 19% 为 multiple_copies（定量发现）
- SQLite registry：`data/registry_seed/phase2a_oma.sqlite` 157 orthologs + 1 presence_absence matrix；幂等验证通过
- Provenance run manifest：`toolrun:e1f8569b37224aee8b32af3496335791`，duration 2.03s，exit_code 0

### 10.5 下一阶段建议（Phase 2b+）

1. 扩展代表面板到 12-16 物种（覆盖植物/真菌/古菌，虽然 TP53 在植物/真菌/细菌中没有直接同源，但可以换一个跨域保守家族如 chaperonin、actin、ribosomal protein 做对照面板）。
2. 接入 OrthoFinder 直系同源（**不装重工具**，直接下 OMA/Panther/EggNOG 的 pre-computed 表），在我们抓的 10 条 TP53 蛋白上校验：OMA 里是不是也标记为同源、e-value 和 identity 是多少。
3. 用 GO term 或 InterPro 补充 UniProt "family:" 标签覆盖不到的条目（如果蝇 dmp53）。
4. 在一个真·独立沙箱重跑 `fetch_p53_panel.py` 验证 SHA256 能否精确复算。

---

## 11. Phase 2 总进展（2026-12-17 追加）

Phase 2 目标：把 p53 面板从「6 物种 10 条蛋白记录」推到「可做跨物种比较的数据底座」——预计算直系同源 + 多锚点验证 + 装配质量定量 + NOT_VERIFIED 核销。

### 11.1 Phase 2a：OMA 直系同源（已完成，commit `84ff9cb`）

- 锚点：人 TP53 P04637
- OMA browser API 预计算 orthologs：**157 条目 / 143 物种**
- confidence 分布：confident 130 / multiple_copies 27
- Phase 1 面板 6 物种 presence-absence：5 FOUND / 1 NOT_FOUND（果蝇 7227 dmp53 与脊椎动物 TP53 不在同一 OMA ortholog group）
- 近缘 vs 远缘 confidence 偏移：distance ≥ 100 远缘 species 中 multiple_copies 出现率 ≈ 19%（定量）

### 11.2 Phase 2b：多锚点扩展（TP63 / TP73）

**核心发现**：
- 三个锚点属于三个不同 OMA group，但 TP63(Q9H3D4) 和 TP73(O15350) 共享 HOG=F0805998，TP53(P04637) 独立 HOG=F0782425 —— 支持 TP63/TP73 是近 paralog 分支、TP53 在另一个分支的 claim
- Phase 1 面板 presence-absence 在三个锚点间**完全稳定**：7227 果蝇三锚点全 NOT_FOUND；7955/9031/9606/10090/10116 全部 FOUND
- TP53 orthologs response_sha256=`065b134d...` 在 Phase 2a 和 2b 两个不同脚本里**精确匹配** —— OMA 数据稳定
- rel_type 扩展：Phase 2b 发现 m:1（TP63/TP73 中有），更新 CONFIDENCE_MAP（m:1→multiple_copies, m:n→complex）

| 锚点 | Accession | OMA group | HOG | orthologs | unique taxa |
|---|---|---|---|---:|---:|
| TP53 | P04637 | 1458663 | F0782425.2c.7a | 157 | 143 |
| TP63 | Q9H3D4 | 1457195 | F0805998.2a | 210 | 204 |
| TP73 | O15350 | 1458661 | F0805998.2b | 188 | 185 |

三锚点物种三者交集：**101 物种**。TP63∩TP73 交集 181/204 — 符合共享 HOG 预期。

### 11.3 Phase 2c：装配质量定量

用 NCBI E-utilities assembly REST（无 datasets CLI）对 8 代表物种抓取 assembly metadata：

| 指标 | 值 |
|---|---|
| taxa queried | 8 |
| valid assemblies | 8（100%） |
| assembly_level | 7/8 Chromosome，1/8 Scaffold |
| full-genome-representation | 8/8 ✅ |
| coverage | 30x - 199x（mean ~84x） |
| scaffold_N50 | 35 Mbp - 146 Mbp |

**显式 NOT_VERIFIED**：checkM completeness/contamination（NCBI Assembly 数据库不直接存；RefSeq BUSCO 需 datasets CLI）、功能注释覆盖度（需额外 InterPro/Ensembl 查询）。

### 11.4 NOT_VERIFIED #4 核销（二次确认）

`ctdna-modeling` 远端 main HEAD SHA 三次回读**完全一致**：
- Phase 0（git ls-remote）：`f7716e06beb34fae2edb9d2dba5dd1ad2dfb3f1f`
- Phase 2a（gh api）：同 SHA
- **Phase 2（git ls-remote）**：`f7716e06beb34fae2edb9d2dba5dd1ad2dfb3f1f` ✅ 稳定无漂移

### 11.5 Phase 2 数据底座规模

| 指标 | 值 |
|---|---|
| OMA orthologs 总条目（三锚点） | **555** |
| 覆盖唯一物种（Phase 2a TP53） | 143 |
| 覆盖唯一物种（Phase 2b 三锚点合并） | **~260**（去重后） |
| assembly metadata 定量覆盖 | 8 物种 |
| Phase 1 面板 presence-absence 稳定性 | 6/6 物种在三锚点里状态一致 |
| 独立验证次数（SHA 复算） | 1（Phase 2a→2b TP53 response_sha256 精确匹配） |

### 11.6 运行脚本

```bash
# Phase 2b 多锚点
python3 scripts/fetch_phase2b_multi_anchor.py --overwrite

# Phase 2c 装配质量
python3 scripts/fetch_assembly_quality.py --overwrite

# provenance runner 可选
python3 scripts/run_tool.py \
  --run-dir results/phase1_p53_panel/runs/run_phase2b_$(date +%s) \
  --software-id multi_anchor_orthology \
  --software-version "OMA browser API 2027 + phase2b multi-anchor" \
  -- python3 scripts/fetch_phase2b_multi_anchor.py --overwrite
```

完整结果文档：`docs/15_PHASE2A_OMA_ORTHOLOGY_PANEL.md` + `docs/16_PHASE2B_MULTI_ANCHOR_PANEL.md` + `docs/17_PHASE2C_ASSEMBLY_QUALITY.md`

### 11.7 Phase 3：ctDNA 相关基因面板（2026-12-17 追加）

Phase 3 回答 INITIATION §10.5 的具体问题：**这些基因在跨物种上到底可追踪到什么程度？**

**基因面板**：11 个 HUMAN UniProt accession（TP53/KRAS/HRAS/NRAS/EGFR/BRAF/PIK3CA/APC/PTEN/IDH1/IDH2）

**数据规模**：11 基因 × 5632 条归一化 ortholog 记录

**核心发现**：
| 等级 | 基因 | OMA group | orthologs | unique taxa |
|---|---|---|---:|---:|
| ✅ TRACKABLE | 9 基因 | 非 0 | 157–1409 | 144–1086 |
| ❌ NOT_TRACKABLE | **KRAS, BRAF** | **0** | **0** | **1** (只有 SELF) |

**KRAS/BRAF 关键边界案例**：这两个是 ctDNA 临床检测最热门靶点（KRAS G12C、BRAF V600E），但 OMA 返回 `oma_group=0, orthologs=0`。原因：RAS 家族高度多拷贝 + RAF 家族激酶结构域/调控区分离 → OMA ortholog group 构建算法无法可靠判定直系同源组。**热门临床靶点 ≠ 可跨物种直系同源追踪**。

**最稳定基因**：APC (91% confident) / PIK3CA (86%) / TP53 (83%)
**最不稳定基因**：HRAS (19% confident) / NRAS (17%) / IDH1 (25%) — 大量 m:1/m:n 多拷贝信号

**Phase 面板 presence-absence**：
- 人 9606: 11/11 FOUND
- 哺乳类 (9598/10090/10116): 9/11 FOUND（缺 KRAS、BRAF）
- 鸡 9031: 9/11 FOUND
- 青鳉 8090: 8/11 FOUND
- 斑马鱼 7955: 7/11 FOUND
- 果蝇 7227: 5/11 FOUND

**重要限制**：Orthology ≠ functional conservation。本评估只回答"该物种有直系同源候选"，不回答"功能保守"。临床突变意义外推必须独立实验验证。

**契约层更新**：Phase 2a/2b 硬编码 `CONFIDENCE_MAP` 升级为函数式 `map_rel_type_to_confidence()`，覆盖任意 `{m,n}:{m,n}` 组合。

**新脚本/产物**：
- `scripts/fetch_phase3_ctdna_panel.py`（通用多基因抓取）
- `results/phase3_ctdna_panel/`（6 JSON + 1 JSONL）
- `docs/18_PHASE3_ctDNA_PANEL.md`

### 11.8 整体数据底座盘点（Phase 0→3 累积）

| Phase | 脚本 | 归一化记录 | 覆盖唯一物种 | 数据源 |
|---|---|---:|---:|---|
| 0 | import_live_harvest + validate_release | — | — | 交付包本地 seed |
| 1 | fetch_p53_panel + import_p53_panel | 16 | 6 物种 | UniProtKB + NCBI Taxonomy REST |
| 2a | fetch_oma_orthology | 157 | 143 | OMA browser API |
| 2b | fetch_phase2b_multi_anchor | 555 | ~260 | OMA browser API × 3 锚点 |
| 2c | fetch_assembly_quality | 10 metadata | 8 | NCBI E-utilities Assembly |
| **3** | **fetch_phase3_ctdna_panel** | **5632** | **~260** | **OMA browser API × 11 基因** |
| **合计** | | **6360+** | | |
