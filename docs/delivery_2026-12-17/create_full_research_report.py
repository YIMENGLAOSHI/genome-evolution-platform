from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.section import WD_SECTION
from pathlib import Path

ROOT=Path('/mnt/data/跨物种基因演化_ctDNA综合科研平台_全量交付_2026-12-17')
PLAT=ROOT/'genome-evolution-platform'
OUT=ROOT/'跨物种基因演化与ctDNA综合科研平台_全量研究报告_2026-12-17.docx'

doc=Document()
sec=doc.sections[0]
sec.top_margin=Inches(0.72); sec.bottom_margin=Inches(0.70); sec.left_margin=Inches(0.78); sec.right_margin=Inches(0.78)
sec.header_distance=Inches(0.32); sec.footer_distance=Inches(0.32)

# Theme / fonts
styles=doc.styles
for st_name in ['Normal','Title','Subtitle','Heading 1','Heading 2','Heading 3','Caption']:
    st=styles[st_name]
    st.font.name='Noto Sans CJK SC'
    st._element.rPr.rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC')
styles['Normal'].font.size=Pt(9.2)
styles['Normal'].font.color.rgb=RGBColor(38,48,58)
styles['Normal'].paragraph_format.space_after=Pt(5)
styles['Normal'].paragraph_format.line_spacing=1.15
styles['Title'].font.size=Pt(27); styles['Title'].font.bold=True; styles['Title'].font.color.rgb=RGBColor(25,67,96)
styles['Subtitle'].font.size=Pt(12); styles['Subtitle'].font.color.rgb=RGBColor(88,101,115)
styles['Heading 1'].font.size=Pt(17); styles['Heading 1'].font.bold=True; styles['Heading 1'].font.color.rgb=RGBColor(24,85,116)
styles['Heading 1'].paragraph_format.space_before=Pt(12); styles['Heading 1'].paragraph_format.space_after=Pt(7)
styles['Heading 2'].font.size=Pt(12.5); styles['Heading 2'].font.bold=True; styles['Heading 2'].font.color.rgb=RGBColor(36,99,127)
styles['Heading 2'].paragraph_format.space_before=Pt(9); styles['Heading 2'].paragraph_format.space_after=Pt(4)
styles['Heading 3'].font.size=Pt(10.5); styles['Heading 3'].font.bold=True; styles['Heading 3'].font.color.rgb=RGBColor(66,82,98)

# Header/footer
header=sec.header.paragraphs[0]
header.text='跨物种基因演化 × ctDNA 综合科研平台｜研究与工程审计报告'
header.style='Caption'
header.alignment=WD_ALIGN_PARAGRAPH.RIGHT
footer=sec.footer.paragraphs[0]
footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
run=footer.add_run('研究工程交付版  ·  2026-12-17  ·  第 ')
run.font.size=Pt(8); run.font.color.rgb=RGBColor(110,120,130)
fld=OxmlElement('w:fldSimple'); fld.set(qn('w:instr'),'PAGE'); footer._p.append(fld)

# Helpers
def shade(cell, fill):
    tcPr=cell._tc.get_or_add_tcPr(); shd=OxmlElement('w:shd'); shd.set(qn('w:fill'),fill); tcPr.append(shd)
def set_cell_text(cell, text, bold=False, color=None, size=8.2):
    cell.text=''
    p=cell.paragraphs[0]; p.paragraph_format.space_after=Pt(1); p.paragraph_format.line_spacing=1.05
    r=p.add_run(str(text)); r.bold=bold; r.font.name='Noto Sans CJK SC'; r._element.rPr.rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC'); r.font.size=Pt(size)
    if color: r.font.color.rgb=RGBColor(*color)
    cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
def add_table(headers, rows, widths=None, font=8.0):
    t=doc.add_table(rows=1, cols=len(headers)); t.alignment=WD_TABLE_ALIGNMENT.CENTER; t.style='Table Grid'
    t.autofit=False
    for i,h in enumerate(headers):
        set_cell_text(t.rows[0].cells[i],h,True,(255,255,255),font); shade(t.rows[0].cells[i],'245875')
    trPr=t.rows[0]._tr.get_or_add_trPr(); rep=OxmlElement('w:tblHeader'); rep.set(qn('w:val'),'true'); trPr.append(rep)
    for ri,row in enumerate(rows):
        cells=t.add_row().cells
        for i,val in enumerate(row):
            set_cell_text(cells[i],val,False,None,font)
            if ri%2==1: shade(cells[i],'F0F5F8')
    if widths:
        for row in t.rows:
            for i,w in enumerate(widths): row.cells[i].width=Inches(w)
    doc.add_paragraph().paragraph_format.space_after=Pt(1)
    return t
def para(text='', style=None, boldlead=None):
    p=doc.add_paragraph(style=style)
    if boldlead and text.startswith(boldlead):
        p.add_run(boldlead).bold=True; p.add_run(text[len(boldlead):])
    else: p.add_run(text)
    return p
