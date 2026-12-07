
# 示例

每个都能独立跑：

```bash
python examples/01_hello_mount.py
```

或者一次跑全部：

```bash
python scripts/run_examples.py
python scripts/run_examples.py 03 07    # 只跑这两个
```

| 编号 | 示例 | 讲什么 |
|---|---|---|
| 01 | `hello_mount` | 最小挂载：建 catalog、算路径、列根目录 |
| 02 | `list_and_cat` | 遍历 + 读文件 |
| 03 | `search_tools` | 按关键词找工具，读 `payload["tool"]` 的 schema |
| 04 | `exec_tool` | `exec_tool(path, argv)` 的三种状态码 |
| 05 | `namespace_codec` | 编解码的两条硬判据（可逆 / 不逃逸） |
| 06 | `abi_frames` | 4096 字节帧往返 + ioctl 请求号 |
| 07 | `vfs_stats` | inode、硬链接组、路径深度分布 |
| 08 | `readonly` | 四种写操作必须 EROFS，不能 EIO |
| 09 | `two_servers` | 同名冲突加前缀，唯一名保持 |
| 10 | `export_tree` | 导出真实文件树 + 校验 digest |
| 11 | `prompt_gen` | 渲染运行时提示词 + 契约审计 |
| 12 | `http_server` | HTTP 控制面（守护线程，不阻塞） |
| 13 | `bench` | 4 套基准，build / lookup 的 p50/p90/p99 |
| 14 | `eval_suite` | 跑一个评测套件 |
| 15 | `config_load` | 加载全部预设配置 |
| 16 | `replay` | 录制 + 回放，比对 digest |

## 三个容易写错的 API

写这些示例时踩到的，读者也会踩：

```python
# 1. exec_tool 收 argv 列表，不是 dict
out = mount.exec_tool("tools/fetch_page", ["--path=/a/b"])   # ✔
# out 是 {"code": 1|2|3, "stdout": bytes, "stderr": bytes}

# 2. 工具定义在 node.payload["tool"] 里，不是 node 的属性
meta = node.payload["tool"]
meta["description"], meta["inputSchema"]

# 3. catalog.tools_of() 返回 Node，不是 dict
for node in cat.tools_of("docs"):
    print(node.name, node.payload["tool"]["description"])
```

## 为什么每个文件顶部都有 sys.path 引导

`python examples/01_hello_mount.py` 时 `sys.path[0]` 是 `examples/`，
不在项目根，`import catamount` 会失败。所以每个文件顶部都有：

```python
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
```

这条是上一版项目踩过的坑——示例在 `python -m` 下能跑，直接跑就 ImportError。

## 示例是文档，不是演示

每个示例的输出都有具体数字（节点数、字节数、inode 号）。README 里写的
"10/10 通过"这类数字，都应该能由某个示例或命令复现。写不出来就不写。
