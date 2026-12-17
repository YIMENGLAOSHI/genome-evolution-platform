# 全量交付文件清单与范围（2026-12-17）

## 根目录核心交付

- `README_中文总说明.md`：项目、研究状态、运行方法和数据边界总说明。
- `跨物种基因演化与ctDNA综合科研平台_全量研究报告_2026-12-17.docx`：10 页可编辑报告。
- `跨物种基因演化与ctDNA综合科研平台_全量研究报告_2026-12-17.pdf`：10 页 PDF 阅读版；已逐页渲染检查。
- `genome-evolution-platform/`：独立研究工程 0.2.1，含 30 JSON Schema、Python 源码、56 项测试、数据接入脚本、SQLite registry、live metadata 快照、合成样例、文档及文件校验。
- `archives/genome-evolution-platform_0.2.1_2026-12-17.zip`：可独立部署的 0.2.1 工程 ZIP。
- `archives/ctDNA_全面推进_可复现研究全量交付包_2026-12-17.zip`：历史 ctDNA 完整交付包，内含原始项目 ZIP、原始 90 页 DOCX、15 轮原项目对话记录、提取文本、修复工程、测试/日志/报告。
- `archives/genome-evolution-platform_0.1.0_2026-12-17.zip`：前一版本跨物种工程快照。
- `archives/legacy_exports_2026-12-17/`：此前独立交付过的 ctDNA 报告、资源目录 CSV、最初扩展 ZIP 和上一版整合包快照。
- `links/`：数据资源、软件工程、代表物种、基准问题 CSV。
- `conversation_archive/`：本对话逐轮记录、Locus Symbolizer v1 内容、工作摘要、归档范围说明。
- `PACKAGE_FILE_MANIFEST.json`、`PACKAGE_SHA256SUMS.txt`：顶层逐文件清单与校验值；最终 ZIP 另有外部 SHA-256 文件。

## Live 数据文件位置

`genome-evolution-platform/data/live_harvest_2026-12-17/` 保存 NCBI Taxonomy 24、NCBI Datasets Assembly metadata 10、UniProtKB reviewed protein metadata 20、NCBI Gene metadata 5 的选定字段快照；`normalized_live_harvest_2026-12-17/` 保存规范化 JSONL 记录；`data/registry_seed/live_harvest.sqlite` 保存 59 条幂等导入记录。原始 API 字段和 assembly accession 被保留；NCBI Gene 的 `chrstart/chrstop` 未作坐标转换。

## 本地验证

- `pytest -q`：56 passed。
- JSON Schema Draft 2020-12：30/30 meta-validation passed。
- 目录检查：28 项数据资源、16 项软件、17 个代表 Taxon、8 类 benchmark。
- Live metadata validator：24 Taxonomy + 10 Assembly + 20 UniProt + 5 NCBI Gene，SQLite 总计 59。
- `compileall`：通过。
- DOCX/PDF：10 页，渲染后逐页检查。
- ZIP：在交付前执行 `unzip -t` 和 SHA-256 校验。

## GitHub 远端情况

公开读取的 `ctdna-modeling` main 最新可见 SHA：`f7716e06beb34fae2edb9d2dba5dd1ad2dfb3f1f`。本轮没有向远端推送代码或创建 PR。

## 明确不包含或不声称完成

- 没有全物种、全菌株、全组装、全部基因、全 FASTA/FASTQ 或全部 raw reads 的离线镜像。
- 没有执行全量 OrthoFinder/IQ-TREE/HGTector/SNaQ/HyDe/PGGB 分析或产生新的真实生物学发现。
- 没有受控患者级数据、IRB/DUA 或临床外部验证。
- 不包含隐藏平台后台日志、隐藏推理或平台未提供的账户级完整聊天导出。

## 重现

进入 `genome-evolution-platform/`，参照其 `README.md` 快速开始；使用 `python scripts/validate_live_harvest.py`、`python scripts/audit_live_harvest.py` 检查公开 metadata 快照；使用 `python -m pytest -q` 运行 56 项测试。
