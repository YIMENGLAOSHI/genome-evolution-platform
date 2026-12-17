# Evolutionary Event Ledger：事件本体与证据门槛

| 事件 | 不可混淆的概念 | 最低关键证据/替代解释 |
|---|---|---|
| Duplication | 一个祖先基因形成多个副本 | gene tree、synteny、copy-number；考虑 polyploidy 和注释冗余 |
| Loss | 某谱系丢失祖先基因 | 组装完整度、同源搜索、注释质量；缺失记录不等于真实丢失 |
| Fusion/Fission | 基因结构层面的融合/分裂 | junction/breakpoint、转录证据、结构域架构；区分癌症转录融合 |
| HGT | 遗传物质跨谱系转移 | sequence homology、gene tree/profile、taxon sampling、contamination screen、移动元件/共线性；需评估ILS、垂直遗传和复制丢失 |
| Hybridization | 生殖谱系间杂交形成后代 | 双亲谱系、全基因组/网络证据、样本群体背景 |
| Introgression | 杂交后基因片段进入另一群体 | local ancestry/tract、D-statistics 或其他群体遗传证据、替代模型 |
| Polyploidization | 全基因组或染色体组倍增 | 核型、基因组大小、共线性、同源亚基因组证据 |
| Endosymbiotic transfer | 内共生体遗传信息转至宿主基因组 | 细胞器/核定位、系统发育、基因组整合证据 |
| Viral recombination | 同一或不同病毒基因组片段重组 | breakpoint、片段相位、样本/测序质量 |
| Viral reassortment | 分节段病毒的完整片段重新组合 | 分节段系统发育和样本层面的共存证据 |
| Artificial construct | 人工设计/构建的遗传构件 | 直接登记、构建记录、序列哈希、可核验 provenance；序列相似性不能单独判定人工来源 |
| Genome edit | 对已有基因组/构建体做工程修改 | before/after、工程记录、样本链路和实验记录 |

## 状态定义

`candidate` = 算法候选；`supported` = 多条独立证据支持；`validated` = 独立方法或实验验证；`rejected` = 被证伪；`uncertain` = 现有证据不能区分替代解释。

严禁把候选事件自动升级为确认事实。独立性以 `independence_group` 标识，避免同一原始数据的多个数据库镜像造成证据数量虚增。
