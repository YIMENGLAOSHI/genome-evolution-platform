# ruff 基线（M1-K2a）

日期：2026-12-18
ruff：`0.17.6`（`pyproject.toml` 的 `dev` extra 与 `requirements.lock` 同版本）
规则集：`select = ["E", "F", "I", "UP", "B", "SIM"]`，`ignore = []`，`line-length = 100`
检查范围：`ruff check src tests scripts integration`（`extend-exclude` = `archives`、`data`、`conversation_archive`、`docs/delivery_2026-12-17`）

## 首轮清账记录

| 阶段 | `ruff check` 计数 | 说明 |
|---|---:|---|
| 规则集切换前（仅 `E9,F`） | 0 | 旧规则只挡语法级错误 |
| 切换后、未修复 | 505 | `E501` 203 / `E701` 108 / `I001` 72 / `E702` 64 / `E401` 32 / `UP045` 12 / `E402` 7 / `UP035` 3 / `E741` 2 / `B904` 1 / `B007` 1 |
| 执行 `ruff check --fix` 后 | 476 | 自动修复 90 条（导入排序、合并 import、`Optional`/`typing` 现代化） |
| 执行 `ruff format` 后 | 54 | 行超长与单行多语句由格式化消除 |
| 手工清理后 | **0** | 见下 |

`ruff format --check` 首轮：67 个文件需重排、6 个已符合。

## 手工清理的类别

- `E402`：脚本需先 `sys.path.insert(0, ROOT/"src")` 再导入本地包，逐行标注 `# noqa: E402`，
  仅限这一处不可避免的路径注入；规则集未缩减。
- `E501`：超长字符串按隐式拼接折行，字符内容保持不变。
- `E741`：`l` → `line` / `label`。
- `B904`：`raise ValueError(...) from exc`。
- `B007`：未使用的循环变量改 `_tid`。

## 约束

- 规则集只允许扩大，不允许缩减；`ignore` 保持为空。
- `ruff check` 与 `ruff format --check` 后续只允许下降（当前均为 0）。
- 基线计数变更需在本文件追加一行说明，并与 `tests/BASELINE_COUNT`（测试收集数）区分开。
