# eval — 评测

## 职责

10 个任务、4 个套件、3 种报告格式。验 VFS 语义，不是"能不能 import"。

## 关键符号

| 符号 | 作用 |
|---|---|
| `run_eval(config_path=, suite=, seeds=)` | 跑一个套件 |
| `SUITES` | `{smoke, core, naming, runtime}` |
| `TASKS` | 10 个任务函数 |
| `as_json` / `as_markdown` / `as_tsv` | 报告格式 |
| `summary_line(result)` | 一行摘要 |

## 用法

```python
from catamount.eval.run import run_eval, SUITES
from catamount.eval.report import as_markdown

r = run_eval(config_path="config.yaml", suite="core")
print(r["passed"], "/", r["total"], f'{r["elapsed_ms"]:.1f} ms')
for task in r["tasks"]:
    print("✔" if task["ok"] else "✘", task["name"], task["detail"])

print(as_markdown(r))
```

## 不变量

1. **每个任务返回 `(ok, detail)`**。`detail` 必须有信息量——失败时
   它就是唯一的线索。
2. **`detail` 里带实际值**，比如 `tools = [...]` 而不是"collision failed"。
3. **任务不能依赖 fixture 的偶然性**。`collision` 曾因为 docs fixture
   里没有 `search` 而从第一天起就不可能通过（假绿）。
4. **断言前先手算期望值**。对不上时先怀疑断言。

## 什么时候别用它

- 不要用它代替单元测试。`tests/` 有 96 个 unittest 覆盖更细的边界。
- 不要把 `eval` 输出当性能基准——用 `bench`。
- `--suite core` 约 60ms，`smoke` 约 15ms。要极快就 `smoke`。
