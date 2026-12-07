# 运维手册：只读语义被违反

> 适用场景：agent 或上层应用对一个应该只读的路径执行了写操作

## 典型症状

**正常情况下你不会看到这个。** 看到它只有三种可能：

1. 应用在探测「这个路径能不能写」，拿到了 `EROFS` 后没做分支处理，把异常抛出来了
2. 期望是 `EACCES` 却拿到 `EROFS`（或反过来），业务代码的 `except` 分支没命中
3. 真的有人试图写入，然后把这个 `EROFS` 当成了系统故障报上来了

第 2 条是真正的坑：POSIX 里 `EROFS` 表示「文件系统只读」，`EACCES` 表示
「权限不足」。一个只读挂载遇到写请求，正确语义就是 `EROFS` 而不是 `EACCES`。
很多代码库只捕 `EACCES`，于是 `EROFS` 一路冒泡成了「未处理异常」。


## 处置步骤

**判断是第几种情况，看 errno 数字。**

```python
import errno
errno.EROFS   # 30
errno.EACCES  # 13
errno.EIO     # 5  ← 永远不该出现
```

拿到 30 → 这是设计行为，改调用方。
拿到 5 → 这是 bug，去查 catamount 内部，因为所有内部异常都被 `oserror_map` 收敛了。

**如果你确实需要一个可写区域**：挂两个点。一个挂 catamount（只读快照），
另一个挂普通 tmpfs 作为 scratch。不要试图给 catamount 加写支持——
它上游是 MCP 服务器，MCP 根本就没定义通用的写语义。


## 命令

```bash
# 找出是哪个 syscall 在写（Linux）
strace -f -e trace=openat,write,unlink,mkdir -p $(pgrep -f catamount) 2>&1 | grep -E 'EROFS|EROFS'

# 或者用 auditd 只盯 EROFS
auditctl -a always,exit -F arch=b64 -S openat -S unlink -S mkdir -F success=0
ausearch -i --success no | grep -i rofs

# 验证层面：四种写操作全查一遍
python -c "
from catamount.testkit import readonly_probe
print(readonly_probe(readonly_probe.DEMO_MOUNT))
"

```

## 回滚 / 兜底

没有要回滚的——只读挂载没有副作用。把调用方的 `except` 分支补上 `errno.EROFS`
就完事了。补的时候顺手看 `catamount/vfs/oserror_map.py`，里面是完整的 errno 映射表，
直接照着抄比猜快。

