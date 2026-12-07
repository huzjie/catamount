# 场景指南：把 skill 当文件挂给 agent

prompt、检查清单、参考文档都是 MCP resource。挂成文件后，改文件就是改 agent 行为——不用重启、不用改代码、不用重新部署。

## 这件事是谁在什么情况下会遇到

你的 agent 行为由几段 prompt 控制：system prompt、几个场景 playbook、
一个输出格式规范。现在这些都在代码里当字符串常量。产品经理要改一句话，
你得改代码、走一遍 CI、发版。改错了要回滚整个版本。

而且 LLM 改 prompt 是个高频动作——每次改都发版是很荒谬的。

## 要解决的具体问题

把 prompt 移到 MCP resource，把 resource 挂成文件。这样：

- 改 prompt = 改文件（或者上游 server 改它的 resource）
- agent 每次启动 `cat` 一遍，自然拿到最新版
- 版本回滚 = 换回旧文件

**代价**：多一次 IO。但对 prompt 这种读一次用很久的东西，完全可以接受。


## 走一遍

`skills/demo/SKILL.md` 和 `resources/skill/demo/SKILL.md` 是**同一个 inode**——
catamount 按 node id 分配 inode，同一个 resource 在不同路径下出现只占一个 inode。
这不是 bug，是硬链接语义的正确实现。

跑一下看：

```bash
python examples/09_skill_files.py
```

输出里会打 `inode=16` 两次。这意味着：agent 无论从 `skills/` 还是
`resources/skill/` 读，读到的都是同一份；改了上游那份，两边同时变。


## 关键代码

```python
from catamount import Catamount
from catamount.config import loader
import os, stat

cm = Catamount(loader.load("configs/default.yaml"))
a = cm.stat("/skills/demo/SKILL.md")
b = cm.stat("/resources/skill/demo/SKILL.md")

assert a["st_ino"] == b["st_ino"], "同一 resource 应共享 inode"
print(f"inode={a['st_ino']}  硬链接计数={a['st_nlink']}")

# agent 侧：读 prompt
prompt = cm.cat("/skills/demo/SKILL.md")
print(prompt[:200])

```

## 踩坑清单

- **别在挂载点里存「本地自定义的 skill」**：那是只读的，写不进去。
  自定义 skill 应该放在另一条配置（`resources-only.yaml`）里，由你自己写个
  fixture server 提供。
- **`SKILL.md` 的编码**：catamount 原样透传字节，不看内容。如果上游是
  Latin-1 编码的文本，你 `cat` 出来就是乱码。这不是 catamount 的问题，
  但它不会帮你修。
- **大小**：超过 `max_bytes` 的 resource 会被预算拦住。


## 下一步

`recipes/07-agent-system-prompt.md` 讲了怎么把 skill 拼进 system prompt，
`prompts/system-full.md` 和 `system-minimal.md` 是两个极端版本，可以对比。
