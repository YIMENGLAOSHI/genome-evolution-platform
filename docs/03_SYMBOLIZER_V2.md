# Locus Symbolizer v2

## 设计原则

1. 不是无损压缩全基因组；是保留模型问题所需的上下文特征。
2. SBS96 是生物学突变上下文：6 种嘧啶中心替换 × 两侧各 4 种碱基。它不是平台错误率数据。
3. 技术错误率必须由 platform × chemistry × UMI mode × orientation × context × batch 的阴性对照/标准品实测或校准。
4. 未知重复区、可比对性、GC 或序列上下文显式为 unknown/null，不允许默认成 non_repeat/high_map。
5. clonality、CHIP、copy number、multiplicity 和 chromatin state 是样本/细胞/时间/测定依赖属性，不是永恒 locus 标签。
6. 连续量保持连续；稀疏类别是否合并由训练/校准集预先规定阈值，在独立验证集冻结评估。

## 输出

`symbolize_locus()` 返回 assembly accession 与 taxon 绑定的 `locus_id`、mutation class/SBS96、CpG上下文、GC连续值、repeat和mappability、平台/化学/UMI/方向，以及 schema fingerprint。

动态属性使用 `dynamic_biology_context()` 独立保存。技术噪声分组键不是噪声率本身；误差先验需要观测数据、深度、空白样本、批次和过度离散估计。

## 扩展

MNV、DBS、INDEL、SV 需要各自规范，不应强行编码进 SBS96。跨物种 motif 上下文必须按具体参考组装与链方向标准化。