def bullet(text, level=0):
    p=doc.add_paragraph(style='List Bullet' if level==0 else 'List Bullet 2'); p.paragraph_format.space_after=Pt(2); p.add_run(text); return p
def num(text):
    p=doc.add_paragraph(style='List Number'); p.paragraph_format.space_after=Pt(2); p.add_run(text); return p
def heading(text, level=1):
    p=doc.add_heading(text,level=level); p.paragraph_format.keep_with_next=True; return p
def callout(label, text, fill='EAF2F7'):
    t=doc.add_table(rows=1,cols=1); t.style='Table Grid'; c=t.cell(0,0); shade(c,fill); c.text=''
    p=c.paragraphs[0]; p.paragraph_format.space_after=Pt(2)
    r=p.add_run(label+'  '); r.bold=True; r.font.color.rgb=RGBColor(24,85,116)
    p.add_run(text)
    doc.add_paragraph().paragraph_format.space_after=Pt(1)
def link_para(label,url):
    p=doc.add_paragraph(); p.paragraph_format.space_after=Pt(2)
    r=p.add_run(label+': '); r.bold=True; p.add_run(url)

# Cover
p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_before=Pt(72)
r=p.add_run('跨物种基因演化\n与 ctDNA 综合科研平台'); r.bold=True; r.font.size=Pt(29); r.font.color.rgb=RGBColor(25,67,96); r.font.name='Noto Sans CJK SC'; r._element.rPr.rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC')
p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_before=Pt(16)
r=p.add_run('全量研究评估、软件工程审计、数据接入与前沿路线'); r.font.size=Pt(14); r.font.color.rgb=RGBColor(83,103,121)
p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_before=Pt(28)
r=p.add_run('版本：Genome Evolution Platform 0.2.1  |  Schema 1.0.1  |  Locus Symbolizer 2.0.0'); r.font.size=Pt(10)
p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_before=Pt(5)
p.add_run('审计日期：2026 年 12 月 17 日').font.size=Pt(10)
callout('核心定位','以 Assembly-scoped 基因身份、可追溯证据和事件账本为基础，将跨物种基因演化、基因功能/表型研究与人类 ctDNA 临床研究连接，但不强迫它们共用同一个生物学模型。','EAF3F7')
p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_before=Pt(60)
r=p.add_run('研究工程交付稿｜不构成临床诊断或治疗建议'); r.italic=True; r.font.size=Pt(9); r.font.color.rgb=RGBColor(112,122,132)
doc.add_page_break()

heading('执行摘要',1)
para('本报告整合了用户上传的 ctDNA 项目原始材料、此前完整研究交付包、现有跨物种平台代码、机器可读目录以及 2026-12-17 对 GitHub 远端 ctdna-modeling/main 的实时公开审计。目标不是把所有生物学问题压成一个巨型模型，而是建立可扩展、可复现、具有证据分级的研究体系。')
callout('总判断','ctDNA 主线的核心贡献在于测量误差、CHIP 背景和血浆信号分解；跨物种扩展应独立建设 Gene Identity / Evolutionary Event / Phenotype Graph 内核。两者通过基因身份、位点上下文和 provenance 连接，不混淆临床与演化证据。')
add_table(['项目','本轮状态','证据边界'],[
('跨物种工程','已建立独立可运行研究原型','不等于全球所有物种/基因数据已下载'),
('JSON Schema','30/30 Draft 2020-12 meta-validation 通过','结构有效不等于生物学真值'),
('自动测试','56/56 通过','只证明本地测试范围内软件行为'),
('资源目录','28 数据资源、16 软件、17 Taxon、8 benchmark','目录是接入清单，不是全部原始数据已抓取'),
('实时元数据样本','Taxonomy 24 + Assemblies 10 + UniProt 20 + NCBI Gene 5；SQLite 59 条','是选定字段 metadata，不是全序列/全基因组'),
('合成演示','2 条 synthetic gene instances + 1 条 candidate HGT','候选事件被证据门槛拦截，不是真实发现'),
('ctDNA 远端审计','已读取远端 main，锁定审计 SHA','本轮未向远端写入或推送'),
('真实大规模演化分析','未执行','未运行全量 OrthoFinder/IQ-TREE/HGT/Network pipeline'),
('临床外部验证','NOT_VERIFIED','未取得受控临床数据或 IRB/DUA')],[1.45,2.25,3.0],7.7)
heading('本轮最重要的研究决策',2)
for x in [
'把 ctdna-modeling 保留为人类癌症/液体活检项目，不覆盖其主线。',
'新建 genome-evolution-platform，负责跨物种基因身份、基因家族、系统发育、HGT、杂交、融合、人工构建来源和基因型—表型关系。',
'采用 Taxon + Assembly + Provider + Release 限定的身份体系；gene symbol 不能作为全球唯一主键。',
'将 COSMIC SBS96 与测序技术错误模型完全分离；前者是生物学突变上下文，后者必须由平台匹配的阴性对照实测。',
'所有事件、同源关系、表型关系均保存来源、方法、版本、时间、样本和证据等级。',
'把 ctdna-modeling 第三阶段暴露出的结构不可辨识问题作为新的建模前置 gate。']:
    bullet(x)

