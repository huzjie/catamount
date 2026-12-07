# 实现笔记索引

`docs/api/` 讲**怎么用**，这里讲**为什么这么实现**。
每个模块一页，重点在「不变量」和「踩过的坑」两段——那些是只看代码看不出来的。

| 模块 | 一句话 |
|---|---|
| [namespace.md](namespace.md) | URI ↔ 路径的单射编码 |
| [mcp.md](mcp.md) | JSON-RPC over stdio/http |
| [catalog.md](catalog.md) | 节点构建与预算账本 |
| [vfs.md](vfs.md) | POSIX 语义的有意偏离 |
| [abi.md](abi.md) | 4096 字节帧 + ioctl |
| [tools.md](tools.md) | argv 编译成 heredoc |
| [exec.md](exec.md) | 执行、导出、重放 |
| [eval.md](eval.md) | 四套件评测怎么设计 |
| [obs.md](obs.md) | 事件流与取证 |

## 一条贯穿全局的线

所有模块都在服务同一个目标：**让「读」这个动作的行为完全可预测**。

- namespace：路径到 URI 的映射是单射，没有歧义
- mcp：一次握手确定一台 server 的全部能力，之后不再变
- catalog：预算超限就明确截断，不静默返回不全的数据
- vfs：写操作返回 `EROFS` 而不是随机失败
- abi：帧定长，边界靠长度前缀不靠内容猜测
- tools：argv 编译是纯函数，同样的输入永远同样的脚本
- exec：导出/重放可复现，digest 稳
- eval：每个用例都在断言「不变量没破」
- obs：事件流默认不记内容，只记「谁读了哪个路径」
