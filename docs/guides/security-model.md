# 场景指南：信任边界在哪

什么该挂、什么不该挂、挂上之后谁信谁。这不是加密方案，是威胁建模。

## 这件事是谁在什么情况下会遇到

你想把内部文档、代码仓库、数据库 schema 都通过 MCP 挂给 agent。
在拍板之前得先想清楚：catamount 挡得住什么、挡不住什么。

## 要解决的具体问题

需要明确三件事：

1. catamount 信任谁（上游 MCP server）
2. catamount 保护谁（挂载点内的一切不受写入）
3. catamount 不负责什么（访问控制、内容脱敏、审计合规）


## 走一遍

**信任上游。** catamount 对 MCP server 返回的内容不做任何校验——
不脱敏、不检查权限、不验证格式。它假设 server 已经做完了授权。
server 给你什么，你就挂什么。

**保护只读。** 四个写入口全返回 `EROFS`。这挡的是「误写」和「乱写」，
不是「恶意攻击」——本机 root 想挂个可写的东西随时能挂，
catamount 不阻止你，它只保证自己这个挂载点是只读的。

**不管访问控制。** 所有进程只要能看到挂载点，就能读全部内容。
要按用户/角色隔离，靠的是每用户挂一个不同配置的实例（不同 server 集合），
不是 catamount 内部做 ACL。

**明确不该挂的：**
- 任何含明文凭证的 resource（`secrets/`、`*.key`、`*.pem`）
- 用户隐私数据的原始表（挂之前要脱敏，脱敏是上游的事）
- 写入后会改变系统状态的东西（catamount 只读取，但 `exec_tool` 会调上游工具，
  工具可能有副作用）


## 关键代码

```python
from catamount.config import loader, validate

# 配置校验会警告明显的危险项
cfg = loader.load("configs/default.yaml")
warnings = validate.security_warnings(cfg)
for w in warnings:
    print(f"[warn] {w}")

# 检查有没有敏感前缀的 resource
risky = cm.find("/resources", prefix_any=["secrets", "keys", "creds", "token"])
print(f"{len(risky)} risky resources exposed")

```

## 踩坑清单

- **`exec_tool` 有副作用**：catamount 自己是只读的，但它调的上游工具
  可能是「删库」这种。只读挂载 ≠ 只读操作。
- **`obs` 默认不记 payload**：为了不落敏感数据。但这也意味着取证时
  你拿不到「读到了什么」，只能拿到「读了哪个路径」。
- **多租户不能共用一个实例**：隔离在实例层面做，不在配置层面做。


## 下一步

`adr/0007-readonly-errno.md` 和 `adr/0009-obs-no-payload.md`
是这两个决策的原始记录，读它们比读总结有用。