heading('1. 研究本质：从 ctDNA 模型到生命遗传信息系统',1)
para('原始研究链路是“分子观测 → ctDNA → 肿瘤分数 → 临床结局”。用户提出扩展后，科学对象变为“遗传信息的身份、历史、重组方式、功能和表型”。这不是简单增加数据库，而是建立实体、关系、事件和证据组成的计算研究系统。')
add_table(['研究层','核心问题','核心对象/方法'],[
('分子测量','测到的信号有多可信？','reads/UMI/counts、LOD/LOQ、批次误差'),
('基因身份','同一个基因在不同注释体系中如何对齐？','Taxon、Assembly、Gene、Transcript、Protein、Provider ID'),
('基因家族','基因之间是什么祖先关系？','Orthogroup、HOG、Orthology/Paralogy、Gene Tree'),
('演化事件','哪些复制、丢失、转移、融合、杂交发生过？','Event Ledger、Species Tree、Phylogenetic Network'),
('功能表型','遗传变化如何影响功能、细胞和性状？','Expression、Regulation、PPI、Genetic Interaction、Phenotype'),
('临床动态','分子变化如何反映肿瘤状态？','ctDNA、CHIP、CNA、释放—清除、影像和疗效')],[1.15,2.1,3.45],8)
callout('研究原则','“所有物种”意味着平台的数据模型和接入机制要跨生命域，而不是宣称已经离线收齐全部基因组。任何覆盖规模必须同时报告来源版本、下载时间、访问级别、许可、组装质量和缺失类别。')

heading('2. 对 ctdna-modeling 远端仓库的最新审计',1)
para('本轮通过公开 GitHub 页面重新读取了仓库 README、main 提交历史、第三阶段报告与核心可辨识性实验源码。审计时 main 最新可见 SHA 为 f7716e06beb34fae2edb9d2dba5dd1ad2dfb3f1f（短 SHA f7716e0）。公开仓库链接见本报告第 13 节。')
add_table(['审计内容','公开报告中的结果','科学解释'],[
('M1 pandas 3 兼容','未补丁 5 passed/1 failed；补丁后 6/6；加回归 7/7','固定环境回归修复；不证明统计模型正确'),
('原 two-clone Stan D3','115/150 divergences','采样质量不合格'),
('原 two-clone Stan D4','491/500 divergences；Rhat 约 2.05/3.61；尺度参数爆炸','原模型在此设计下采样无效/结构不可辨识'),
('诊断模型 v2','0 divergences、Rhat 约 1.003、ESS ≥1764','仅合成黄金设计的真值恢复，不是临床验证'),
('4 行、2 日设计','FIM rank 2/3；log k/log rS/log rR 存在尺度脊','绝对 k、rS、rR 不可识别；只能识别克隆比值/特定组合 Q'),
('SEQC2 派生表','659/65/26/25 行的分层检测性能/矩阵摘要','不是位点级技术错误数据'),
('连续 LOD95','NOT_VERIFIED / not identifiable from public tables','公开汇总表存在 VAF/count、build 和 ID 对接冲突，不应强行输出点值'),
('患者参数/临床性能','NOT_VERIFIED','仍缺患者队列、外部验证和伦理/数据协议')],[1.2,2.35,3.15],7.5)
heading('2.1 对研究路线的影响',2)
for x in [
'模型能编译，不代表采样有效；采样有效也不代表参数结构可辨识。',
'只有两个采样日且缺少独立释放/清除扰动时，增加同结构观测并不必然识别绝对尺度。',
'绝对浓度通道必须明确单位、回收率和校准链，不能将“copies per reaction”默认为“copies/mL”。',
'一条低 VAF 记录的删失信息必须进入似然，而不能直接跳过或用零替代。',
'第三阶段的可辨识性实验应成为所有新模型的先决验证模板。']:
    bullet(x)

heading('3. 跨物种基因身份与数据模型',1)
para('基因不是跨物种全球唯一的单一字符串。平台将 Gene Instance、Gene Family、Orthology Assertion 和 Evolutionary Event 分离。Gene Instance 必须关联具体 Taxon、Assembly、Provider namespace、Provider gene identifier 与 release。Gene、Transcript、Protein 是不同实体；Gene Family 是家族聚合对象；Orthology/Homology 是带方法和版本的关系断言。')
add_table(['实体','关键主键/上下文','不可混淆事项'],[
('Taxon','taxonomy namespace + taxon ID + release','NCBI/GTDB/ICTV 的分类概念不直接静默合并'),
('Assembly','assembly accession + version + checksum','相同染色体坐标在不同 assembly 中不一定相同'),
('Gene Instance','taxon + assembly + provider + provider gene ID','gene symbol 不是唯一 ID'),
('Transcript / Protein','transcript/protein accession + version','不能把转录本或蛋白质当 Gene alias'),
('Gene Family','provider + release + family ID / HOG','不同家族算法与 release 不一定一一对应'),
('Orthology Assertion','subject + object + relation + method + release','相似性不等于正交；需保留置信度与证据'),
('Evidence/Provenance','source URI + checksum + version + license + access class','引用数据库并不等于可再分发原始数据')],[1.25,2.6,2.85],7.7)
heading('3.1 数据图谱结构',2)
para('推荐关系结构：Taxon → Assembly → Sequence → Gene Instance → Transcript → Protein；Gene Family 与 Orthology Assertion 连接不同物种的基因实例；Evolutionary Event 通过参与者边连接祖先、后代、供体、受体或亲本；Phenotype、Expression、Regulation、Interaction 按样本、组织、细胞、发育时期和环境条件连接。所有边均带 evidence/provenance。')

