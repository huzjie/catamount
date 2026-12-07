# 代码评审检查单

审 catamount 的 PR 时逐条看。每条都对应一次真实经历过的问题。

## 通用

- [ ] 有没有引入第三方依赖？（原则：零依赖，只用标准库）
- [ ] 改动是否破坏了模块依赖方向？（`namespace` → `mcp` → `catalog` → `vfs`
      → `abi` → `tools`/`exec` → `cli`，反方向就是错）
- [ ] 新增的公共 API 是否在 `docs/api/` 补了文档？**「不变量」段写了没？**

## 只读语义

- [ ] 任何新增的错误路径是否都收敛到 `EROFS` / `ENOENT` / `EBADF` 等，
      而不是 `EIO`？
- [ ] 有没有新增的写操作入口？如果有，为什么？（原则上不该有）
- [ ] `except` 兜底时有没有把「不该发生」的异常静默吞掉？

## 可复现性

- [ ] 有没有引入 `time.time()` / `datetime.now()` / `random` /
      `uuid4()` 到**会被 digest 覆盖的路径**？
- [ ] 有没有依赖 dict 以外的无序集合遍历顺序（`set` 迭代）？
- [ ] 有没有并发写共享状态？
- [ ] 新增的字段会不会进 digest？如果会，它稳定吗？

## 二进制安全

- [ ] 处理字节时有没有用 `rstrip(b"\x00")` / `strip()` 之类**基于内容**的
      边界推断？（应该用长度前缀）
- [ ] 有没有把 bytes 当 str 处理（`chr(b)` / `.decode()` 无指定编码）？
- [ ] 编码输出是否保证只含 ASCII 可打印字符？

## 命名空间

- [ ] 新的转义规则有没有在 `naming` 套件加用例？
- [ ] `decode(encode(x)) == x` 对边界输入成立吗？（空串、全 `..`、
      纯非 ASCII、超长）
- [ ] 有没有可能产出父目录与文件同路径的冲突？加了 `~value` 吗？

## 测试

- [ ] 新功能有没有测试？**至少一个边界用例**。
- [ ] 测试是否**真的能失败**？（写完故意改坏被测代码，看测试是否变红）
- [ ] 测试是否依赖真实 MCP server？（应该用 fixture）
- [ ] 有没有 `assert not ok` 这种方向写反的断言？

## 文档

- [ ] 新功能的「不能做什么」写了吗？（`docs/limits.md` 要同步）
- [ ] 如果改了配置结构，`schemas/config.schema.json` 同步了吗？
- [ ] 示例代码能跑吗？（`examples/run_examples.py` 会验证）
- [ ] 有没有留下 「TODO」「占位」「稍后补」？

## 提交前自测

```bash
python -m compileall -q catamount
python -m catamount doctor
python -m catamount eval --suite all
python examples/run_examples.py
python -m unittest discover -s tests
python -m catamount config --validate
```

六条全绿才提。
