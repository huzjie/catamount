
# 测试

```bash
python -m unittest discover -s tests -v
```

单个文件：

```bash
python -m unittest tests.test_abi -v
python -m unittest tests.test_vfs.TestReadonly -v
```

## 覆盖

| 文件 | 验什么 |
|---|---|
| `test_namespace.py` | 可逆、不逃逸、`~` 转义、确定性 |
| `test_vfs.py` | inode、硬链接、readdir、只读 4 连、快照 |
| `test_abi.py` | 帧往返（含尾部零字节）、EOF、ioctl 四段 |
| `test_tools.py` | 类型转换、argv 双形式、heredoc 引号 tag |
| `test_catalog.py` | 发现、冲突前缀、预算 |
| `test_exec.py` | 三种状态码、导出校验、回放确定性 |
| `test_config.py` | mini-YAML 四种形状、schema、**全部预设可加载** |
| `test_eval.py` | 4 套件全绿、3 种报告格式 |

## 两个关键的回归测试

**`test_trailing_zeros_preserved`**：`b"abc\x00"` 往返后必须是
`b"abc\x00"`。这条曾经是红的——解码端用 `rstrip(b"\x00")` 去 padding，
把净荷末尾的真零字节也吃掉了。任何以 `\x00` 结尾的二进制资源都会静默损坏。

**`TestAllPresetsLoad`**：`configs/` 下每个 YAML 都必须能加载且校验通过。
这条防的是"文件存在、格式正确、文档写着，但没有一行代码路径能到达它"。

## 为什么用 unittest 不用 pytest

零依赖。`pip install pytest` 在 CI 里是一行，但在 agent 沙箱里可能
就是"装不上，任务失败"。而且 `unittest discover` 够用。
