# GEP ↔ ctdna-modeling 证据等级映射（M1 冻结）

版本：`gep_ctdna_evidence_mapping_v1`
机器可读来源：[evidence_mapping.json](evidence_mapping.json)（M4 的 contract 以此为唯一来源）。

## 1. 为什么是双轨而不是合并

| | GEP（`src/genome_evolution/evidence.py`） | ctdna-modeling |
|---|---|---|
| 枚举 | `source_reported` → `computed` → `independently_reproduced` → `experimentally_validated` → `externally_validated` | `generated` → `executed` → `machine_checked` → `numerically_reproduced` → `externally_validated` |
| 轴 | 谁说的、复算到什么程度 | 产物跑到什么程度、机器检查到什么程度 |

GEP 没有「机器校验通过」这一档，ctdna 没有「provider 直接报告」这一档。强行合并会丢信息，因此：

- `level` 保持 GEP 五级枚举，**不变**；
- 新增可选字段 `provenance_origin`、`verification_flags`、`consumer_level_hint`（只读派生）、`grade_cap`；
- `consumer_level_hint` 一律由 `derive_consumer_level()` 生成，禁止手写。

## 2. 派生规则（唯一口径）

```
if verification_flags.externally_validated:      -> externally_validated
elif verification_flags.numerically_reproduced:  -> numerically_reproduced
elif verification_flags.gate_passed:             -> machine_checked
elif level == "computed" or origin == "local_run": -> executed
else:                                            -> generated
```

等级下界（`level_floor`）：

| flag = true | 要求的最小 `level` |
|---|---|
| `gate_passed` | `computed` |
| `numerically_reproduced` | `independently_reproduced` |
| `externally_validated` | `externally_validated` |

## 3. 三个失败码

| 码 | 触发 | 例子 |
|---|---|---|
| `LEVEL_BELOW_FLOOR` | flag 声称的强度高于 `level` | `gate_passed=true` 但 `level=source_reported` |
| `FLAG_UNBACKED` | 任一 flag 为 true，但没有 `flag_evidence_ref` | `numerically_reproduced=true` 且无 run 引用 |
| `HINT_OVER_CAP` | `consumer_level_hint` 超过 `grade_cap`，或导出未验证的外部验证级 | `grade_cap=computed` 却导出 `externally_validated` |

注：M1 的 `FLAG_UNBACKED` 检查口径是「只要有 true 的 flag，就必须提供非空 `flag_evidence_ref`」——
spec §4.5 示例中的引用是 run/release ID 而非 flag 名，故不要求逐 flag 对应字符串。

## 4. 五条 fixture（`tests/fixtures/evidence_mapping/`）

| 文件 | 命中分支 | 说明 |
|---|---|---|
| `01_generated.json` | `generated` | provider 直接声明、我们未校验（OMA 声称某 group） |
| `02_executed.json` | `executed` | 脚本实际跑过并留日志（`toolrun` 记录） |
| `03_machine_checked.json` | `machine_checked` | 59 条 live harvest 通过 JSON Schema + 幂等导入 |
| `04_numerically_reproduced.json` | `numerically_reproduced` | OMA `P04637` 的 response_sha256 三次独立脚本一致 |
| `05_externally_validated.json` | `externally_validated` | 假设性外部验证；`grade_cap=computed`，导出必须被拒 |

## 5. 禁用清单

- 不得用 ctdna 等级覆盖 GEP `level`；
- 不得写 flag 而不给 `flag_evidence_ref`；
- 不得手工填写或事后修改 `consumer_level_hint`；
- 不得以 `machine_checked` 冒充 `independently_reproduced`；
- 在真实外部验证记录出现前，不得导出 `externally_validated`。

## 6. 已知缺口

- 当前**没有任何记录**达到 `externally_validated`；该档只保留接口与拒绝路径。
- `evidence_status`（candidate/supported/validated/rejected/uncertain）与 `level` 正交，
  本轮只作为附加字段允许出现，尚未纳入校验（M4 再收紧）。
