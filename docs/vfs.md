# VFS 语义

## 目标

catamount 的挂载点要**骗过**普通的 shell 工具：`ls`、`cat`、`grep`、
`find`、`stat` 都应该正常工作，并且 `errno` 要说得对。

## inode

按 **node id** 分配，不按路径。

```python
# inode.py
def alloc(self, node_id: int) -> int:
    if node_id in self._by_node:
        return self._by_node[node_id]      # 同一个 node → 同一个 inode
    ...
```

`skills/demo/SKILL.md` 与 `resources/skill/demo/SKILL.md` 在 catalog 里是
**同一个 Node**（skill 文件既挂在 `skills/` 下，也作为 resource 暴露一次），
所以它们共享 inode，`nlink == 2`。

```bash
python -m catamount stats --config config.yaml
# inode 16: skills/demo/SKILL.md, resources/skill/demo/SKILL.md
```

这是 `eval core` 的 `skill_hardlink` 任务在验的东西。

## handle 快照

```python
# handle.py
class FileHandle:
    def __init__(self, ino, body, mode):
        self._body = bytes(body)      # 拷一份
        self._pos = 0
    def read(self, n):
        chunk = self._body[self._pos:self._pos + n]
        self._pos += len(chunk)
        return chunk
```

`open` 时拷一份内容。之后 catalog 被 refresh 也不影响本次读。

**为什么**：如果 `read` 时才去 catalog 取，读 1 MB 文件读到 600 KB 时
服务器返回新版本，前后两半来自不同版本。这不是"新鲜度好"，这是数据损坏。

## errno 映射

| 场景 | errno | 绝不能是 |
|---|---|---|
| 路径不存在 | `ENOENT` | — |
| 只读挂载上写 | `EROFS` | **EIO** |
| 资源无法读取 | `EACCES` | EIO |
| 参数超 8 MiB | `EABI`（自定义） | EIO |
| 预算超限 | `ENOSPC` | EIO |

**绝不返回 EIO** 是 `vfs/oserror_map.py` 里明写的规则。原因：

- `EIO` → agent 判断"IO 瞬时故障，重试" → 重试 3 次 → 报"文件系统故障"
- `EROFS` → agent 判断"这是只读挂载" → 立刻换策略（写 /tmp）

这个差别在长任务里会被放大：一个 agent 跑 40 轮，其中 10 轮浪费在重试
只读写操作上，是很常见的失败模式。

## readdir 必须含 `.` 和 `..`

```python
def ls(self, path: str) -> list[str]:
    return [".", ".."] + sorted(entries)
```

少这两个会让 `find . -maxdepth 1` 这类命令的行为偏移，`grep -r` 也可能
在某些实现里跳过该目录。

## 写操作四种全拒

```bash
python -m catamount eval --suite runtime
# ✅ readonly   4/4 个写操作被拒绝
```

`write` / `unlink` / `mkdir` / `rename` 全部 `EROFS`。没有例外，没有
"root 可以写"的特权分支——只读是设计前提，不是权限配置。

## 空目录不出现

只有资源的服务器不应该出现空的 `tools/` 和 `skills/`。

```bash
# eval core 的 no_empty_dirs
✅ no_empty_dirs   只有 resources 的服务器不出现 tools/（实际 ['resources/']）
```

因为空的 `tools/` 会让 agent 以为"这服务器有工具但没加载出来"，从而去
排查一个不存在的问题。
