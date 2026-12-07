
# 配方 08：要离线可查的静态快照

## 场景

服务器在别人机器上、有配额、或者会下线。你需要"不依赖服务器也能查"。

## 命令

```bash
# 1. 导出
python -m catamount export --config config.yaml --out ./snapshot

# 2. 校验
python -m catamount export --config config.yaml --out ./snapshot --verify

# 3. 换成静态挂载（不需要服务器）
```

## 期望输出

```
导出到 /abs/path/snapshot
  文件 13 个 / 目录 15 个 / 字节 7369

校验：OK  {'expected_files': 13, 'actual_files': 13, 'missing': [],
           'extra': [], 'tools_executable': True, 'tools_checked': 3,
           'exec_bit_applicable': False, 'ok': True}

整树 digest：9824ad6e0ada15bc
```

## 快照长什么样

```
snapshot/
  tools/
    fetch_page              (可执行)
    search_docs
  resources/
    docs/guide/install
    foo/a/b/c
    foo/a/b/~value
  skills/
    demo/SKILL.md
```

**和挂载点一模一样**。工具文件是真的可执行脚本（带 shebang），
资源是真的文件。

## 为什么用 digest

`digest_tree` 是"相对路径 + 大小 + 内容哈希"的 sha256 前 16 位。

价值在于**两次导出能对比**：

```bash
python -m catamount export --config c.yaml --out /tmp/a
python -m catamount export --config c.yaml --out /tmp/b
# digest 相同 → 服务器行为没变
# digest 不同 → 服务器返回内容变了（这个才是真信号）
```

`examples/16_replay.py` 用同样的思路验回放确定性：
三个 digest 一致才叫"可复现"。

## 边界

- 快照是**一次性**的。服务器更新后不会自动同步，要重新导出。
- 导出会 chmod 444（只读）。重新导出到同一目录时先删旧的，或者让
  导出器处理覆盖（它已经处理了）。
- Windows 上 `exec_bit_applicable: False`。没有 POSIX 执行位，这不
  是失败。
