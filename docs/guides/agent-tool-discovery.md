# 场景指南：让 agent 用 ls 找工具

把 MCP 工具目录变成文件系统，agent 用最熟悉的 `ls` / `cat` 探索，而不是把上百个工具塞进 system prompt。

## 这件事是谁在什么情况下会遇到

你在写一个 agent，接了三台 MCP server，加起来 180 个工具。
把全部工具描述塞进 system prompt 是 60k token，一轮对话直接吃掉一半窗口。
而且其中 170 个工具这次任务根本用不上——但你不能预知是哪 170 个。

## 要解决的具体问题

需要一个「按需发现」的机制：agent 先看目录，判断哪块相关，再下钻，
最后只把真正要用的那几个工具的 schema 读进来。

关键约束：**发现过程本身不能靠又一轮 LLM 调用**（那等于把成本转了个位置）。
所以要用 agent 已经会的、零成本的、确定性的操作——`ls` 和 `cat`。


## 走一遍

1. 挂 catamount，根目录下有 `tools/`、`skills/`、`resources/`
2. agent 先 `ls /mnt/cm/tools`，看到 180 个条目，但只有名字（约 2k token）
3. 按名字猜哪几个相关，`cat /mnt/cm/tools/<name>/help` 拿到那个工具的完整 schema（约 300 token）
4. 只把这三四个工具的 schema 塞进上下文

成本从 60k 降到 2k + 4×300 ≈ 3.2k，**降 94%**。这个数字在
`bench` 的 `discovery` 场景里可以复现。

要点：**名字列表是廉价的、schema 是昂贵的、按需取**。
这正是 POSIX 目录语义天然提供的东西。


## 关键代码

```python
from catamount import Catamount
from catamount.config import loader

config = loader.load("configs/default.yaml")
cm = Catamount(config)

# agent 侧的三步
print(cm.ls("/tools"))                    # 180 个名字，廉价
print(cm.cat("/tools/search_docs/help"))  # 单个 schema，按需
path = cm.which("search_docs")            # 名字 → 完整路径（处理前缀）

# 实际调用
print(cm.exec_tool(path, ["--query", "vector db"]))

```

## 踩坑清单

- **别让 agent `ls -R`**：递归展开等于把全量塞进上下文，白干。要限制深度。
- **名字要有信息量**：`tool_1`、`tool_2` 这种名字让 agent 无从判断。
  catamount 不做重命名（那是上游的事），但你可以写个 `rename_map`。
- **`help` 别太长**：一个工具的 help 超过 800 token 就失去「按需」的意义了。
- **碰撞后裸名消失**：见 `docs/ops/naming-collision.md`，提示词里必须交代。


## 下一步

先跑 `examples/08_agent_discovery.py` 看完整链路，再读
`prompts/search-playbook.md`——那是给 agent 的搜索策略提示词模板。
