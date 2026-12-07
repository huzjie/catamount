# 运维手册：版本升级

> 适用场景：从旧版本换到新版本，要保证已有快照还能读、已有 handle 不炸

## 典型症状

catamount 有两条兼容性边界：

1. **快照格式版本**（`catamount.data.SNAPSHOT_VERSION`）：快照二进制文件的 schema 版本
2. **ABI 帧协议**：`abi/frame.py` 的 4096 字节帧格式

两个都在 `doctor` 里自检。跨大版本升级时快照格式可能变，但**帧协议永远不变**——
它是给外部程序用的，改了就是破坏性变更。


## 处置步骤

**第一步：升级前导出快照的版本**

```bash
python -m catamount --config configs/default.yaml catalog --stats --json | jq .snapshot_version
```

**第二步：升级后先跑 doctor**

`doctor` 有 10 项检查，全部对应真实踩过的坑：

```
[ok] version            0.4.0
[ok] codec              5/5 components roundtrip
[ok] uri_codec          encode/decode 幂等
[ok] frame              4096B fixed frame
[ok] ioctl              0x50004d70 / 0x90004d72 / 0x00004d71
[ok] tool_script        heredoc built
[ok] config             1 server loaded
[ok] mount_e2e          4 entries / 10 nodes / first file 32B
[ok] budget_headroom    262144 nodes
[ok] tmp_writable       /tmp/cm-doctor-xxxx
```

任何一项 FAIL，先解决它再谈升级。

**第三步：快照版本不兼容怎么办**

删掉旧快照重建。它是纯缓存，重建成本就是一次完整 catalog 构建。

**第四步：已有的 handle**

`handle` 持有的是 node id + 快照引用。新进程起来后旧 handle 自然失效
（进程间不共享文件描述符），所以这不是升级特有的问题——`mount` 重启本来就
需要重新 open。这是只读挂载的好处：没有「未 flush 的数据」这种顾虑。


## 命令

```bash
# 升级前
python -m catamount --version
python -m catamount --config configs/default.yaml catalog --stats --json > /tmp/before.json

# 升级
pip install -U catamount

# 升级后自检
python -m catamount --version
python -m catamount --config configs/default.yaml doctor
python -m catamount --config configs/default.yaml catalog --stats --json > /tmp/after.json

# 对比
python -c "
import json
a=json.load(open('/tmp/before.json')); b=json.load(open('/tmp/after.json'))
print('nodes', a['nodes'], '->', b['nodes'])
print('snapshot_version', a.get('snapshot_version'), '->', b.get('snapshot_version'))
print('digest', a.get('digest') == b.get('digest') and 'identical' or 'CHANGED')
"

# 全量回归
python -m unittest discover -s tests -v
python examples/run_examples.py

```

## 回滚 / 兜底

`pip install catamount==<旧版本>`。快照会重建，配置向后兼容
（新配置项都有默认值，旧配置不需要改）。唯一要注意的是**别用新版本的二进制
去读旧版本写的快照**——如果 `snapshot_version` 变了，先删文件。

