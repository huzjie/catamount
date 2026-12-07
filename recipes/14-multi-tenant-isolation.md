# 14 · 多租户隔离

**场景**：一个服务给多个客户用，每个客户该看到不同的 MCP 资源。

## 不要做的事

**不要在一个 catamount 实例里做 ACL。** catamount 没有权限模型——
只要能看到挂载点，就能读全部内容。在配置里加个 `allowed_users` 字段这种想法，
是在错误的地方解决问题。

## 正确做法

**隔离在实例层面**。每个租户一个独立实例，挂不同的配置：

```
/etc/catamount/tenant-a.yaml   → servers: [internal-api, docs-a]
/etc/catamount/tenant-b.yaml   → servers: [internal-api, docs-b]
```

```bash
catamount --config /etc/catamount/tenant-a.yaml mount --mountpoint /mnt/tenant-a
catamount --config /etc/catamount/tenant-b.yaml mount --mountpoint /mnt/tenant-b
```

然后靠操作系统的权限位控制谁能访问哪个挂载点：

```bash
chown root:tenant-a /mnt/tenant-a
chmod 750 /mnt/tenant-a
```

## 代价

每个实例有自己的 catalog 内存。十个租户 = 十份节点表。
如果租户共享大量公共资源（比如同一份内部 API 文档），
用同一台 MCP server 但配置不同的 resource filter——**在 server 侧过滤，
不在 catamount 侧过滤**。

## 为什么这样对

catamount 的边界很清楚：它把「MCP server 给的东西」如实投影成文件。
授权是 server 的事，文件权限是内核的事。catamount 只做投影。
在这三层里加第四层 ACL 会让每一层都不清楚自己该负责什么。

## 相关

- `docs/guides/security-model.md`
- `configs/named-mount.yaml`
