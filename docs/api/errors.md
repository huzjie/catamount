# errors — 异常

## 职责

统一的异常层级。每个异常带 `hint`，CLI 会把它缩进一行打出来。

## 关键符号

| 符号 | 作用 |
|---|---|
| `CatamountError` | 基类 |
| `ConfigError` / `ProtocolError` / `TransportError` | L2 |
| `NamespaceError` | 编码 |
| `BudgetError` → `BudgetExceeded` / `CatalogOverflow` | 预算 |
| `ToolError` | 工具参数 |
| `VfsError` | VFS |
| `AbiError` | 帧/ioctl |
| `OsError`（vfs/oserror_map） | 带 errno 名 + hint |

## 用法

```python
from catamount.errors import BudgetExceeded, ToolError
from catamount.vfs.oserror_map import OsError

try:
    mount.write("tools/x", b"1")
except OsError as exc:
    print(exc.name)     # EROFS
    print(exc.errno)    # 30
    print(exc.hint)     # 挂载点是只读的…
```

## 不变量

1. **每个异常必须有 `hint`**。只说"错了"的异常等于没信息。
2. **`OsError.name` 是 errno 符号名**（`EROFS` / `ENOENT` / `EACCES`）。
3. **`BudgetExceeded` 是 `BudgetError` 的子类**，`CatalogOverflow` 也是。
   捕获时用 `BudgetError` 更稳。

## 什么时候别用它

- 不要用 `except Exception` 兜住再 `pass`。这个项目的每个异常都
   携带可操作信息，吞掉就是浪费。
- 不要在 hint 里写变量值以外的长日志（hint 是一行）。
