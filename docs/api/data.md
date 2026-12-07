# data — 常量与 fixture

## 职责

纯数据层，无状态。任何层都可以 import。

## 关键符号

| 模块 | 内容 |
|---|---|
| `constants` | `FRAME_BYTES` / `MAX_ARGS_BYTES` / ioctl 号 / RUN 状态码 |
| `errno_map` | errno 名字 ↔ 值 ↔ 中文说明 |
| `reserved` | 保留名（`~empty` / `~value` / `~opaque` …） |
| `extensions` | mime ↔ 扩展名 |
| `fixtures` | 4 套确定性 fixture + `get(name)` |

## 用法

```python
from catamount.data import constants as C, fixtures

print(C.FRAME_BYTES, C.FRAME_PAYLOAD)      # 4096 4092
print(C.RUN_OK, C.RUN_TOOL_ERROR, C.RUN_VERBATIM_TEXT)   # 1 2 3

server = fixtures.get("docs")               # REGISTRY: docs/local/kb/nasty
print([t["name"] for t in server["tools"]])
```

## 不变量

1. **`data/` 无状态**。不允许在这里缓存或计算。
2. **fixture 必须确定性**。同样的输入必须产出同样的字节流（可训练、
   可复现）。不许有 `random()` / `time()` / `uuid()`。
3. **`reserved` 里的名字不能在用户数据里原样出现**。要转义。

## 什么时候别用它

- 不要把业务逻辑写进 `data/`。
- 不要在 fixture 里放真实凭据/内网地址。
