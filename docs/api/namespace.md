# namespace — URI ↔ 路径

## 职责

把任意 MCP URI 映射成一个**不会逃逸出挂载点、不会互相覆盖、可逆**的
相对路径。这是全项目最容易出错、也最值得先写清楚的一层。

## 关键符号

| 符号 | 作用 |
|---|---|
| `encode_uri(uri) -> list[str]` | URI → 段列表（不是拼好的字符串） |
| `encode_component(raw) -> str` | 单个组件编码 |
| `decode_component(name) -> str` | 单组件解码 |
| `digest_name(raw, prefix=8) -> str` | 超长名的 digest 形式 |
| `split_uri(uri)` | 拆 scheme / authority / path / query |
| `join(segs) -> str` | 段列表拼回路径 |
| `contains_escape(segs)` | 检查是否有 `.` / `..` 段 |
| `normalize_for_lookup(path)` | 比较用归一（`..` 不 resolve） |
| `Namespace` | 节点 ↔ 路径双向表，可 `freeze()` |
| `build_paths(catalog, named_mount=False)` | 从 catalog 建 Namespace |
| `collision_prefix(server, leaf, taken=)` | 撞名时加 `<server>:` |
| `server_dir(name)` | named mount 的服务器目录名 |

## 用法

```python
from catamount.namespace.codec import encode_uri, decode_component

segs = encode_uri("file:///a/../b.txt")
# ['file', '~empty', 'a', '%2E%2E', 'b.txt']

assert all(s not in (".", "..") for s in segs)          # 不逃逸
assert [decode_component(s) for s in segs][3] == ".."   # 可逆

from catamount.namespace.layout import build_paths
ns = build_paths(catalog, named_mount=False)
ns.freeze()          # 之后 add_* 会抛 RuntimeError
ns.lookup("tools/fetch_page")
ns.walk()            # [(path, kind, node), ...]
```

## 不变量

1. **`encode_uri` 返回段列表**，不是字符串。层级、尾斜杠、空段这些
   信息必须保留在结构里；拼成字符串就被标准化掉了。
2. **输出只含 ASCII 可打印字符**。非 ASCII 一律百分号编码。违反这条
   会在跨进程/跨平台时产生 mojibake（这个 bug 真发生过）。
3. **段级可逆**：`decode_component(encode_component(x)) == x`，除了
   超长名（走 digest，不可逆）和空段（`~empty` 可逆）。
4. **`freeze()` 之后不可变**。这是"遍历期间结构不漂移"的保证。
5. **撞名两侧都加前缀**。只给后挂的加 = 依赖挂载顺序。

## 什么时候别用它

- 不要用它生成**磁盘上真实文件名**然后又期望手工维护——路径编码是
  内部协议，不是给你当文件名用的。
- 不要用它做"净化"（sanitize）。它是转义，不是过滤。要过滤请另写。
- `digest_name` 不可逆。如果业务需要反查，必须自己维护 reverse map。
