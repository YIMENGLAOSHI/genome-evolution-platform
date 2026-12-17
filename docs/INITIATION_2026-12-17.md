# 立项文档 · Genome Evolution Platform（跨物种基因演化 + ctDNA 综合研究平台）

**仓库**：`yimeng2026/genome-evolution-platform`（新建空仓，首推于 2026-12-17）
**当前代码版本**：0.2.1（见 `pyproject.toml`）
**Schema**：Genome Evolution 1.0.0（30 份 JSON Schema，见 `schemas/`）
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
- ✅ 30 份 JSON Schema（Draft 2020-12 meta-validation **交付方声称已过**；沙箱未安装 `jsonschema`，未能独立复跑，见 §8）
- ✅ Python 单测 / 集成测：**沙箱 53 passed + 1 skipped**；交付声称 56 passed（差异见 §8）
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
| 30 JSON Schema 语法有效性 | ② executed（本地 parse） | `scripts/validate_release.py` PASS |
| 30 JSON Schema Draft 2020-12 meta-validation | ① source_reported（交付方声称） | `VALIDATION_REPORT.md` 声称 30/30；**本沙箱未装 jsonschema 未能复跑** |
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

## 8. NOT_VERIFIED 清单（逐条，2026-12-17 沙箱）

以下项目在交付文档中出现声称，但**本沙箱未能独立复现**；不代表它们是错的，只代表当前证据级没有到 `machine_checked`：

| # | 声称内容 | 声称来源 | 沙箱实测 | 当前证据级 |
|---|---|---|---|---|
| 1 | `pip install -e ".[test,validation]"` 后 30 JSON Schema Draft 2020-12 meta-validation 通过 | `validation/VALIDATION_REPORT.md`（"30/30 passed, jsonschema 4.26.0"） | 沙箱未装 `jsonschema`；`validate_release.py` 仅 JSON parse（提示 "install genome-evolution-platform[validation] for meta-validation"） | ① source_reported |
| 2 | 单测/集成测 56 passed | `validation/VALIDATION_REPORT.md` | 沙箱 Python 3.13.5 下 **53 passed + 1 skipped**；差 3 条（具体是哪 3 条没跑 / 没在收集清单，需在验证环境对比 pytest collection 详情） | ① source_reported（沙箱复现较低） |
| 3 | Final report "29/29 JSON Schemas meta-valid" / "54 records" | `docs/13_FINAL_REPORT_2026-12-17.md`（0.2.0 文本） | 0.2.1 版本已有 30 schema + 59 records；文档文本未随版本号升级更新 | ① source_reported（文本滞后） |
| 4 | `ctdna-modeling` 远端连接已确认 | `docs/13_FINAL_REPORT_2026-12-17.md` / README | 本轮未对 `ctdna-modeling` 做任何操作；远端 SHA `f7716e06…` 未经本沙箱二次回读 | ① source_reported |
| 5 | 外部程序 provenance runner 已 smoke test | `validation/VALIDATION_REPORT.md` / `docs/13_FINAL_REPORT_2026-12-17.md` | 脚本 `run_tool.py` 存在且结构正确，但本沙箱未调用真实上游工具（Orthofinder/IQ-TREE 等未装）；仅有代码静态检查 | ① source_reported |
| 6 | Snakemake 工作流可跑 | `workflows/Snakefile` + README | 文件存在，但本沙箱未装 snakemake；未做 dry-run | ① source_reported |
| 7 | Live metadata API 抓取是 "真·在线抓取" | 多个文档 | 本沙箱仅验证了**已打包进仓的快照** + 幂等导入；未复现原始抓取那一轮（需要当时的网络条件和 API 响应） | ② executed（针对快照），原始抓取环节仍是 ① source_reported |

以下项目在文档中明确"NOT RUN"，本沙箱不尝试，一律记 NOT_VERIFIED（不做负声称）：

- 全量公共数据库下载（FASTA/FASTQ/raw reads/受控数据）
- OrthoFinder、IQ-TREE、HGTector、SNaQ、HyDe、PGGB 真实大型任务
- 跨物种 event discovery 全景推断
- 临床验证 / 外部验证
- 向 `ctdna-modeling` 远端提交代码或开 PR

## 9. 后续第一步

1. 在一个装了 `jsonschema>=4.21` 的验证环境重跑 meta-validation 和完整 pytest collection，澄清条目 1-2 的差异。
2. 修正 `docs/13_FINAL_REPORT_2026-12-17.md` 的版本/数值滞后（或在新文档里引用 0.2.1 状态），不直接改冻结交付快照。
3. 挑选 Phase 1 的一个小代表面板，在有数据下载能力的环境里走一次真实公网抓取 → 幂等导入 → provenance runner 全链路。
