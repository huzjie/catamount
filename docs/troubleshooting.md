# 症状 → 原因 速查

不按模块组织，按「你看到什么」组织。找得到症状就行。

## 挂载

| 你看到的 | 最可能的原因 | 去看 |
|---|---|---|
| `mount` 返回 0 但目录空 | 上游全不可达 / 预算为 0 | `catalog --stats` 的 `skipped_servers` |
| `FileNotFoundError: mountpoint` | 挂载点不存在，catamount 不帮你建 | `mkdir -p` 先 |
| `PermissionError` on mount | 非 root 且 `allow_other: false` | 开 `allow_other` 或用 root |
| `[Errno 16] Device or resource busy` | 上次没卸干净 | `fusermount -u` |
| 静默退出无输出 | `--quiet` 把参数错误吃了 | 去掉 `--quiet` |

## 读

| 你看到的 | 最可能的原因 | 去看 |
|---|---|---|
| `EROFS` (30) | 正常，只读文件系统 | `docs/ops/readonly-violations.md` |
| `EACCES` (13) | 权限位问题，不是 catamount | 检查挂载点权限 |
| `ENOENT` (2) 但路径看着对 | 名字有转义 / 有碰撞前缀 | `ls` 父目录 |
| `EBADF` (9) | handle 因 refresh 失效 | 重新 open |
| `EIO` (5) | **不该发生，是 bug** | 报 issue |
| 内容是乱码 | 二进制资源当文本读了 | 看 `mimeType` |
| 文件比预期短 | 帧解码问题（旧版本 bug） | 升级到 ≥0.4 |

## catalog 构建

| 你看到的 | 最可能的原因 | 去看 |
|---|---|---|
| `BudgetExceeded` | 撞预算 | `docs/ops/budget-exceeded.md` |
| 构建慢 | 某台 server 握手慢 | `catalog --timing` |
| `refresh` 卡住 | node id 对账开销 | `refresh --no-id-preserve` |
| RSS 一直涨 | refresh 频繁 + 长持 handle | `docs/ops/memory-growth.md` |
| 节点数比文件数多 | 父目录也计一次 | 算预算时记得 +目录数 |

## 命名

| 你看到的 | 最可能的原因 | 去看 |
|---|---|---|
| 裸工具名不见了 | 碰撞，全部加前缀 | `catalog --collisions` |
| 路径里一堆 `%XX` | 非 ASCII 被百分号编码 | 正常行为 |
| 路径里有 `~empty` | URI 有尾随空段 | 正常行为 |
| 路径里有 `~opaque` | 非层级 URI | 正常行为 |
| 两个路径是同一个 inode | 同一个 MCP resource 多路径 | 硬链接，正常 |
| `..` 出现在路径里 | 编码 bug（应该是 `%2E%2E`） | 报 issue |

## 执行

| 你看到的 | 最可能的原因 | 去看 |
|---|---|---|
| `exit_code 2` | 工具业务错误 | 读输出的错误信息 |
| `exit_code 3` | 工具返回纯文本不是 JSON | 换成解析文本 |
| 参数里的 `$` 被吞了 | heredoc 用了 `<<EOF` 不是 `<<'EOF'` | 报 issue |
| 导出后写入 PermissionError | 导出文件是 `0444` | 先 chmod |
| Windows 上 `verify_export` FAIL | 没有 POSIX 执行位 | 应该报 N/A，检查版本 |

## 评测与测试

| 你看到的 | 最可能的原因 | 去看 |
|---|---|---|
| CI 偶发红 | 连了真 server | 改用 fixture |
| 同一个用例时红时绿 | 有 `time()` / `random` | `recipes/15-ci-determinism.md` |
| `Start directory is not importable` | `tests/__init__.py` 缺失 | 补文件 |
| digest 每次不同 | 快照里有时间戳 | 查 `mtime` 是否为 null |
| 用例永远绿但代码有 bug | 断言写错方向（假绿） | 故意改坏代码验证 |

## 配置文件

| 你看到的 | 最可能的原因 | 去看 |
|---|---|---|
| `max_nodes 上限 1000000` | 填了超上限的值 | 改成 ≤1,000,000 |
| 旧字段名报错 | 0.3 → 0.4 改名 | `docs/migration.md` |
| `config --validate` 报 OK 但挂载失败 | 只校验结构不校验可达性 | `doctor` |
| `--config` 放在子命令后面无效 | 它是顶层参数 | 写在子命令**之前** |

## 一条通用建议

**卡住时先跑 `doctor`。** 它 10 项检查覆盖了历史上最常出问题的十个点，
而且每项都对应一次真实故障。10 项全绿还有问题，那问题大概率不在 catamount。
