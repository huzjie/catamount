# 运维手册：挂载点建不出来

> 适用场景：进程起来了，`mount` 返回非零，或者返回 0 但目录是空的

## 典型症状

按概率从高到低：

1. `mount` 返回 0 但 `ls` 空 → 快照还没构建完就返回了（catalog builder 是惰性的）
2. `mount` 报 `FileNotFoundError: mountpoint` → 目录没预先创建，catamount **不会**替你 `mkdir -p`
3. `mount` 报 `PermissionError` → 非 root 又没开 `allow_other`
4. `mount` 报 `OSError: [Errno 16] Device or resource busy` → 上一次没卸载干净
5. 静默退出无输出 → `--config` 路径错了，参数解析失败但 `--quiet` 把错误吃了

第 1 条最容易被误判成「挂载失败」，实际上 `doctor` 能看到节点数是 0 而根目录能 `readdir`。


## 处置步骤

**第一步：先确认挂载点本身存在**

catamount 的设计是「挂载点是调用方的责任」。理由很简单：替别人 `mkdir -p`
意味着卸载时不删掉又会留下空目录，删掉又可能删到别人的东西。所以它只做一件事——
**挂载前 `os.stat` 一下，不存在就报错。**

**第二步：确认快照构建完成**

`mount()` 返回只代表 VFS 层就绪，catalog 是第一次 `readdir` 时才边发现边构建的。
如果你需要「一次构建、只读快照」，用 `build_then_mount` 这条路：

```python
from catamount.catalog import builder
from catamount.vfs import mount

cat = builder.build(config)          # 完整走一遍，预算超了这里就炸
m = mount(config, catalog=cat)       # 挂载的是冻结快照，refresh 也不会变
```

**第三步：查残留挂载**

Linux 上 `fusermount -u`，macOS 上 `umount`。Windows 没有 FUSE，
catamount 走的是「模拟层」，不存在 busy 问题。

**第四步：让错误可见**

去掉 `--quiet`，把 `--log-level debug` 打上。参数解析阶段的错误被 `--quiet`
吞掉是个已知的粗糙点，别在排障时用它。


## 命令

```bash
# 1) 检查挂载点
stat -c '%F %a %U' /mnt/cm || echo "挂载点不存在"

# 2) 检查残留挂载
mount | grep catamount || echo "没有残留"

# 3) 带日志跑一次，看卡在哪一步
python -m catamount --config configs/default.yaml --log-level debug mount --mountpoint /mnt/cm

# 4) 自检（不挂载，只验证配置与 MCP 握手）
python -m catamount --config configs/default.yaml doctor

# 5) 确认快照规模
python -m catamount --config configs/default.yaml catalog --stats

```

## 回滚 / 兜底

挂载不起来不影响数据——catamount 全部状态都在 MCP 服务器那一侧，
本地只有进程内存。`kill` 掉进程、`fusermount -u` 清干净，配置改回上一次能跑的版本重来。
`configs/` 里每个用例都是独立可跑的，从 `minimal.yaml` 起排查最省事。

