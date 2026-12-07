
# 配方 01：200+ 工具的服务器，上下文塞不下

## 场景

一台 MCP 服务器有 200 个工具。`tools/list` 的 JSON 约 40 万 token。
直接塞进 system prompt，agent 每轮都背这个包袱，而且选错率高。

## 配置

```yaml
# configs/large-server.yaml
mount:
  named: false
  readonly: true
catalog:
  max_nodes: 262144          # 200 工具 + 数千资源够用
  max_bytes: 67108864
  include_prompts: false     # 不挂 prompts，少一类噪音
naming:
  collision_prefix: true
tools:
  default_timeout_s: 120
server:
  - name: big
    transport: stdio
    command: npx
    args: ["-y", "@example/big-mcp-server"]
```

## 命令

```bash
python -m catamount probe --config configs/large-server.yaml
python -m catamount mount --config configs/large-server.yaml
python -m catamount ls --config configs/large-server.yaml tools | wc -l
python -m catamount ls --config configs/large-server.yaml tools | grep -i page
```

## 期望输出

```
$ python -m catamount ls --config configs/large-server.yaml tools | wc -l
204

$ python -m catamount ls --config configs/large-server.yaml tools | grep -i page
fetch_page
get_page_html
paginate_results
```

## 为什么

关键不是"减少 token"，而是**把发现从一次性的上下文注入改成按需的文件查询**。

- 上下文注入：200 个 schema，永久占用，用 3 个
- 文件查询：`ls | grep` 输出 3 行，用完就释放

用 `probe` 先看一眼很值得：很多"200 个工具"其实是同一族工具的变体
（`get_user_by_id` / `get_user_by_email` / `get_user_by_name`），
这类服务器应该建议它的作者合并，而不是在挂载器这边想办法。

## 边界

- 工具数 > 5000 时，`ls tools/` 本身就超长。要配合 `--scope` 分层，
  或者用 `named: true` 按服务器分目录。
- 如果工具名毫无命名规律（`op1`、`op2`…），grep 不work。这时候唯一
  的办法是读 description，那就回到原问题了——**这不是挂载器能解决的**。
