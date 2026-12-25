# Genome Evolution Platform（跨物种基因身份、演化事件与表型研究平台）

> [!NOTE]
> **📌 仓库状态** · 🟢 活跃 · `Python` · 最近推送 2026-12-24 · 提交历史见 [commits](https://github.com/YIMENGLAOSHI/genome-evolution-platform/commits/main) · **医学与生命科学**
> 🏠 [账户主页](https://github.com/YIMENGLAOSHI) ｜ 🗂 [全目录 garden-index](https://github.com/YIMENGLAOSHI/garden-index) ｜ 📜 [运营登记 garden-registry](https://github.com/YIMENGLAOSHI/garden-registry)

<!-- VERSION:auto -->
**版本：1.0.0 · 研究原型 · 2026-12-17**
<!-- /VERSION:auto -->

本工程在现有 `ctdna-modeling` 癌症分支之外建立跨物种研究内核。目标不是声称“下载了全世界所有基因”，而是建立可扩展、来源可追溯、证据分级、可验证的生命遗传信息注册和演化事件研究体系。

## 数据许可：仓库 public ≠ 数据可再分发

本仓库代码与文档公开，但**数据不等于可再分发**：

- 每个 release 声明 `release_scope: in_repo_only` —— 数据仅供本仓研究复现，不随 release 对外分发。
- OMA 同源数据受 [NOTICE.md](NOTICE.md) 约束（research-use only，不得再分发）；本仓 `results/` 中的 OMA 派生聚合结果同样适用。
- 判定由 `scripts/data_policy_gate.py`（G7）按 `schemas/license_matrix.json` 的三维矩阵执行：许可 × 访问级别 × 使用范围，**default deny**，`controlled`（患者级 / 受控访问）一律拒收。
- 受控或患者级原始材料不得进入 `results/`；`archives/` 保持只读、不随发布产物公开（Pages 仍 BLOCKED）。

## 本轮交付范围

- Taxon、Assembly、Gene Instance、Gene Family、Orthology Assertion 的身份规则和 JSON Schema。
- Evolutionary Event Ledger：复制、丢失、融合、分裂、HGT、杂交、渐渗、多倍化、内共生转移、病毒重组/重配、人工构建和基因编辑。
- 证据与数据来源 provenance：来源、版本、许可、访问级别、SHA-256、独立性分组。
- 基因—表型、基因调控、蛋白物理互作、遗传互作等关系校验；因果断言与相关断言严格分离。
- Locus Symbolizer v2：完整 SBS96 规则、未知注释显式保留，技术、基因组、调控、进化上下文拆分；动态克隆/CHIP/CN/multiplicity 不再冒充固定 locus 属性。
- 分页式 NCBI Taxonomy、UniProtKB 和 ENA metadata adapters；NCBI Datasets assembly metadata 脚本；GTDB/NCBI taxonomy crosswalk assertions；OrthoFinder Orthogroups TSV 导入器；追加式 JSONL Registry 与 SQLite 幂等后端。
- **2026-12-17 live metadata pilot**：24 条 Taxonomy/strain/isolate/merged-ID 记录、10 条 NCBI Datasets assembly metadata、20 条 reviewed UniProtKB 蛋白 metadata、5 条跨细菌/动物/真菌/植物的 NCBI Gene 元数据观察；已规范化并导入 SQLite（59 条），无 FASTA/reads/受控临床数据。
- 代表性数据源和上游软件目录、许可检查策略、工作流骨架。
- 与 `ctdna-modeling` 的桥接约定，不覆盖原癌症主线；增加无 shell 的第三方程序运行器，记录输入 SHA-256、软件版本、运行参数和 stdout/stderr。

## 快速开始

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.lock        # pytest + jsonschema + ruff（锁定版本）
make check                              # = ruff + pytest + schema 校验
pytest -q
python scripts/validate_release.py
python scripts/build_synthetic_registry.py
python scripts/validate_live_harvest.py
python scripts/import_live_harvest.py
python scripts/audit_live_harvest.py
```

CI（GitHub Actions，`.github/workflows/ci.yml`）在 Python 3.10 / 3.13 上依次执行
G0 环境 → G1 `schema_gate.py --strict`（C1–C9）→ G1b 清单 → G2 pytest（收集数 ≥ `tests/BASELINE_COUNT`）
→ G3 `ruff check` + `ruff format --check`。
计数口径以 CI 输出为准，不在文档里写死：schema 以 `SCHEMA_VERSIONS.records` 与目录的双向比对为准，
测试数以下限文件 `tests/BASELINE_COUNT` 为准。

不安装任何额外包也可以运行核心方法：

```bash
PYTHONPATH=src python -m genome_evolution.cli validate-gene-jsonl examples/genes.synthetic.jsonl
PYTHONPATH=src python -m genome_evolution.cli symbolize-locus --json '{"genome_build":"GRCh38","assembly_accession":"GCF_000001405.40","taxon_id":"9606","sequence_id":"chr1","position_1based":101,"ref":"C","alt":"T","trinucleotide_context":"ACG","repeat_status":"unknown"}'
```

## 重要科学约束

1. 基因实例 ID 必须绑定物种、基因组组装、来源 namespace 和 provider gene ID；gene symbol 不是全球唯一 ID。
2. gene、transcript、protein、gene family 是不同实体；orthology 是带方法/版本的断言，不是同名推断。
3. 基因树和物种树不一致不等于 HGT。必须检查基因复制/丢失、ILS、污染、组装质量、物种取样和移动元件证据。
4. 基因融合、肿瘤嵌合转录本、杂交、渐渗、病毒重组、病毒重配和人工构建是不同事件类型。
5. 人工构建来源不能仅凭序列相似性断言；必须有登记/论文/构建记录等直接 provenance。
6. 观察相关性不能自动升级为因果；必须保留实验类型、组织、细胞、发育阶段和环境上下文。
7. COSMIC SBS96 描述生物学突变上下文，不是平台技术错误率。技术误差必须由对应平台和阴性对照实测。
8. 未知注释必须保留 unknown/null，不能默认 false/non-repeat/high-map。
9. 许可未知或受控访问数据不得打包再分发。

## 数据库接入策略

P0：NCBI Taxonomy/Datasets、GTDB、OMA、eggNOG、OrthoFinder、IQ-TREE、UniProt、Gene Ontology。

P1：Ensembl Compara、Bgee、Monarch、BioGRID、GWAS Catalog v2、Open Targets current release、HGTector2、SNaQ.jl、HyDe、PGGB、ICTV、SynBioHub。

本工程包含 28 项数据/知识资源目录、16 项上游软件目录、17 个代表性 Taxon 启动面板和 8 类基准问题；只包含 metadata catalog、schema、adapter 和 synthetic fixtures，不包含全量序列数据库或受控人类数据。先下载元数据，再按研究问题选择性拉取序列和 raw reads。

## 与 ctdna-modeling 的关系

`integration/ctdna_modeling/` 定义了保守桥接接口。跨物种同源关系/功能注释只能作为生物学先验或注释，不能代替患者配对 WBC、临床金标准或独立验证。远端 GitHub 仓库没有在本轮被修改；应先通过 GitHub 连接器建立分支/PR，再合并。

## 相关仓库

- [YIMENGLAOSHI/ctdna-modeling](https://github.com/YIMENGLAOSHI/ctdna-modeling)：ctDNA 定量可解释性审计主仓。本平台消费其**基因清单与符号化规范**（11 个基因 + `Locus Symbolizer v2` 字段语义），不读取其 `results/` 下的任何结果文件，也不复制 `results/phase3` 原始分片；桥接代码见 `integration/ctdna_modeling/`。

## 目录

- `schemas/`：机器可读 JSON Schema
- `src/genome_evolution/`：可运行核心代码
- `tests/`：回归测试
- `examples/`：明确标记的合成样例
- `results/`：Phase 1–4 实算产物，按 phase 分目录 + `run_manifest.json`，汇总在 `release.json`（`make results` / `make results-check`）
- `data/`：仅存输入与种子（live harvest、registry seed）；Phase 结果已迁往 `results/`，旧路径映射见 `data/README.md`
- `config/`：数据源、软件、代表物种和基准面板目录
- `docs/`：身份规则、事件证据、symbolizer、数据接入、验证、路线图、前沿文献
- `integration/ctdna_modeling/`：ctDNA 桥接接口
- `external_tools/`：上游浅克隆脚本，需逐项审查许可证
- `workflows/`：可选 Snakemake 工作流骨架

## 项目状态

本轮实现并测试了 31 个 `*.schema.json`（全部通过 Draft 2020-12 meta-validation，另有 `SCHEMA_VERSIONS.json` 版本索引与磁盘文件逐一比对）、JSONL/SQLite registry、事件证据门槛、SBS96、OrthoFinder 表格导入器、NCBI Taxonomy 元数据客户端、实际公开 metadata pilot（Taxonomy 24、Assemblies 10、UniProtKB 20、NCBI Gene metadata 5；SQLite 共 59 条）和合成登记 demo。没有在本机批量下载全球基因组、没有运行大规模 OrthoFinder/IQ-TREE/HGT 推断，也没有远端提交。详见 `validation/VALIDATION_REPORT.md`。当前自动测试以 `validation/VALIDATION_REPORT.md` 为准；并不代表上游全量计算或生物学发现已经验证。