heading('4. 演化事件本体与证据门槛',1)
add_table(['事件','适用系统','核心证据/替代解释'],[
('Duplication / Loss','所有生命类群','基因树协调、共线性、组装完整性、缺失与注释质量'),
('Horizontal Gene Transfer','细菌/古菌及部分真核/细胞器','gene tree/profile、移动元件、污染排查、分类取样、同源深度与替代机制'),
('Hybridization / Introgression','真核群体与谱系','亲本/群体样本、局部祖先、基因流统计、系统发育网络'),
('Polyploidization','植物和部分真核生物','染色体倍性、共线性、复制基因组块、亚基因组分化'),
('Gene / Transcript Fusion','自然演化/癌症重排/人工构建','断点、转录本、长读长/短读长、蛋白结构域、样本来源'),
('Viral Recombination / Reassortment','病毒','分节段结构、亲本谱系、重组断点、宿主/时间采样'),
('Endosymbiotic Transfer','细胞器与宿主核基因组','细胞器祖源、核整合证据、系统发育与基因组定位'),
('Artificial Construct / Edit','合成生物与基因工程','直接登记/论文/构建图、序列版本、载体、编辑记录和实验来源')],[1.45,1.55,3.7],7.4)
callout('关键约束','基因树与物种树不一致不能单独证明 HGT。ILS、基因复制/丢失、污染、混样、错误分类、组装与注释缺陷都可能产生冲突。HGT 结果默认 candidate，必须有独立证据组并评估替代解释。人工构建来源必须有直接 provenance，不能仅靠序列相似性认定。')

heading('5. Locus Symbolizer v2：从字符串压缩到分层测量模型',1)
para('用户给出的 v1 方向正确：在高维位点异质性与低维可识别模型之间建立确定性映射。但 v1 存在几个风险：代码并未生成完整 SBS96；缺失重复/可比对性可能被默认当作阴性/高可比对；CHIP、克隆、CN、multiplicity 和 chromatin state 不是固定 locus 属性；技术错误与生物突变上下文混为一谈。')
add_table(['上下文层','主要字段','建模用途'],[
('Sequence Context','嘧啶折叠 SBS96、DBS、Indel、k-mer','生物学突变上下文'),
('Technical Context','platform、chemistry、UMI、read orientation、run/batch','实测测序错误与批次分层'),
('Genome Context','taxon、assembly accession、sequence ID、GC、repeat unknown、mappability','位点/组装背景'),
('Regulatory Context','chromatin state、cell type、assay、nucleosome/fragment observation','细胞/组织/条件依赖调控和片段背景'),
('Evolution Context','gene family、orthology、clone assignment、event evidence','进化/克隆角色'),
('Construct Context','construct ID、vector、source document、edit event','人工遗传来源追踪')],[1.35,3.0,2.35],7.8)
heading('5.1 需要保留的连续/动态值',2)
for x in [
'精确 tumour copy number、multiplicity 和 uncertainty，按患者、样本、时间、克隆记录。',
'GC fraction、mappability 等连续协变量应保留连续量；离散 bin 仅作可选汇总层。',
'CHIP status、clonality、chromatin state 必须携带样本/时间/细胞类型/测定上下文。',
'unknown/null 不得默认填成 false、non-repeat 或 high-map。',
'SBS96 描述生物突变上下文，不是平台技术错误率。error model 必须按平台、化学、UMI、方向、run 和阴性对照计量。']:
    bullet(x)
heading('5.2 统计建模建议',2)
para('技术错误应使用 hierarchical partial pooling，而不是只按离散符号估计 100 个彼此独立的 error rate。示意形式：')
para('logit(e[i,s]) = alpha(platform) + u(run) + u(context) + beta_GC·GC[i] + beta_repeat·repeat[i] + beta_map·mappability[i] + u(locus)。',style='Normal')
para('只有在相应平台/化学/UMI和阴性对照有足够支持时，才估计 context-specific prior；稀疏类别向 platform-level prior 回退并记录 fallback。')

