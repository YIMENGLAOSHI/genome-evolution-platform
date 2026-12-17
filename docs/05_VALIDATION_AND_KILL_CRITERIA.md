# 质量、验证和停止规则

## 身份与注释 QA
- assembly accession/version 缺失：不得入正式 registry。
- gene ID 不带物种和组装：不得作为 gene instance。
- gene / transcript / protein 混用：拒绝导入。
- 同名基因不能自动认定同源。

## 同源和系统发育 QA
- Orthology 必须保存 provider、release、method；多个来源冲突时保留多个 assertion。
- gene tree 低支持节点不用于确认 HGT/duplication event。
- 物种取样稀疏、组装不完整和污染风险未评估时，HGT 只标 candidate。
- 同源家族拆分/合并必须能追溯到输入序列、软件和参数。

## 表型和互作 QA
- 共表达、相关性、物理互作、遗传互作、因果效应分开存储。
- 因果断言须有扰动/救援/遗传分离/干预等证据；单一相关性不足。
- 不跨物种、组织、细胞类型、发育阶段和环境强行合并效应。

## 符号化 QA
- SBS96 仅用于 SNV context；缺失上下文返回 unknown。
- technical error 只能由相应平台、化学和对照数据拟合；COSMIC 不替代 SEQC2。
- 每个 symbol version 固定 fingerprint；训练/验证划分按物种/家族/位点防泄漏。

## 主要 Kill criteria
- 身份映射冲突不可追踪：停止该批次导入。
- 模拟已知 orthology/HGT/hybridization 数据集上性能不优于简单基线：停止复杂模型。
- HGT 结论对物种取样、基因树构建或污染过滤极敏感：降级为 candidate。
- phenotype causal claim 无独立功能/干预证据：降级相关性。
- 数据源许可或样本权利不明确：不下载受控数据、不再分发。
