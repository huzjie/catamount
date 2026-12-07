# 实现笔记：`catamount/exec/`

## 职责

执行工具调用、把 catalog 导出成真实目录树、重放会话。

## 关键文件

| 文件 | 内容 |
|---|---|
| `executor.py` | 工具调用的执行编排（argv 编译 → 子进程 → 结果解析） |
| `search_script.py` | 在 catalog 里做内容/名字搜索 |
| `jsonout.py` | 统一的 JSON 输出信封（`ok` / `tool` / `argv` / `exit_code`） |
| `runner.py` | `run` 子命令的入口 |
| `export.py` | 把 catalog 导出成磁盘上的真实目录树 |
| `replay.py` | 按会话记录重放读序列，比对 digest |

## 数据流

```
run(tool_path, argv)
  → script = compiler.compile(tool_path, argv)
  → proc = subprocess.run(["bash", "-c", script], ...)
  → parse exit_code: 0=legacy, 1=JSON, 2=tool error, 3=plain text
  → envelope = {"ok": ..., "tool": ..., "argv": ..., "exit_code": ..., "result": ...}
```

## 不变量

1. **exit_code 语义分离**：`1`=JSON 成功、`2`=工具错误、`3`=纯文本、`0`=legacy。
   把「成功」和「有 JSON 输出」分开，因为有的工具成功但只回文本。
2. **导出可复现**：同 catalog 两次导出的 `digest` 必须相同（文件内容 + 相对路径）。
3. **重放的 digest 校验**：证明「现在读到的跟当初完全一样」。
4. **导出的文件权限**：`0444`（只读）、目录 `0555`。工具脚本额外 `+x`（POSIX only）。

## 踩过的坑

**Windows 上 `chmod` 是真只读**

导出写 `0444` 之后，Windows 上再写这个文件会 `PermissionError`。
修法：写之前先 `chmod 644`，失败就 `unlink` 再重写；`_apply_mode` 吞掉
`NotImplementedError`。

**`verify_export` 在 Windows 误报 FAIL**

`tools_executable: False` 因为 Windows 没有 POSIX 执行位。
改成 `exec_bit_applicable = (os.name == "posix")`，Windows 报 `N/A`。

**重放的 digest 必须与顺序无关**

同 `catalog.digest()` 的规则：排序后逐节点哈希。如果按读的顺序累积，
不同读序列得到不同 digest，重放校验就失效了。

**`exit_code 0` 的 legacy 语义**

最早期把所有成功都返回 0，后来发现有工具返回 JSON 但退出码 0。
所以现在 1 专指「JSON 成功」，0 保留给「成功但格式未知」。

## 接着读

`docs/api/exec.md`；
`docs/guides/snapshot-replay.md`；
`recipes/08-offline-snapshot.md`。
