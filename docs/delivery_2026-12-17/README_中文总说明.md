# 跨物种基因演化 + ctDNA 综合科研平台全量交付包

**交付日期：2026-12-17**  
**研究平台版本：Genome Evolution Platform 0.2.1**  
**Schema：1.0.1（30 个 schema 文件）｜Locus Symbolizer：2.0.0**

## 核心文件

- `跨物种基因演化与ctDNA综合科研平台_全量研究报告_2026-12-17.docx`：10 页可编辑研究/工程审计报告。
- `跨物种基因演化与ctDNA综合科研平台_全量研究报告_2026-12-17.pdf`：同一报告 PDF 阅读版。
- `genome-evolution-platform/`：独立跨物种基因演化研究工程 0.2.1。
- `archives/genome-evolution-platform_0.2.1_2026-12-17.zip`：可单独部署的 0.2.1 工程压缩包（含 live metadata 快照、SQLite registry、代码、schema、测试和文档）。
- `archives/ctDNA_全面推进_可复现研究全量交付包_2026-12-17.zip`：此前完整 ctDNA 历史交付包，含最初上传的项目 ZIP、90 页研究讨论 DOCX 原件、原项目内 15 轮对话记录、提取文本、修复副本、测试、运行日志和旧报告。
- `archives/genome-evolution-platform_0.1.0_2026-12-17.zip`：上一版跨物种工程历史快照。
- `archives/legacy_exports_2026-12-17/`：之前单独交付的 ctDNA 报告、资源 CSV、最初扩展包和上一版整合包快照。
- `links/`：数据资源、软件工程、代表物种、基准问题 CSV。
- `conversation_archive/`：本对话逐轮记录、用户 Locus Symbolizer v1 内容归档、研究决策和交付摘要。
- `FILE_INVENTORY_2026-12-17.md`、`PACKAGE_FILE_MANIFEST.json`、`PACKAGE_SHA256SUMS.txt`：文件清单与逐文件 SHA-256 校验值。

## 本轮实际公开数据捕获

| 数据类 | 数量 | 内容 |
|---|---:|---|
| NCBI Taxonomy | 24 | 物种/菌株/分离株/历史 merged TaxID |
| NCBI Datasets Assembly metadata | 10 | 人、鼠、细菌、古菌、真菌、植物、原生生物、病毒等代表组装 |
| UniProtKB reviewed protein metadata | 20 | *E. coli* reviewed 蛋白元数据，不含 FASTA |
| NCBI Gene metadata observations | 5 | *lacZ*、*TP53*、*Trp53*、*CDC28*、*FLC* |
| SQLite registry | **59** | 上述 24+10+20+5 条记录 |

这些是 2026-12-17 通过公开 API 获取的选定字段 metadata 快照，经过 schema 验证、JSONL 规范化和 SQLite 幂等导入。五条 NCBI Gene 记录的 `chrstart/chrstop` 保留为原始 E-utilities 字段，未做坐标转换，因此不是可直接用于 BED/GFF 的标准化 Gene Instance。详细说明见 `genome-evolution-platform/docs/19_LIVE_DATA_HARVEST_2026-12-17.md`。

## 快速运行

```bash
cd genome-evolution-platform
python -m venv .venv
# Linux/macOS
. .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[test,validation]"
PYTHONPATH=src python -m pytest -q
python scripts/validate_release.py
python scripts/validate_catalogs.py
python scripts/validate_live_harvest.py
python scripts/import_live_harvest.py
python scripts/audit_live_harvest.py
python -m compileall -q src scripts integration/ctdna_modeling
```

## 本地实测

- Python 测试：**56 passed**。
- JSON Schema：**30/30** Draft 2020-12 meta-validation passed。
- 目录检查：28 项数据资源、16 项软件、17 个代表 Taxon、8 类 benchmark。
- Live metadata：Taxonomy 24、Assembly 10、UniProtKB 20、NCBI Gene 5；SQLite 59 条；SHA-256 文件校验通过。
- 合成演示：2 条 synthetic gene instance + 1 条 candidate HGT；由于证据不足，HGT 保留 `candidate_only`。
- Python `compileall`：通过。
- DOCX/PDF：10 页，已逐页渲染和视觉检查。

## 项目结构与分工

- `ctdna-modeling` 继续承担人类癌症、ctDNA、CHIP、测量误差、动力学和临床验证。
- `genome-evolution-platform` 独立承担跨物种身份、基因家族、演化事件、人工构建来源、基因功能、表型和互作研究。
- 两者共享 Taxon/Assembly-scoped gene identity、Locus Symbolizer v2、evidence/provenance 和桥接接口；跨物种注释不能替代患者配对 WBC、临床金标准或实测技术误差。

## 最新 GitHub 审计

本轮通过公开 GitHub 页面重新读取 `https://github.com/yimeng2026/ctdna-modeling` 的 README、main 历史、第三阶段报告和可辨识性实验源码。审计时最新可见提交为 `f7716e06beb34fae2edb9d2dba5dd1ad2dfb3f1f`。第三阶段的重要结论已写入 `genome-evolution-platform/docs/14_REMOTE_CTDNA_REPOSITORY_AUDIT_2026-12-17.md`：原 two-clone Stan D4 491/500 发散；4 行/两个采样日结构的绝对 `k/rS/rR` 不可辨识；SEQC2 汇总表不是位点级技术错误数据，连续 LOD95 点值仍 NOT_VERIFIED。

本轮未向远端写入或推送；已提供独立工程的 Codex/GitHub 发布交接材料。

## 重要边界

本交付是可运行、可测试的研究工程底座，不是全世界所有物种、所有基因和全部演化史的离线镜像。本轮未批量下载所有序列/蛋白组/raw reads，未运行大规模 OrthoFinder、IQ-TREE、HGTector2、SNaQ.jl、HyDe 或 PGGB 任务，也没有真实 HGT/杂交/融合/人工构建发现。受控临床数据、临床外部验证、IRB/DUA 仍未完成。

所有第三方数据和软件需逐项检查 release、license、access class 和再分发权限；受控患者数据不得进入公开仓库或通用 ZIP。

聊天材料包含当前可见消息逐轮记录、用户提交的 Locus Symbolizer v1 内容归档、助手研究/工程结论摘要，以及旧包中的 15 轮原项目记录与 90 页研究讨论原件；另保留此前报告、数据目录和 ZIP 版本。它不是 ChatGPT 账户级完整导出，不包含隐藏后台日志、隐藏推理或平台未提供的历史会话。

## 主要文档

- 跨物种身份/事件/表型模型：`genome-evolution-platform/docs/01_DATA_MODEL.md`、`02_EVENT_ONTOLOGY.md`。
- Locus Symbolizer v2：`genome-evolution-platform/docs/03_SYMBOLIZER_V2.md`、`10_SYMBOLIZER_V2_DECISIONS.md`。
- 数据接入：`genome-evolution-platform/docs/04_DATA_INGESTION.md`、`19_LIVE_DATA_HARVEST_2026-12-17.md`。
- ctDNA 远端审计、桥接、Codex 发布：`genome-evolution-platform/docs/14_REMOTE_CTDNA_REPOSITORY_AUDIT_2026-12-17.md`、`15_CTDNA_PHASE3_BRIDGE_CONTRACT.md`、`16_GITHUB_CODEX_PUBLICATION_HANDOFF.md`。
- 当前能力、测试和未验证状态：`genome-evolution-platform/validation/VALIDATION_REPORT.md`。
