# 18 · 从「工具清单」迁移过来

**场景**：你现在的做法是把 MCP `tools/list` 的结果整个塞进 system prompt。
想迁到 catamount 的按需发现。

## 迁移不是重写

两个做法能共存。先用 catamount 处理「大而少用」的工具，保留 prompt 里
「小而常用」的那几个。

## 第一步：量一下基线

```python
import json
tools = mcp_client.list_tools()
total = sum(len(json.dumps(t)) for t in tools)
print(f"{len(tools)} tools, {total} bytes ≈ {total//4} tokens")
```

如果这个数小于 5k token，**别迁**。收益不够覆盖复杂度。

## 第二步：分类

```
常用（每次任务都用）  → 留在 system prompt
偶发（少数任务用）    → 走 catamount
几乎不用但存在        → 走 catamount，甚至考虑从 server 里删掉
```

经验比例大概是 10% / 40% / 50%。

## 第三步：只把「偶发」那批挂出去

```yaml
mcp:
  servers:
    - name: big-toolbox
      command: npx
      args: ["-y", "@my/big-toolbox-mcp"]
catalog:
  max_nodes: 262144
```

system prompt 里保留常用工具，加一句：

> 还有一批工具在 `/mnt/cm/tools/` 下。需要时先 `ls` 再 `cat <name>/help`。

## 第四步：改 agent 的调用路径

从「函数调用」变成「先发现再调用」是两轮。加一层缓存：

```python
_TOOL_PATHS = {}

def call(tool_name, argv):
    path = _TOOL_PATHS.get(tool_name) or cm.which(tool_name)
    _TOOL_PATHS[tool_name] = path
    return cm.exec_tool(path, argv)
```

`which` 只在第一次查，之后走内存字典。

## 第五步：盯两个数

- `catalog --stats` 的 `nodes`：涨得太快说明上游在膨胀
- agent 每轮的 `ls` 次数：如果每次都从根开始 `ls`，说明缓存没生效

## 会踩的坑

1. **碰撞前缀**：原来叫 `search` 的工具，迁移后可能变成 `alpha__search`。
   agent 的提示词要改。
2. **多一次往返**：单轮问答任务变慢 10-30ms。延迟敏感的场景别全迁。
3. **`exec_tool` 有副作用**：catamount 只读，但它调的上游工具可能改状态。
   只读挂载 ≠ 只读操作。

## 相关

- `docs/guides/agent-tool-discovery.md`
- `recipes/12-cost-of-discovery.md`
- `prompts/search-playbook.md`
