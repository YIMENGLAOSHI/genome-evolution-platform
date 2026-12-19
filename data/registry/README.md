# `data/registry/` — 账本 JSONL 落盘位置

本目录是 **G4 账本门**（`scripts/ledger_gate.py`）的默认输入，也是 JSONL 权威副本的位置
（SQLite 只作查询索引，见 `docs/ARCHITECTURE_cross_species_evidence_infra.md` §2.2）。

- 集合名 = 文件名（`events.jsonl`、`assertions.jsonl`、`interactions.jsonl`、`provenance.jsonl` …）。
- 记录必须带 `record_id`；断言类集合（events / assertions / interactions / observations）还必须有
  可解析的 `provenance_ref`。
- 追加式：同一 `record_id` 不得改写，状态变化用新记录 + `supersedes` 表达。

当前为空：M3 第一组只落地**门**，还没有写入器。空目录下 `ledger_gate.py` 报 `skip`（不伪装成 `pass`）。