heading('6. 基因功能、表型、互作与多尺度证据',1)
add_table(['关系层','示例数据','需要保留的上下文'],[
('Gene–Phenotype','GO/Monarch/GWAS/Open Targets','species、population、tissue、cell、development、environment、assay'),
('Gene Regulation','TF-target、enhancer-promoter、perturbation','cell type、condition、time、evidence method'),
('Protein Interaction','physical PPI、complex、binding','experiment、organism、assay、confidence'),
('Genetic Interaction','synthetic lethal、epistasis','genotype、background、perturbation design'),
('Single-cell / Spatial','cell atlas、spatial neighborhoods','cell annotations、tissue、platform、batch、release'),
('Causal Function','CRISPR/knockdown/rescue、segregation','intervention、control、effect size、independent replication')],[1.4,2.45,2.85],7.8)
callout('证据原则','共表达不等于直接物理互作；关联不等于因果；跨物种功能保守性不等于相同细胞/组织环境下效应相同。平台将 source_reported、computed、independently_reproduced、experimentally_validated、externally_validated 分级保存。')

heading('7. 数据资源与软件工程策略',1)
para('本平台目录覆盖 28 个数据/知识资源、16 项软件工程、17 个代表性 Taxon 启动面板和 8 类验证问题。详单以 CSV/YAML 保存，不在此用过长列表替代可机器读取目录。')
add_table(['资源层','优先入口','用途'],[
('Genome / Taxonomy','NCBI Datasets/Taxonomy、ENA/SRA、GTDB、ICTV','物种分类、组装、原始测序元数据'),
('Orthology / Family','OMA、eggNOG、OrthoDB、Ensembl Compara、OrthoFinder','同源家族、直系/旁系关系、基因树'),
('Evolution / HGT / Network','IQ-TREE 3、HGTector2、SNaQ.jl、HyDe、PGGB','树、网状演化、HGT候选、泛基因组图'),
('Function / Phenotype','UniProt、GO、InterPro、Rfam、Bgee、Monarch、BioGRID、GWAS Catalog、Open Targets','功能、表型、调控、互作和疾病证据'),
('Synthetic Biology','SynBioHub、SBOL、SEVA、GenBank','人工构建元件、来源、版本和编辑记录'),
('ctDNA / Oncology','NIST Cancer GIAB、SEQC2、TRACERx、ichorCNA、nf-core/oncoanalyser','分析性能、肿瘤分数基线、患者队列验证')],[1.35,3.0,2.35],7.3)
heading('7.1 软件工程原则',2)
for x in [
'优先复用成熟上游流程；本项目集中建设身份标准、事件账本、证据模型和跨域整合，而不是重写比对器/树算法。',
'执行第三方程序时采用 argv 列表而非 shell 拼接；保存工具版本、输入 SHA-256、命令、环境和 stdout/stderr。',
'软件和数据许可分开审查；代码 MIT 不代表其下载数据可再分发。',
'大规模原始数据存对象存储/外部工作区，仓库只保留 manifest、checksums、schema 和衍生小表。',
'受控临床数据不进入公开 GitHub 仓库或交付 ZIP。']:
    bullet(x)

heading('8. 本地工程结构与实现清单',1)
add_table(['目录','作用','当前交付'],[
('schemas/','机器可读实体与关系契约','30 JSON Schema'),
('src/genome_evolution/','身份注册、事件/证据账本、图查询、symbolizer、adapters','核心 Python 模块'),
('catalogs/ + config/','数据源、软件、代表物种、验证面板','28/16/17/8 项目录'),
('examples/ + results/','合成示例和演示输出','明确 synthetic 标记'),
('tests/','单元、集成、schema 与回归测试','56 项测试'),
('integration/ctdna_modeling/','与 ctDNA 结构的保守字段桥接','本地 adapter + bridge contract'),
('external_tools/ + workflows/','上游仓库克隆和工作流骨架','不自动下载或运行全部上游'),
('docs/','研究路线、证据标准、审计、发布说明','00–18 系列文档')],[1.55,2.6,2.55],7.8)
heading('8.1 本轮实际测试',2)
add_table(['检查','实际结果','说明'],[
('pytest','56 passed','2026-12-17 本地重新执行'),
('Schema meta-validation','30/30 passed','Draft 2020-12'),
('Catalog validation','28/16/17/8','四类目录 ID 唯一性/非空检查'),
('Synthetic registry','2 genes + 1 candidate HGT','HGT 因证据不足保留 candidate_only'),
('compileall','passed','src/scripts/integration Python 编译检查'),
('Live API metadata pilot','59 records captured','NCBI Taxonomy 24 + Datasets 10 + UniProtKB 20 + NCBI Gene 5；非全量序列下载'),
('Large upstream analysis','not run','需安装工具、选择真实输入并评估资源/许可')],[1.55,1.75,3.4],7.8)

