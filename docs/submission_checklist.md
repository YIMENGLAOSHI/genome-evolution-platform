---
title: "Submission Checklist"
author: "TOE-SYLVA"
date: "2026-12-25"
version: "v1.0"
status: DRAFT
keywords:
  - "目标期刊类型"
  - "作者需补的信息"
  - "1 作者信息"
  - "2 利益披露"
---
# Submission Checklist

> 配套：《跨物种可追踪性证据在 ctDNA 定量解读中的适用边界与报告建议》docx 投稿版

---

## 一、目标期刊类型

本文为**方法学审计 + 报告规范建议**体裁，不报告新实验、不提出新算法、不验证新临床终点。适合投稿以下栏目：

| 期刊类型 | 适配性 | 推荐期刊（非 exhaustive） | 说明 |
|---|---|---|---|
| **医学信息学 / 生物信息学方法学期刊** | ★★★★★ | *BMC Medical Informatics and Decision Making*（接受方法学）、*Journal of Biomedical Informatics* | 最匹配，接受阴性/方法学结果、规范建议、审计报告 |
| **分子诊断 / 临床检验方法学** | ★★★★ | *Molecular Diagnostics*、*Clinical Biochemistry*、*Laboratory Medicine* | ctDNA 定量方法学审计符合 scope，但需弱化"审计"口吻 |
| **医学基因组学（Perspective / Commentary 栏目）** | ★★★ | *Nature Medicine*（Perspective）、*Genome Medicine*（Perspective） | 需大幅精简、突出临床意义，投稿门槛高 |
| **生物信息学方法学（Technical Note）** | ★★★ | *Bioinformatics*（Technical Note）、*BMC Bioinformatics* | 接受方法学工具/规范，但本文偏医学而非纯 bioinfo |

**推荐首投**：*BMC Medical Informatics and Decision Making*（OA，接受方法学审计和报告规范，审稿周期中等）。

**IF 预期**：3–7 区间。若冲更高 IF（>10），需增补临床终点数据（见第五节）。

---

## 二、作者需补的信息

以下信息**不在本仓库**，需作者人工补全：

### 2.1 作者信息

| 项 | 当前状态 | 需补充 |
|---|---|---|
| 通讯作者姓名 / ORCID | 缺失 | 第一作者 + 通讯作者，ORCID 必附 |
| 作者单位 | 缺失 | 按标准格式：[机构]，[城市]，[国家] |
| 作者贡献声明 | 缺失 | 按 CRediT 标准（Methodology, Investigation, Writing, Visualization 等） |
| 共同一作声明 | 缺失 | 如有 |

### 2.2 利益披露

| 项 | 需补充 |
|---|---|
| Conflicts of Interest | 标准利益冲突声明格式 |
| Funding | 本文未使用外部 funding，可写"本研究无外部 funding 支持" |
| Data Availability | 仓库地址 + 访问说明（已在论文末尾数据可用性声明里写，但需格式化为期刊要求的段落） |
| Ethics Approval | 本文无人体/动物实验，声明"Not applicable" |
| Informed Consent | 声明"Not applicable" |

### 2.3 投稿系统必填项

- **Cover Letter**：为什么选这个期刊、本文的新颖性声明（"首次对跨物种同源性证据在 ctDNA 解读中的适用边界做系统审计"）、推荐审稿人（可选）
- **Suggested Reviewers**：方法学 / 审计 / ctDNA 领域专家（需要查期刊推荐审稿人系统）
- **Research Data Policy**：仓库数据可用 + 代码开放（本仓库是公开 GitHub repo）

---

## 三、图表清单

### 3.1 表格（docx 编号）

| 编号 | 标题 | 行数 | 来源 |
|---|---|---|---|
| 表 1 | independence_group 分布（接入 Ensembl 后两组合并） | 4 | events.jsonl 聚合 |
| 表 2 | event_type 分布 | 5 | events.jsonl 聚合 |
| 表 3 | prior_bundle grade 分布 | 4 | prior_bundle.json |
| 表 4 | 账本溯源完备性 | 4 | ledger_reader trace --all-nv |
| 表 5 | 契约实例化状态 | 3 | evidence_projection.csv 行数 + G6 输出 |
| 表 6 | 门链验证结果 | 5 | G4-G7 输出 |

### 3.2 图

当前论文**无图**——全部结论由表格和数字支撑。若期刊要求图表结合，可补充：

| 可补充图 | 内容 | 复现方式 |
|---|---|---|
| 图 1 | 82 个 gene 的 independence_group 分布条形图（全部 =2） | events.jsonl 聚合 → matplotlib bar |
| 图 2 | 账本哈希链可视化（82 OMA + 82 Ensembl + 3 NV + 4 provenance） | ledger_reader trace 输出 → 时序图 |
| 图 3 | 门限 A/B/C 状态判定饼图（82 PASS, 0 FAIL） | G6 输出 → pie |

