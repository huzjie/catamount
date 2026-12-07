# 运维手册：catalog 构建太慢

> 适用场景：首次 `readdir` 要等好几秒，或者 `refresh` 卡住不动

## 典型症状

构建是**惰性 + 边发现边记**的：不做全量预扫描，而是从根开始，
遇到目录才展开。所以：

- 第一次 `readdir /` 只花根目录那一层的钱（几十毫秒）
- 真正慢在下钻到深层目录时，链路上有 N 台 MCP server 串行握手
- `refresh` 慢是因为它要重走一遍，还会跟旧快照做 node id 对账

**最常见的慢因不是节点多，是某台 MCP server 握手慢。** 串行时代价是
`Σ handshake_i`，一台 2s 就整体慢 2s。


## 处置步骤

**第一步：定位是哪台 server 慢**

```bash
python -m catamount --config configs/default.yaml catalog --timing
```

输出每台 server 的 `handshake_ms` / `list_tools_ms` / `list_resources_ms`。
一台明显突出就是它。

**第二步：并发握手**

配置里 `mcp.concurrency: 1` 改成 `4`。catamount 的 client 是线程安全的，
握手阶段可以并发，但**catalog 构建阶段必须串行**（节点顺序影响 node id 分配，
并发会让快照不可复现）。

**第三步：如果是节点真的多**

用 `catalog --prebuild` 在部署阶段把快照建好，序列化落盘，运行时直接加载：

```bash
python -m catamount --config configs/default.yaml catalog --prebuild --out /var/lib/cm/snapshot.bin
python -m catamount --config configs/default.yaml --snapshot /var/lib/cm/snapshot.bin mount --mountpoint /mnt/cm
```

这样 `mount` 是 O(文件数) 的纯 IO，跟 MCP server 完全解耦。

**第四步：如果是 refresh 慢**

refresh 慢基本一定是 node id 对账的开销。如果只读消费方不关心 id 稳定性，
用 `refresh --no-id-preserve` 跳过对账。


## 命令

```bash
# 每台 server 的耗时明细
python -m catamount --config configs/default.yaml catalog --timing

# 单台 server 单独压
python -m catamount --config configs/default.yaml catalog --server demo --timing --repeat 5

# 预构建 + 落盘
python -m catamount --config configs/default.yaml catalog --prebuild --out /tmp/snap.bin
ls -lh /tmp/snap.bin

# 从快照挂载
python -m catamount --config configs/default.yaml --snapshot /tmp/snap.bin doctor

# 基准对比
python -m catamount --config configs/bench.yaml bench --scenario small

```

## 回滚 / 兜底

把 `concurrency` 改回 1（默认值保证可复现）。快照文件是纯缓存，
删掉 `/var/lib/cm/snapshot.bin` 就会回到惰性构建，无副作用。