heading('8.2 最新真实公开元数据捕获（2026-12-17）',2)
para('与上一版仅有目录/adapter 不同，本轮通过公开 API 实际获取了第一批跨类群 metadata，并序列化为选定字段快照，生成 SHA-256 清单，规范化为 JSONL 并导入 SQLite。记录不是原始 HTTP body 的逐字节备份，也不是全量 genome/gene/protein 数据库。')
add_table(['记录家族','条数','实际内容'],[
('NCBI Taxonomy','24','物种、菌株、分离株、merged TaxID；包括对 407022 错误映射的纠正'),
('NCBI Datasets assembly metadata','10','人、鼠、细菌、古菌、酵母、植物、原生生物、病毒代表 assembly；每个 taxon 查询 page_size=1'),
('UniProtKB reviewed protein metadata','20','E. coli reviewed 蛋白的 accession、protein name、gene symbol、长度等元数据；未下载 FASTA'),
('NCBI Gene metadata observation','5','lacZ、TP53、Trp53、CDC28、FLC；保存 GeneID、TaxID、RefSeq 序列 accession、assembly accession、原始 chrstart/chrstop 和功能摘要'),
('SQLite Registry','59','24 + 10 + 20 + 5 条幂等追加记录')],[1.55,0.7,4.45],7.4)
callout('防止坐标伪精确','五条 NCBI Gene 元数据记录中的 chrstart/chrstop 保留 E-utilities 原始字段，并标记为未规范化，不将其直接作为 BED/GFF 或 1-based-closed 位置；需要独立核实坐标约定、assembly annotation 和 transcript mapping 后，才可升级为 canonical Gene Instance。')
para('本轮现场纠正：NCBI TaxID 407022 对应 Olivibacter domesticus，而不是 Haloferax volcanii；后者使用物种 TaxID 2246，DS2 菌株 TaxID 309800。Methanocaldococcus jannaschii 的物种 TaxID 2190 与 DSM 2661 菌株 TaxID 243232 分开保存。')
para('可复现命令：`python scripts/validate_live_harvest.py`、`python scripts/import_live_harvest.py`、`python scripts/audit_live_harvest.py`。导入是幂等的，SQLite 总记录数为 59；重复运行的 inserted_this_run 可为 0。')

heading('9. 数据获取、访问权限与可复现策略',1)
para('建议先拉取 metadata，再按明确研究问题获取特定序列、蛋白质组、原始 reads、单细胞和表型数据。不同来源必须记录 accession、release、download date、checksum、license、access class、taxon/assembly and quality metrics。')
add_table(['获取等级','可处理方式','禁止事项'],[
('Open metadata','API/CLI分页拉取，保存原始响应与 checksum','不能把 metadata 误写为序列数据已下载'),
('Open sequences','按代表物种/质量阈值选择性下载','避免无目标镜像式抓取'),
('Controlled human data','按 DAC/DUA/IRB 申请和受控工作区处理','不得放进公开仓库或通用 ZIP'),
('Third-party dataset','逐数据集核查许可证、引用和再分发','不能由软件代码许可证推导数据许可证'),
('Artificial construct records','优先读取公开构建登记和论文','不能仅凭序列相似性判定人工来源')],[1.4,2.6,2.6],7.8)
heading('9.1 推荐的首次真实分析设计',2)
for x in [
'每个生命域选高质量、带明确 assembly accession 的代表性样本；先做 metadata coverage report。',
'固定一个可复现小型 benchmark：少量细菌、古菌、真菌、植物、动物、原生生物、病毒与细胞器代表组装。',
'OMA/eggNOG family 作为外部参考；OrthoFinder 在选定蛋白集上独立复算，比较 orthogroup 与基因树一致性。',
'选择有 curated truth 的 duplication/loss/HGT/hybridization 案例，预注册检测门槛和错误分析。',
'只在确认 family/orthology 质量后，连接 expression、phenotype、PPI 和 perturbation 数据。']:
    num(x)

heading('10. 研究路线与验收门槛',1)
add_table(['阶段','工作范围','进入下一阶段的门槛'],[
('G0 身份标准','Taxon/Assembly/Gene/Transcript/Protein/Provider ID','ID 唯一、build-aware、crosswalk 不静默合并'),
('G1 基因家族','OMA/eggNOG 与 OrthoFinder baseline','抽样正交真值准确率和一致性达到预注册门槛'),
('G2 系统发育','Gene Tree / Species Tree / Reconciliation','有模型选择、支持度、替代树和可复现输入'),
('G3 演化事件','dup/loss/HGT/fusion/introgression/polyploidy','事件特异证据齐备，污染/ILS/dup-loss 等替代解释已检查'),
('G4 功能表型','GO/Bgee/Monarch/BioGRID/GWAS/perturbation','相关与因果分级，跨物种迁移须独立验证'),
('G5 多尺度模型','网络、动态与细胞/组织模型','SBC、参数恢复、外部复现与稳定性测试通过'),
('C0 ctDNA桥接','对位点/同源/功能注释加来源与身份','不得覆盖 WBC、临床真值和实测技术误差'),
('C1 临床验证','测量校准、患者队列和外部终点','分析性能/结构可辨识/独立临床验证逐层通过')],[1.15,2.5,2.95],7.4)