---

## 四、字数统计

| 部分 | 中文字数 | 占比 |
|---|---|---|
| 摘要 | ~250 | 3% |
| 引言（§1） | ~1200 | 14% |
| 框架（§2） | ~1500 | 17% |
| 结果（§3） | ~2200 | 25% |
| 讨论（§4） | ~1000 | 11% |
| 报告规范（§5） | ~1800 | 21% |
| 局限性（§6） | ~500 | 6% |
| 结束语（§7） | ~200 | 2% |
| **正文合计** | **~8650** | **100%** |
| 参考文献 | ~400 | — |
| 附录 A+B | ~1500 | — |

**适合期刊**：IF 3–7 的医学信息学期刊（通常 6000–10000 字）。
**精简空间**：§3 结果部分的表格解读可合并压缩 30%（~600 字），使正文降至 ~8000 字。

---

## 五、若要投更高影响因子还缺什么

当前论文 IF 预期 3–7。冲 IF > 10 的医学 / 基因组学期刊（如 *Nature Medicine*、*Nature Genetics*、*Genome Biology*）需要：

### 5.1 必需：临床终点数据

当前论文**零临床终点**——全部是 machine_checked 层级的方法学审计。高 IF 期刊要求至少一项：
- **患者队列**：前瞻性或回顾性 ctDNA 队列，验证"跨物种保守基因座的检出率"与临床结局（治疗响应、PFS、OS）的关联
- **功能验证**：2–3 个驱动基因位点的 CRISPRi / 突变体功能实验，证明"跨物种保守位点 = 功能关键位点"
- **临床 utility**：至少 100 例样本的前瞻队列，证明"独立证据组 ≥2 的基因座，ctDNA 检出成功率显著更高"

### 5.2 必需：多中心或独立验证

- **第二数据源**已完成（Ensembl Compara），但**第二独立队列**缺失
- 需要至少一个**外部队列**（如 TCGA、MSK-IMPACT 公开数据）验证：82 个驱动基因在外部队列中确实是 ctDNA 检出热点
- 或者**跨平台验证**（Illumina NovaSeq vs Ion Torrent vs Nanopore）

### 5.3 加分项：方法学工具化

当前审计脚本是研究级（非产品级）。若要高 IF 接受，可补充：
- **跨物种保守性 → ctDNA 靶点筛选工具**（Web 或 CLI），可接受 FASTA 输入，输出推荐靶点列表
- **审计流水线 Docker 化**，1 条命令跑完 G4–G7 + projection

### 5.4 加分项：与公开数据集的 meta-analysis

- 用 gnomAD v3.1 的 allele frequency 数据做 meta：在 82 个驱动基因中，哪些位点的等位基因频率在 cancer cohort 中显著高于 population cohort？
- 用 ClinVar / COSMIC 做交叉验证：82 个 gene 中哪些是 ClinVar 标注为 pathogenic 的变异热点？

---

## 六、期刊格式适配清单

| 项 | 当前状态 | 适配动作 |
|---|---|---|
| 标题 | 中文 | 需同时准备英文标题 |
| 摘要 | 中文 | 需同时准备英文摘要 + 英文关键词 |
| 参考文献格式 | Vancouver（数字顺序） | 多数医学期刊要求 Vancouver，无需改 |
| 图表标题 | 在 docx 里为中文 | 英文期刊需要英文图表标题 |
| 作者信息 | 缺失 | 见第二节 |
| Cover Letter | 缺失 | 需写 |
| Supplementary Material | 附录 A+B 可作为 supplement | 确认期刊 supplement 格式要求 |
| Data Availability | 在 docx 末尾有声明 | 按期刊标准段落格式调整 |

---

## 七、投稿前 Check List

- [x] 论文正文完整（docx 生成）
- [x] 账本数据全部可复算（G4–G7 全绿，144 passed）
- [x] 参考文献 DOI 可检索（[1]–[3] 等已核验）
- [x] 数字与仓库脚本输出对齐（events=165, provenance=4, independence_group ≥2 覆盖 82/82）
- [x] 第二独立证据源接入（Ensembl Compara，82/82 成功匹配）
- [ ] 通讯作者姓名 / ORCID 补全
- [ ] 作者单位补全
- [ ] CRediT 贡献声明补全
- [ ] 利益冲突声明补全
- [ ] Cover Letter 撰写
- [ ] 英文标题 + 英文摘要准备
- [ ] 目标期刊格式规范检查（字体、行距、页边距）
- [ ] 若冲高 IF：临床终点数据增补（至少 100 例患者队列）
