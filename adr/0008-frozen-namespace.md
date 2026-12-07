# ADR 0008：catalog 构建完立即冻结命名空间

- 状态：已采纳
- 日期：2026-12-01
- 依赖：ADR 0002

## 背景

`refresh` 会重新发现，可能带来新工具（新路径）。如果允许随时加路径，
那么一个正在遍历的 `find` 可能遍历到一半时目录结构变了。

## 选项

**A. 允许动态增删路径**：灵活，但遍历会看到不一致的快照。

**B. 冻结，refresh 时重建整个 Namespace**：结构稳定。

## 决定

选 B。

## 理由

A 的问题是"遍历期间结构变化"是一个**极难调试**的失败：`find` 可能
漏掉一个刚加的文件，也可能访问到一个刚删的（`ENOENT`）。agent 会认为
"这个目录不稳定"，然后做出奇怪的决定。

B 的代价是"新工具要 remount 才能看见"。但这不是损失：
`refresh` 之后重建 Namespace，代价是 O(n) 的一次遍历，实测 200 节点
约 12 ms。

实现上用 `_frozen` 标志：`freeze()` 后任何 `add_*` 都抛
`RuntimeError("namespace is frozen; remount to pick up new names")`。

## 代价

1. **refresh 是全量重建**，不是增量。200 节点 12 ms，26 万节点
   会到秒级。缓解：refresh 本身是显式操作，不做成自动定时。
2. **handle 持有的快照与 Namespace 无关**，所以 refresh 不影响已打开的
   文件（见 ADR 0006）。

## 怎么验证

```python
ns.freeze()
with pytest_raises(RuntimeError):
    ns.add_file("tools/new", node)
```

或者直接：

```bash
python -c "
from catamount.namespace.layout import Namespace
ns = Namespace(); ns.freeze()
try:
    ns.add_file('x', {})
except RuntimeError as e:
    print('OK:', e)
"
```
