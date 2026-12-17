# 用户提供的 Locus Symbolizer v1 与跨物种目标：归档索引

用户原文的主要技术主张和数据契约在下面逐条保存，完整原始上下文亦保留于本任务的可见会话及上层对话归档。

## 1. 用户明确提出的编码原则

- 不尝试无损压缩全基因组；用确定性降维映射连接高维位点异质性与低维可识别动力学模型。
- 技术噪声 context 参考突变上下文、GC、重复区和 mappability 分层。
- 调控/片段 context 应携带 ChromHMM/染色质、核小体和片段属性。
- 克隆与进化角色可以编码 trunk/subclonal、driver/passenger 和 CHIP 风险。
- CN 与 multiplicity 必须保留为数值；不能粗暴离散化。
- 字典不能过细导致 sparse group 退化；编码规则应预注册、版本冻结，按 LOO/SBC 和预测增益决定保留或删除。

## 2. 用户 v1 原型中的字段

`err_sym = <mut_class>::<gc_bin>::<repeat_ctx>::<map_bin>`

`bio_sym = <clonality>::<driver_role>::<chip_tier>::<chrom_state>`

`loc_id = SHA256(build|chrom|pos|ref|alt)[:12]`

连续保留字段：`tumor_cn` 与 `multiplicity`。

## 3. 对用户 v1 的工程修订结论

- v1 的 mutation class 不等于 SBS96；SBS96 需要 6 类嘧啶中心替换 × 上下游各 4 种碱基 context。
- SBS96 描述生物学突变谱，不可直接作为测序技术错误率分布。
- `is_repeat=false` / `is_low_mappability=false` 不应作为缺失默认值；missing 应保留 unknown。
- clonality、CHIP、chromatin state、copy number、multiplicity 都可能依赖样本、组织、时间或克隆，不能一概当固定 locus 属性。
- 稳定位点身份应绑定实际 Assembly accession，而不只是 `GRCh38` 这种 build nickname。
- 技术错误建议使用层级部分池化，并保留平台、化学、UMI、run、read orientation、GC、重复区、mappability 等信息。

## 4. 用户要求扩大的研究对象

用户明确希望平台不限于人类基因，还要兼容：细菌、古菌、真菌、植物、动物、原生生物、病毒、细胞器及人工构建系统；研究基因历史、基因融合、微生物之间基因交换、真核杂交/渐渗、多倍体、人工基因工程，以及基因型—表型与分子互作。

## 5. 仓库关联

主癌症仓库：<https://github.com/yimeng2026/ctdna-modeling>

跨物种独立工程本地目录：`genome-evolution-platform/`
