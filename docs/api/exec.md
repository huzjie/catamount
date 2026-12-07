# exec — 执行与导出

## 职责

工具执行器、JSON 输出整形、文件树导出、操作回放。

## 关键符号

| 符号 | 作用 |
|---|---|
| `Executor(specs, handler_factory=)` | 按服务器名路由 |
| `Executor.call(server, tool, args)` | 一次调用 |
| `run_tool(...)` | 服务器外独立调用 |
| `pick_payload` / `render` / `shape_of` | JSON 整形 |
| `export_tree(mount, dest, executable=True)` | 导出成真实文件树 |
| `verify_export(mount, dest)` | 校验 |
| `digest_tree(dest)` | 整树指纹 |
| `Recorder` / `Player` / `default_ops` | 录制 / 回放 |

## 用法

```python
from catamount.exec.executor import Executor
from catamount.exec.export import export_tree, verify_export, digest_tree
from catamount.exec.replay import Recorder, Player, default_ops

mount.executor = Executor(specs, handler_factory=factory)
out = mount.exec_tool("tools/fetch_page", ["--path=/a"])
# {'code': 3, 'stdout': b'...', 'stderr': b''}

report = export_tree(mount, "./artifacts/tree")
check = verify_export(mount, "./artifacts/tree")
print(digest_tree("./artifacts/tree"))

ops = default_ops()
first = Player(mount).play(ops)["digest"]
second = Player(mount).play(ops)["digest"]
assert first == second
```

## 不变量

1. **`export_tree` 先清只读位再写**。覆盖已存在的只读文件会
   `PermissionError`（Windows 更严格）。
2. **`verify_export` 的 `exec_bit_applicable` 在 Windows 上是 `False`**。
   没有 POSIX 执行位，这不是失败。
3. **`digest_tree` 是"路径+大小+内容哈希"的 sha256 前 16 位**。两次导出
   可比对，用于判断"服务器行为有没有变"。
4. **回放 digest 相同 = 可复现**。不同几乎一定是 set 迭代顺序 / 时间戳
   / 随机数 / 文件系统返回顺序。

## 什么时候别用它

- 不要用 `export_tree` 做增量同步。它是全量覆盖。
- 不要把 `Recorder` 的 jsonl 当作审计日志（它没有身份/时间）。
- 不要在 Windows 上期望导出的工具文件真的可执行——用
  `python -m catamount tool-run` 或 WSL。
