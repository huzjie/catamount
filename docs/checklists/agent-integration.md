# Agent 集成检查单

把 catamount 接给 agent 用之前，逐条确认。这些点是「接了之后会疼」的地方。

## 提示词必须交代的四件事

- [ ] **写操作返回 EROFS 是设计，不是故障。** 别让 agent 反复重试写。
- [ ] **碰撞前缀规则。** `alpha__search` 的 `alpha__` 是服务器名，
      不存在裸的 `search`。
- [ ] **路径里的 `%XX` / `~empty` 是编码，不要手工解码。**
- [ ] **发现是两轮**：先 `ls` 看有什么，再 `cat <name>/help` 看怎么用。

`prompts/` 下有现成模板：`namespace-reasoning.md`、`tool-calling.md`、
`multi-server-routing.md`。

## 工具循环防护

- [ ] agent 有没有「同一个 `ls` 调了 5 次」的循环？
      加一句「如果 `ls` 结果和上次一样，说明目录没变，去下钻」
- [ ] agent 有没有「上一次读失败，换个路径再读，又失败」的螺旋？
      加一句「同一个文件读失败两次就停下问用户」

## 成本

- [ ] 工具数 < 15 就别上 catamount（见 `recipes/16-token-budget-planning.md`）
- [ ] `k`（一次任务读几个 help）设为 4 左右，别设 10
- [ ] 大目录用 `find --prefix` 而不是翻页

## 延迟

- [ ] 单轮问答任务加 10-30ms 延迟能接受吗？不能就别全迁
- [ ] 高频调用加一层 `which()` 缓存（内存字典，不是每次都查）

## 错误处理

- [ ] agent 的代码捕的是 `OSError` 并检查 `errno`，不是只捕 `PermissionError`
- [ ] `exit_code == 3`（纯文本）当成功处理，别当错误
- [ ] 工具业务错误（`exit_code == 2`）只重试**一次**

`prompts/failure-triage.md` 是完整的错误分诊表。

## 安全

- [ ] 挂载点里没有 `secrets/`、`*.key`、`*.pem` 这类 resource
      （用 `find --prefix-any` 查）
- [ ] 知道 `exec_tool` **有副作用**——catamount 只读，但上游工具可能改状态
- [ ] 多租户用多实例隔离，不是在配置里加 ACL

## 验收

- [ ] 跑一遍 `examples/08_agent_discovery.py` 看完整链路
- [ ] 用一个真实任务测：agent 能不能自己发现对的工具？
- [ ] 对比 token：改造前后各跑一次，数字记下来
- [ ] 故意让一个工具调用失败，看 agent 的反应是否符合 `failure-triage.md`
