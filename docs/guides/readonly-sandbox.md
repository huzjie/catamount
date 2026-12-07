# 场景指南：用只读挂载当沙箱

给 agent 一个「只能看不能摸」的世界。任何写操作拿到确定的 EROFS，而不是随机失败。

## 这件事是谁在什么情况下会遇到

你的 agent 会执行生成的代码，代码可能乱写文件。你想让它能读参考资料，
但绝对不能写。`chroot` 太重、容器太慢、给个普通目录又要靠 `chmod` 且 root 下无效。

## 要解决的具体问题

需要一个**语义层面只读**的文件系统：不是靠权限位挡，而是**根本没有写能力**。
这样即使 agent 以 root 跑，写也会失败。

另外一个要求：失败要**确定**。探测「能不能写」的代码最容易踩的坑是
拿到 `EIO` 然后以为是系统故障，重试十次。应该是明确的 `EROFS`。


## 走一遍

catamount 的四个写入口（`open(O_WRONLY)`、`mkdir`、`unlink`、`rename`）
全部收敛到 `oserror_map`，返回 `EROFS`。`doctor` 里有一项专门验证这个。

```bash
python -c "
from catamount.testkit import readonly_probe
readonly_probe.check_all()
"
```

四行输出，四个 30（EROFS）。


## 关键代码

```python
from catamount.testkit import readonly_probe
import errno

# 四个写入口逐个探测
report = readonly_probe(readonly_probe.DEMO_MOUNT)
for op, code in report.items():
    assert code == errno.EROFS, f"{op} 应返回 EROFS(30)，实得 {code}"
    print(f"{op:12s} → EROFS")

# 对照：读是可以的
print(readonly_probe.DEMO_MOUNT.read("/tools").keys())

```

## 踩坑清单

- **`EROFS` vs `EACCES`**：POSIX 说只读文件系统就是 `EROFS`。如果你的
  上层代码只捕 `EACCES`，会漏掉。改上层，别改 catamount。
- **永远不该出现 `EIO`**：catamount 内部所有异常都被映射了。看到 `EIO`
  就去查 bug。
- **只读 ≠ 隔离**：只读挂载挡住的是写，挡不住「读到了不该读的东西」。
  访问控制要靠上游 MCP server 的授权，不是 catamount。


## 下一步

`docs/ops/readonly-violations.md` 是这套语义的运维侧说明，
`adr/0007-readonly-errno.md` 是当初为什么选 `EROFS` 的决策记录。
