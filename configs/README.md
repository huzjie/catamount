# 预设配置

每个文件都能被 `--config` 直接加载。`doctor` 会逐个验一遍。

| 文件 | 用途 |
|---|---|
| `minimal.yaml` | 最小可用，一个 fixture |
| `default.yaml` | 等价于仓库根的 `config.yaml` |
| `named-mount.yaml` | 按服务器分目录（根是 `~server-docs/`） |
| `collision.yaml` | 两个服务器都有同名工具，验前缀 |
| `resources-only.yaml` | 只有资源，验空目录不出现 |
| `stdio-filesystem.yaml` | 接真实 MCP 服务器（stdio） |
| `http-gateway.yaml` | 起 HTTP 控制面 |
| `large-budget.yaml` | 大预算（技术上限，非推荐值） |
| `tight-budget.yaml` | 紧预算，验 BudgetExceeded |
| `nasty-names.yaml` | 恶心名字 fixture |
| `replay.yaml` | 录制/回放配置 |
| `bench.yaml` | 基准配置 |
| `eval.yaml` | 评测配置 |

## 全部验一遍

```bash
for f in configs/*.yaml; do
  echo "--- $f"
  python -m catamount config --config "$f" --validate
done
```

注意：`tight-budget.yaml` 和 `stdio-filesystem.yaml` 的 `config --validate`
会通过（语法没问题），但 `mount` 会失败（预算超限 / 没有 npx）。这是
预期行为——**配置合法性**和**运行时可行性**是两件事。
