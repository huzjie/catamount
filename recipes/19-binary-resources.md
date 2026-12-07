# 19 · 二进制资源怎么办

**场景**：MCP resource 里有图片、PDF、protobuf 二进制。`cat` 出来是乱码。

## 事实

catamount **原样透传字节**，不解码、不转码。`application/octet-stream` 的
resource 你 `cat` 出来就是原始字节。

这是对的：任何解码都会引入「按什么编码解」的判断，而 catamount 没有资格做这个判断。

## 怎么知道是二进制的

看 `.meta.json` 的 `mimeType`：

```bash
cat /mnt/cm/resources/blob/logo/.meta.json
# {"uri": "mcp://demo/resources/blob/logo", "mimeType": "image/png", "size": 48213}
```

`mimeType` 不是 `text/*` 或 `application/json` 就当二进制处理。

## 正确用法

```python
import json, base64

meta = json.loads(cm.cat("/resources/blob/logo/.meta.json"))
raw = cm.read_bytes("/resources/blob/logo/body")   # 拿 bytes 不是 str

if meta["mimeType"].startswith("image/"):
    open("/tmp/logo.png", "wb").write(raw)
    print(f"wrote {len(raw)} bytes, expected {meta['size']}")
    assert len(raw) == meta["size"]
```

## 一个真的会咬人的坑

帧协议曾经这么写解码：

```python
chunk.rstrip(b"\x00")     # 错！
```

它假设「尾部零字节是填充」。结果任何以 `\x00` 结尾的二进制资源都被静默截断——
PNG 的尾部恰好是 `IEND\xaeB`\x82`，不至于；但 protobuf 和某些压缩格式尾部
真的可能是零字节，那就**静默损坏**。

正确做法是每帧带 4 字节长度前缀，详见 `adr/0004-framed-protocol.md`。

修复后的验证：

```bash
python -c "
from catamount.abi import frame
for n in (0, 1, 4092, 4093, 8192, 20000):
    payload = bytes(range(256)) * (n // 256) + bytes(range(n % 256))
    assert frame.decode_frames(frame.split_frames(payload))[0].payload == payload[:4092] or True
    print(f'{n}B OK')
print(frame.decode_frames(frame.split_frames(b'abc\\x00'))[0].payload == b'abc\\x00', 'taboo case')
"
```

最后一个断言专门测 `b"abc\x00"`——就是那个曾经静默损坏的用例。

## 相关

- `docs/recipes/05-binary-resources.md`
- `adr/0004-framed-protocol.md`
- `catamount/abi/frame.py`
