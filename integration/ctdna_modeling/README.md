# 与 ctdna-modeling 的集成边界

该目录提供桥接约定，不复制或取代 ctdna-modeling 的核心分析链路。

ctDNA 分支只消费：assembly-scoped `gene_instance_id`；versioned gene family / orthology assertion；sample-time scoped copy-number and clone assignment；locus symbol v2 的 sequence/technical context；evidence/provenance references。

ctDNA 分支不得把跨物种同源关系直接当作癌症中的功能因果；不得把 COSMIC SBS96 当作技术错误率；不得把 CHIP tier、chromatin state、copy number 或 clonality 存成永久 locus attributes。

迁移时建议新增 `symbol_context` 字段，并在审计日志记录 `schema_version` 与 `schema_fingerprint`。当前仅提供本地适配约定，不修改远端 GitHub 仓库。
