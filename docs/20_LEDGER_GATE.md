<!-- VERSION:auto -->
- 平台版本：genome-evolution-platform 0.2.1
- Schema bundle：genome_evolution_schema 1.0.1
- Locus Symbolizer：locus_symbol_schema 2.0.0
<!-- /VERSION:auto -->

# G4 账本门（M3 第一组）

对应 `ARCHITECTURE_cross_species_evidence_infra.md` §5.1 的 G4 行与 §6.1 的 M3 交付物之一：
把「证据模型」从文档里的约定变成**机器判定**。本组只做「同一批 JSONL 内部就能判死」的检查，
写入器、NV 双向校验、行 hash 链留给后续小组。

## 1. 输入与用法

```bash
python scripts/ledger_gate.py --strict            # 默认扫 data/registry/
python scripts/ledger_gate.py --strict --json     # CI 用（机器可读）
python scripts/ledger_gate.py --ledger-dir tests/fixtures/ledger_gate/valid
```

- 集合名 = 文件名（`events.jsonl`、`assertions.jsonl`、`interactions.jsonl`、`observations.jsonl`、`provenance.jsonl`）。
- 退出码：`0` 通过（含空账本的 `skip`）；`1` 有违规；`2` 账本目录不存在。
- **空账本报 `skip` 而不是 `pass`**：`data/registry/` 目前还没有写入器，不伪装成已验证。

## 2. 违规 code 与判据

| code | 判据 | 对应 §2.3 / §5.1 |
|---|---|---|
| `DOWNGRADE_OVERWRITE` | 同 `record_id` 的第二行状态更低（如 `supported → candidate`） | 禁止降级覆写，降级须新增 `supersedes` 记录 |
| `DUPLICATE_RECORD_ID` | 同 `record_id` 内容不同（状态未降） | 追加式：已存在行不得改写 |
| `DUPLICATE_RECORD` | 同一记录被原样重复追加 | 追加式（噪声，不是幂等） |
| `ILLEGAL_TRANSITION` | `supersedes` 链上 `candidate → validated` 这类跳级或回退 | 只允许 `candidate→{supported,uncertain,rejected}`、`supported→{validated,rejected}` |
| `DANGLING_SUPERSEDES` | `supersedes` 指向不存在的记录 | 降级/替换必须可追溯 |
| `PSEUDO_INDEPENDENCE` | `supported+` 的多个 `independence_group` 实际来自同一 `source_uri` | `independence_group` 是数据源指纹，镜像不算两组 |
| `EVENT_EVIDENCE_GATE` | 复用 `models.events.assess_event` 对 `supported+` 事件重放校验 | §2.3 事件必需证据类型 / HGT 独立复核 / 人工构建需文书 |
| `MISSING_PROVENANCE` / `DANGLING_PROVENANCE` | 断言类记录缺 `provenance_ref`，或指向不存在的 provenance | §5.1 G4 provenance 行 |
| `BAD_PROVENANCE` / `REDISTRIBUTION_OVERCLAIM` | provenance 字段不合法；未知许可却声明 `redistribution_allowed=true` | §5.1 G4 / G7 |
| `BAD_JSONL` / `MISSING_RECORD_ID` / `UNKNOWN_EVENT_TYPE` | 结构性错误 | — |

## 3. 故意注入的违规样本

`tests/fixtures/ledger_gate/` 下每个 `invalid_*` 目录只放一个集合文件，测试时把
`valid/provenance.jsonl` 一起拷进去，确保**每个样本只触发它自己那一类**：

| 目录 | 期望 code |
|---|---|
| `invalid_downgrade_overwrite` | `DOWNGRADE_OVERWRITE` |
| `invalid_duplicate_record_id` | `DUPLICATE_RECORD_ID` |
| `invalid_illegal_transition` | `ILLEGAL_TRANSITION` |
| `invalid_pseudo_independence` | `PSEUDO_INDEPENDENCE` |
| `invalid_dangling_provenance` | `DANGLING_PROVENANCE` |

`tests/test_ledger_gate.py` 对这 5 类逐条断言「注入即拦」，并断言合法样本 `codes == {}`。

## 4. 本组不做（留给 M3 后续小组）

- NV 登记册 ↔ `release.json.not_verified` 双向校验。
- 记录级 `record_type` / `schema_version` / `producer_run_id` 必填与 schema 路由（registry 不变量，属写入器）。
- 行级 hash 链（防止中间行被删）。
- 把 G4 接进发布门（G6）与 `release.json.gates`。
