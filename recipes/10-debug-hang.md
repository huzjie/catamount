
# 配方 10：挂载卡住了怎么查

## 场景

`python -m catamount mount` 一直不返回，或者 `ls` 卡住。

## 三步定位

### 第一步：看是握手卡还是分页卡

```bash
# 只握手，不发现
python -m catamount probe --config config.yaml --stage init

# 握手 + 第一页工具
python -m catamount probe --config config.yaml --stage first-page
```

如果 `--stage init` 就卡住 → 传输层问题。
如果 `init` 快、`first-page` 卡 → 服务器 `tools/list` 慢或死循环分页。

### 第二步：看分页有没有边界

```bash
# 限制最多 3 页
python -m catamount probe --config config.yaml --max-pages 3 --verbose
```

如果 3 页都返回同样的 `nextCursor`，服务器有分页 bug（游标不前进）。
catamount 的 `drain()` 会在游标重复时中止并报 `ProtocolError`。

### 第三步：看预算

```bash
python -m catamount mount --config config.yaml --dry-run
```

`--dry-run` 只发现不建挂载，并且打印预算账本。如果节点数疯长，
说明服务器在返回"每个 endpoint 一个资源"这种爆炸结构。

## 常见根因

| 症状 | 根因 | 修法 |
|---|---|---|
| `init` 卡住 | stdio 子进程没输出 | 手动跑 `npx ...` 看它是否启动 |
| `init` 卡住（http） | 端点要认证 | 配 headers / 用 `probe --verbose` 看 401 |
| 分页卡 | `nextCursor` 不前进 | 服务器 bug；用 `--max-pages` 兜住 |
| 发现超慢 | 每个资源都 `read` | 正常，但可以 `include_prompts: false` 减量 |
| 内存涨 | 预算没生效 | 检查 `catalog.max_nodes` 是否被调得过大 |

## 为什么不无限等

`Mount` 的所有操作都有超时（`tools.default_timeout_s`，默认 120s）。
超时后返回 `status 2` + `{"error": "timeout"}`，而不是永远挂着。

**"卡住"比"报错"坏得多**：agent 遇到报错会换策略，遇到卡住只会等待。

## 边界

- `probe` 走的是同一套 transport，所以它能定位 90% 的问题。
- 剩下 10% 是服务器自己 hang 在某个 tool call 里。用
  `tool-run --background` 加超时兜。
