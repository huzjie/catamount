# 参与开发

## 环境

零依赖。只用标准库。Python 3.9+。

```bash
git clone <repo>
cd catamount
python -m catamount doctor
python examples/run_examples.py
python -m unittest discover -s tests
```

三行全绿就说明环境没问题。

## 目录职责

```
catamount/
├── namespace/   URI ↔ 路径 的双向编码（最容易出 bug 的地方）
├── mcp/         JSON-RPC 传输 + 客户端
├── catalog/     节点构建 + 预算 + 分页 + refresh
├── vfs/         POSIX 语义层（inode、handle、errno 映射）
├── abi/         4096B 帧协议 + ioctl + 模拟器
├── tools/       argv 编译 + help 渲染 + 作业调度
├── exec/        执行、搜索、JSON 输出、导出、重放
├── eval/        评测套件
├── bench/       性能基准
└── obs/         事件流
```

**依赖方向是单向的**：`namespace` → `mcp` → `catalog` → `vfs` → `abi`
→ `tools`/`exec` → `cli`。反向依赖是架构错误，别加。

## 改代码前先看 ADR

`adr/` 里 11 份决策记录，每份都在说「为什么不是另一种做法」。
你要改的东西大概率在某份 ADR 里被讨论过。先看，再改，改完补一份新 ADR。

## 三条硬规矩

1. **只读挂载永不返回 `EIO`**。所有内部异常必须被 `oserror_map` 收敛到
   `EROFS` / `ENOENT` / `EBADF` 之一。看到 `EIO` 就是 bug。
2. **快照必须可复现**。同样的 fixture，两次构建的 `digest()` 必须相同。
   这意味着：不能有 `time.time()`、不能有 `random`、不能依赖 dict 之外的
   无序集合遍历、不能有并发写。
3. **帧协议永不破坏性变更**。它是外部 ABI。要加能力就加新的 ioctl，
   不改已有帧格式。

## 提交测试

```bash
python -m compileall -q catamount          # 语法
python -m catamount doctor                 # 10 项自检
python -m catamount eval --suite all       # 22 用例
python examples/run_examples.py            # 16 示例
python -m unittest discover -s tests       # 96 单测
python -m catamount config --validate      # 13 配置
```

全绿才算能提。

## 加一个新功能的最小路径

1. 在 `adr/` 写一份决策记录（哪怕两段话）。写不出决策记录说明还没想清楚。
2. 在 `catamount/<module>/` 加实现。
3. 在 `tests/test_<module>.py` 加单测。**至少一个边界用例**。
4. 在 `examples/` 加一个能独立跑通的示例。
5. 在 `docs/api/<module>.md` 补 API 文档，重点是「不变量」段——
   记录你踩的坑。
6. 如果改了配置结构，同步改 `schemas/config.schema.json`。

## 写文档的规矩

- **每个 API 页的「不变量」段必须写真实踩过的坑**，不要写教科书式说明。
  例如 `namespace.md` 里写「非 ASCII 字节用 `chr(b)` 会产出 mojibake」，
  这是真的发生过。
- **示例代码必须能跑**。`examples/run_examples.py` 会逐个执行验证。
- **不要写「TODO」「占位」**。要么写清楚，要么不写。

## 相关

- `adr/README.md` — 决策记录索引
- `docs/architecture.md` — 整体架构
- `docs/limits.md` — 边界（很多「想做但不能做」在这里）
