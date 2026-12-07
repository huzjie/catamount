# 实现笔记：`catamount/vfs/`

## 职责

在 catalog 之上实现 POSIX 语义。这一层的每处「偏离标准」都是刻意的。

## 关键文件

| 文件 | 内容 |
|---|---|
| `inode.py` | node id → inode 分配（同 node id 同 inode = 硬链接） |
| `handle.py` | open 产生的 handle，固定快照视图 |
| `oserror_map.py` | 内部异常 → errno 的映射表 |
| `stats.py` | `stat` / `statvfs` 的字段填装 |
| `mount.py` | 对外入口 `Mount`，`read(fd, count)` / `readdir` / `stat` |
| `refresh_bridge.py` | refresh 时 handle 的存活管理 |

## 数据流

```
open(path)   → handle(fd, node_id, snapshot_ref)
read(fd, n)  → snapshot_ref.nodes[node_id].payload[offset:offset+n]
readdir(path)→ [".", ".."] + children_names
mkdir(path)  → raise OSError(EROFS)
```

`snapshot_ref` 是引用计数：只要还有 handle 持有，旧快照就不释放。
refresh 建新快照后，已有 handle 继续读旧的（这是 POSIX 的 `unlink` 语义类比）。

## 不变量

1. **只读永不 `EIO`**。所有内部异常必须映射到 `EROFS` / `ENOENT` / `EBADF`
   / `ENOTDIR` / `EISDIR` 之一。`EIO` 表示硬件错误，catamount 不制造这个。
2. **写 → `EROFS`（30），不是 `EACCES`（13）**。POSIX 语义。
3. **`readdir` 含 `.` / `..`**，但**根目录没有 `..`**。
4. **open 固定快照**：open 之后就算上游变了、refresh 了，读到的还是当时那份。
5. **同 node id 同 inode**：硬链接语义。`st_nlink` 是路径数。

## 踩过的坑

**`EIO` 是设计错误**

第一版把所有「不该发生」的异常都兜底成 `EIO`。结果上层探测代码看到 `EIO`
以为是磁盘坏了，重试十次。改成 `EROFS` 后上层逻辑立刻清晰。

这是 `adr/0007-readonly-errno.md` 的记录。

**handle 的 `read` 签名**

外部程序（C 写的）用 ioctl 通道，但 Python API 是 `Mount.read(fd, count)`。
曾经写成 `handle_read(fd)`，导致所有示例都要改。POSIX 形状最不容易记错。

**Windows 上的执行位**

`os.chmod(0o755)` 在 Windows 上只影响只读位，没有「执行位」概念。
所以 `verify_export` 里 `exec_bit_applicable = (os.name == "posix")`，
Windows 上报 `N/A` 而不是 `FAIL`。

**`refresh_invalidate_handles`**

默认 `false`：refresh 后旧 handle 还能读（读的是旧快照）。
设成 `true` 会让旧 handle 拿到 `EBADF`，好处是能立刻释放旧快照内存。
这是个内存 vs 兼容性的权衡，默认选兼容性。

## 接着读

`docs/api/vfs.md`；
`adr/0007-readonly-errno.md`；
`docs/ops/readonly-violations.md`（有人报「只读被违反」时看这个）。
