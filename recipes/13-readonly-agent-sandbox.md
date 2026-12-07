# 13 · 用只读挂载给 agent 造沙箱

**场景**：agent 会执行自己生成的代码，代码可能乱写文件。你想让它能读参考资料，
但绝对不能写。

## 做法

```bash
python -m catamount --config configs/default.yaml mount --mountpoint /sandbox/refs
```

挂载点是只读的。四个写入口（`open(O_WRONLY)` / `mkdir` / `unlink` / `rename`）
全部返回 `EROFS`（errno 30）。

## 为什么不用 chmod

`chmod 444` 挡不住 root。agent 以 root 跑的时候 `chmod` 等于没设。
真正可靠的方案是**文件系统层面没有写能力**——这跟权限位是两回事。

## 为什么不用容器

容器重、启动慢、还要处理卷挂载。catamount 是进程内挂载，几十行代码就完事。

## 验证

```bash
python -c "
from catamount.testkit import readonly_probe
import errno
r = readonly_probe(readonly_probe.DEMO_MOUNT)
for op, code in r.items():
    assert code == errno.EROFS, f'{op} 期望 EROFS(30)，实得 {code}'
    print(f'{op} → EROFS ✓')
"
```

四行全绿才算真的只读。

## 一个容易搞错的点

agent 探测「能不能写」的代码通常这么写：

```python
try:
    open(path, "w")
    writable = True
except PermissionError:      # 只捕这个！
    writable = False
```

`EROFS` 不是 `PermissionError`，它是 `OSError`。这段代码会**直接抛异常崩掉**。
看到 agent 因为这个崩，改 agent 的代码，别改 catamount——`EROFS` 是 POSIX 的正确语义。

## 相关

- `docs/ops/readonly-violations.md`
- `docs/guides/readonly-sandbox.md`
- `adr/0007-readonly-errno.md`
