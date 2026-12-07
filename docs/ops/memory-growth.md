# 运维手册：常驻进程 RSS 一直涨

> 适用场景：跑了几天，catamount 进程的 RSS 从 80MB 涨到 1.2GB

## 典型症状

三个真实来源：

1. **catalog 节点本身**：每个节点存 payload（URI、工具描述、资源内容）。
   262144 节点 × 平均 2KB ≈ 500MB。这是设计内的
2. **refresh 不释放旧快照**：refresh 是「建新快照再原子替换」，
   如果消费方还持有旧 handle，旧快照不能释放——这是引用计数的正确行为
3. **obs 事件缓冲**：默认环形缓冲 8192 条，但如果配成无界就是真泄漏


## 处置步骤

**第一步：分清是「该有的大小」还是「泄漏」**

```bash
python -m catamount --config configs/default.yaml catalog --stats --memory
```

```
nodes: 262144
payload_bytes: 41943040 (40.0 MiB)
python_objects_estimate: 512.0 MiB
rss_now: 612.0 MiB
rss_peak: 628.0 MiB
```

`payload_bytes` 是净荷，`python_objects_estimate` 是 Python 对象的估算开销
（通常 8-12x 净荷，因为每个 str 都有 49 字节对象头）。两者相加对上 RSS 就正常。

**第二步：如果 RSS 明显超过估算**

查 refresh 次数。每次 refresh 都建新快照：

```bash
grep -c '"event":"refresh"' /var/log/catamount/events.jsonl
```

如果 refresh 频繁且消费方长持 handle，旧快照会堆积。

**第三步：修它**

- 降低 refresh 频率（`catalog.refresh_min_interval_ms`）
- 或者接受「refresh 后旧 handle 失效」：`catalog.refresh_invalidate_handles: true`，
  代价是正在读的文件会拿到 `EBADF`，需要重开
- obs 缓冲设成有界环形（默认就是，检查有没有被改过）

**第四步：nodes 真的太多**

分片挂载。这是唯一不牺牲功能的解。


## 命令

```bash
# 内存画像
python -m catamount --config configs/default.yaml catalog --stats --memory

# refresh 次数
python -m catamount --config configs/default.yaml catalog --stats --refresh-count

# 泄漏排查：同一份快照反复 refresh
python -m catamount --config configs/default.yaml bench --scenario refresh --repeat 100

# 对象增长
python -c "
import tracemalloc, gc
from catamount.catalog import builder
tracemalloc.start()
for i in range(5):
    cat = builder.build_from_config('configs/default.yaml')
    cur, peak = tracemalloc.get_traced_memory()
    print(f'iter {i}: cur={cur/1e6:.1f}MB peak={peak/1e6:.1f}MB')
    del cat; gc.collect()
"

```

## 回滚 / 兜底

`refresh_invalidate_handles` 改回 `false`（默认，允许旧 handle 继续读）。
如果是因为 nodes 太多导致，把预算调回去、接受 262144 的上限，用分片解决规模问题。