heading('11. 需要持续保留的科学停止规则',1)
for x in [
'若同源分组在基准案例中不稳定，不得进入家族层级功能迁移。',
'若系统发育结论对 taxon sampling、assembly quality 或模型选择高度敏感，结果标记为 unresolved。',
'若 HGT 推断没有污染控制或独立树/移动元件证据，不得从 candidate 升级。',
'若基因融合只在单一短读长断点中出现且无独立支持，不能确定为真实事件。',
'若人工构建没有直接 construct provenance，来源标记 unknown。',
'若表型关联没有干预或独立验证，不能表述为因果。',
'若模型结构存在精确尺度脊或 SBC 未通过，只报告可识别参数组合，不输出不可识别的绝对参数。',
'若公共资源许可/DUA 不允许再分发，只保存来源链接、accession、校验和及处理说明，不复制原始数据。']:
    bullet(x)

heading('12. GitHub 发布和代码交接',1)
para('用户已确认 GitHub 成功连接，本轮确实读取了 ctdna-modeling 公开仓库页面。当前会话可以公开读取仓库内容，但没有可执行的远端写入动作；直接编辑、推送代码需通过 Codex 或用户本地 Git 工作流。因当前会话工具不提供可执行的 GitHub 写入动作，本交付没有声称已远端提交。')
para('推荐将 genome-evolution-platform 作为独立仓库发布；ctdna-modeling 仅接受桥接字段和证据规范的小型 PR。具体命令、发布前检查、Codex 任务提示词见项目 `docs/16_GITHUB_CODEX_PUBLICATION_HANDOFF.md`。')
callout('远端审计 SHA','ctdna-modeling/main 在本次审计时最新可见提交为 f7716e06beb34fae2edb9d2dba5dd1ad2dfb3f1f；若后续 main 更新，必须重新读取 HEAD 和文件树后再发布。')

heading('13. 聊天、文件、链接与代码归档范围',1)
para('本交付 ZIP 包含本轮跨物种研究讨论摘要、实施日志、当前报告、数据源与软件 CSV、全部源码和测试，以及此前 ctDNA 完整交付包作为归档副本。此前 ctDNA 包包含最初上传的原始项目 ZIP、90 页 DOCX 研究讨论原件、从原讨论提取的文本、原项目内 15 轮对话记录、此前的研究报告、修复副本、扩展目录、运行日志和 SHA-256 校验资料。')
para('聊天归档不等于平台导出的账户级全部聊天历史或隐藏后台日志；包含当前任务可见用户消息逐轮记录、关键助手答复摘要、本轮研究决策/工作结果，以及旧包中原始 15 轮对话和 90 页研究讨论原件。文件列表、链接目录、数据目录、软件目录和代码均在 ZIP 内。')
add_table(['归档材料','位置','说明'],[
('ctDNA 历史全量包','archives/ctDNA_全面推进_可复现研究全量交付包_2026-12-17.zip','含原始 M1/M2 和此前结果'),
('本轮研究讨论','conversation_archive/ 与 genome-evolution-platform/conversation_archive/','本对话逐轮记录、用户 LocusSymbolizer 输入索引、助手工作摘要'),
('跨物种工程','genome-evolution-platform/','Schema、src、tests、scripts、examples、docs'),
('数据资源目录','links/跨物种数据资源目录_28项.csv + catalogs/data_sources.csv','28 个来源入口'),
('软件工程目录','links/GitHub与软件工程目录_16项.csv + catalogs/software.csv','16 个上游软件目录'),
('代表物种/基准','links/ 与 config/','17 个代表 Taxon、8 类基准问题'),
('远端审计快照','evidence/remote_ctdna_modeling_audit_2026-12-17.json','commit、结果、来源 URL')],[1.5,2.75,2.35],7.4)

heading('14. 目前明确没有完成的工作',1)
for x in [
'没有下载所有物种、所有菌株、所有组装、所有基因和原始 reads。当前只捕获 Taxonomy 24、Assembly metadata 10、UniProtKB protein metadata 20、NCBI Gene metadata 5。',
'没有执行所有物种的全量 NCBI/UniProt/ENA 批量抓取；当前 live capture 是有限样本，不能等同于全数据收集。',
'没有运行真实全量 OrthoFinder、IQ-TREE 3、HGTector2、SNaQ.jl、HyDe 或 PGGB 分析。',
'没有得到新的真实 HGT、杂交、渐渗、融合或人工构建来源发现。合成 demo 的 HGT 保持 candidate_only。',
'没有获取或处理受控患者数据、DUA/IRB 批件，也没有完成 ctDNA 临床外部验证。',
'没有向 ctdna-modeling 远端 main 推送新代码或创建 PR。']:
    bullet(x)

