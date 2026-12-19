# `data/registry/` — 账本 JSONL 落盘位置

本目录是 **JSONL 权威副本**，也是 G4 账本门（`scripts/ledger_gate.py`）的默认输入；
SQLite（`registry.sqlite`）只是查询索引，`.gitignore` 忽略，不随仓库分发（见
`docs/ARCHITECTURE_cross_species_evidence_infra.md` §2.2）。

## 写入方式

**只能经 `scripts/ledger_append.py` 写入**，不要手写或手改 JSONL：

```bash
python scripts/ledger_append.py --collection not_verified \
    --record-json '{...}' --producer-run-id run:xxx
python scripts/ledger_append.py --verify    # 链与索引一致性
```

写入器强制 `record_id` / `record_type` / `schema_version` / `provenance_ref` /
`producer_run_id` / `created_utc`，并为每行生成 `chain_sha256` 与 `prev_sha256`。

## 当前集合

| 文件 | 内容 |
|---|---|
| `provenance.jsonl` | provider 记录快照的来源（OMA / UniProt），`content_sha256` 指向被引用产物的摘要 |
| `not_verified.jsonl` | NV 登记册：release 明确未验证的条目，与 `release.json.not_verified` 双向校验 |

追加式：同一 `record_id` 不得改写；状态变化用新记录 + `supersedes` 表达。
