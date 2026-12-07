# vfs — 虚拟文件系统

## 职责

把 catalog 暴露成 POSIX 语义的只读文件系统：inode、handle、readdir、
errno。目标不是"能读"，而是"能骗过普通 shell 工具"。

## 关键符号

| 符号 | 作用 |
|---|---|
| `Mount(catalog, namespace, config=)` | 挂载点主体 |
| `Mount.ls(path, long=False)` | 列目录（带 `.` / 非根带 `..`） |
| `Mount.read_all(path)` / `read_text` | 读整个文件 |
| `Mount.open(path, flags="r") -> fd` | 打开，拿快照 |
| `Mount.read(fd, count=-1)` | 按偏移读 |
| `Mount.close(fd)` | 关闭，释放 handle |
| `Mount.getattr(path) -> Inode` | ino / size / mode / is_dir |
| `Mount.lookup(path)` | 拿 node（`{"kind","ref","server",...}`） |
| `Mount.search(needle, scope=)` | 按关键词找路径 |
| `Mount.exec_tool(path, argv)` | 执行 `tools/` 下的脚本 |
| `Mount.refresh()` | 重新发现并重建（见 refresh_bridge） |
| `Mount.summary()` / `digest()` | 统计 / 整树指纹 |
| `InodeTable` / `FileHandle` / `HandleTable` | inode 与句柄表 |
| `OsError` / `raise_for(cond)` / `to_errno` | errno 映射 |

## 用法

```python
from catamount.catalog.builder import build_catalog
from catamount.namespace.layout import build_paths
from catamount.vfs.mount import Mount

cat = build_catalog(specs, handler_factory=factory)
mount = Mount(cat, build_paths(cat), config={"mount": {"named": False}})

mount.ls("tools")                       # ['.', '..', 'fetch_page', ...]
mount.read_all("tools/fetch_page")      # bytes（Bash 脚本源码）

fd = mount.open("resources/docs/guide/install")
chunk = mount.read(fd, 20)
mount.close(fd)

mount.getattr("skills/demo/SKILL.md").ino   # 与 resources/skill/... 相同
```

## 不变量

1. **inode 按 node id 分配**，不按路径。同一 Node 的多个路径共享 inode
   （硬链接语义，`nlink` 表现为多路径同号）。
2. **`open` 拿快照**。之后 `refresh` 不影响已打开的 fd。
3. **写操作一律 `EROFS`**，绝不 `EIO`。`EIO` 会让 agent 重试；
   `EROFS` 才会让它换策略。
4. **只读的四种写操作**：`write` / `unlink` / `mkdir` / `rename`。
5. **根目录没有 `..`**（根没有上级可出去），非根目录有。
6. **`exec_tool` 收 argv 列表**，不是 dict。返回 `{code, stdout, stderr}`。

## 什么时候别用它

- 不要用它当通用文件系统（写、追加、seek 写都不支持）。
- 不要在多线程里共享同一个 fd（handle 的偏移不是线程安全的）。
- 不要把 `exec_tool` 当作"安全的沙箱"——它执行的是挂载点里的 Bash
  脚本，脚本内容来自 MCP 服务器。信任边界在服务器那边。