heading('15. 参考与审计入口',1)
refs=[
('用户 GitHub 仓库','https://github.com/yimeng2026/ctdna-modeling'),
('main commit history','https://github.com/yimeng2026/ctdna-modeling/commits/main'),
('审计时最新可见提交','https://github.com/yimeng2026/ctdna-modeling/commit/f7716e06beb34fae2edb9d2dba5dd1ad2dfb3f1f'),
('ctDNA 第三阶段报告','https://github.com/yimeng2026/ctdna-modeling/tree/main/docs/reports'),
('OpenAI：Connecting GitHub to ChatGPT','https://help.openai.com/en/articles/11145903-connecting-github-to-chatgpt'),
('OpenAI：Using Codex Cloud','https://help.openai.com/en/articles/20001545-using-codex-cloud'),
('NCBI Datasets','https://www.ncbi.nlm.nih.gov/datasets/'),
('NCBI Taxonomy','https://www.ncbi.nlm.nih.gov/taxonomy'),
('NCBI E-utilities Gene/Taxonomy ESummary','https://www.ncbi.nlm.nih.gov/books/NBK25501/'),
('NCBI Datasets Genome Package（metadata/FASTA/GFF3）','https://www.ncbi.nlm.nih.gov/datasets/docs/v2/reference-docs/data-packages/genome/'),
('GTDB','https://gtdb.ecogenomic.org/'),
('OMA','https://omabrowser.org/'),
('eggNOG','https://eggnog.embl.de/'),
('OrthoFinder','https://github.com/OrthoFinder/OrthoFinder'),
('IQ-TREE 3','https://github.com/iqtree/iqtree3'),
('HGTector','https://github.com/qiyunlab/HGTector'),
('SNaQ.jl','https://github.com/juliaphylo/SNaQ.jl'),
('HyDe','https://github.com/FePhyFoFum/HyDe'),
('PGGB','https://github.com/pangenome/pggb'),
('UniProt API','https://www.uniprot.org/api-documentation/'),
('ENA Portal API','https://ena-docs.readthedocs.io/en/latest/retrieval/programmatic-access/advanced-search.html'),
('Gene Ontology','http://geneontology.org/'),
('Bgee','https://www.bgee.org/'),
('Monarch Initiative','https://monarchinitiative.org/'),
('BioGRID','https://thebiogrid.org/'),
('GWAS Catalog API v2','https://www.ebi.ac.uk/gwas/docs/programmatic-access/rest-api/'),
('Open Targets API','https://platform-docs.opentargets.org/data-access/graphql-api'),
('SynBioHub','https://synbiohub.org/'),
('COSMIC SBS96','https://cancer.sanger.ac.uk/signatures/sbs/sbs96/'),
('SEQC2 ctDNA methods comparison','https://www.nature.com/articles/s41597-022-01276-8'),
('NIST Cancer Genome in a Bottle','https://www.nist.gov/programs-projects/cancer-genome-bottle')]
for name,url in refs: link_para(name,url)
para('审计说明：外部资源名称和链接是接入起点，不代表这些数据库当前所有数据都已下载或可无条件再分发。实际抓取时必须再次核对 release、license、access class 和接口状态。')

heading('附录 A：复现命令',1)
para('在 genome-evolution-platform/ 目录执行：')
for cmd in [
'python -m pip install -e ".[test,validation]"',
'PYTHONPATH=src python -m pytest -q',
'python scripts/validate_release.py',
'python scripts/validate_catalogs.py',
'PYTHONPATH=src python scripts/build_synthetic_registry.py',
'python -m compileall -q src scripts integration/ctdna_modeling']:
    p=doc.add_paragraph(); p.paragraph_format.left_indent=Inches(0.25); p.paragraph_format.space_after=Pt(2)
    r=p.add_run(cmd); r.font.name='Noto Sans Mono CJK SC'; r._element.rPr.rFonts.set(qn('w:eastAsia'),'Noto Sans Mono CJK SC'); r.font.size=Pt(8); r.font.color.rgb=RGBColor(44,74,94)

p=doc.add_paragraph(); p.paragraph_format.space_before=Pt(8)
r=p.add_run('交付结论：本轮完成跨物种科研平台的本地工程化底座、身份与事件 schema、Locus Symbolizer v2、证据账本、数据/软件目录、测试体系、ctDNA 桥接、远端仓库审计、历史材料归档和 Codex 发布交接。当前成果具备继续收集数据与运行真实研究的结构条件，但不代表已经覆盖所有物种、完成真实演化发现或临床验证。'); r.bold=True; r.font.color.rgb=RGBColor(24,85,116)

# Set keep rows and avoid split where possible
for table in doc.tables:
    for row in table.rows:
        trPr=row._tr.get_or_add_trPr(); cant=OxmlElement('w:cantSplit'); trPr.append(cant)

# Document metadata
doc.core_properties.title='跨物种基因演化与 ctDNA 综合科研平台：全量研究报告（0.2.1）'
doc.core_properties.subject='远端仓库审计、跨物种数据模型、事件本体、Locus Symbolizer v2、研究路线与工程交付'
doc.core_properties.author='OpenAI'
doc.core_properties.keywords='ctDNA, genome evolution, comparative genomics, gene identity, HGT, phenotype, evidence ledger'
doc.save(OUT)
print(OUT)
