# -*- coding: utf-8 -*-

"""catalog 预算账本。

两笔账必须分开记，混在一起的后果是"不知道到底是谁吃掉了预算"：

1. **节点数账**：`MAX_PROJECTED_NODES = 262144`。共享前缀会让估算偏大
   （`foo://a/b` 与 `foo://a/b/c` 共用 `foo/a`），这是**承认的误差**，不是 bug。
2. **字节账**：64 MiB 共享预算，算的是「解码后条目 + 分页游标 + 文件系统条目
   + 生成的工具脚本 + 检索索引」五份之和。

超了就在 discovery 阶段直接失败，而不是挂上去之后 ENOSPC——
"挂载成功但用不了"是最难排查的形态。
"""
from __future__ import annotations

from ..data import constants
from ..errors import CatalogOverflow


class Budget:
    """单项账：上限 + 已用 + 按来源归因。"""

    def __init__(self, limit: int, label: str = "budget"):
        self.limit = int(limit)
        self.label = label
        self.used = 0
        self.by_source: dict[str, int] = {}
        self.reserved_nodes = 0

    def charge(self, amount: int, source: str = "unknown") -> None:
        amount = int(amount)
        if amount < 0:
            raise ValueError("charge must be non-negative")
        self.used += amount
        self.by_source[source] = self.by_source.get(source, 0) + amount

    def would_exceed(self, amount: int) -> bool:
        return self.used + int(amount) > self.limit

    def remaining(self) -> int:
        return max(0, self.limit - self.used)

    def ratio(self) -> float:
        if self.limit <= 0:
            return 1.0
        return self.used / float(self.limit)

    def enforce(self) -> None:
        if self.used > self.limit:
            top = sorted(self.by_source.items(), key=lambda kv: -kv[1])[:3]
            detail = ", ".join(f"{k}={v}" for k, v in top)
            raise CatalogOverflow(
                f"{self.label} exceeded: {self.used} > {self.limit} (top: {detail})",
                hint="用 configs/catalog.lean.yaml 收敛模板资源，或减少挂载服务器数",
            )

    def release(self, amount: int, source: str = "unknown") -> None:
        amount = int(amount)
        self.used = max(0, self.used - amount)
        cur = self.by_source.get(source, 0) - amount
        if cur > 0:
            self.by_source[source] = cur
        else:
            self.by_source.pop(source, None)

    def as_dict(self) -> dict:
        return {
            "label": self.label,
            "limit": self.limit,
            "used": self.used,
            "remaining": self.remaining(),
            "ratio": round(self.ratio(), 4),
            "by_source": dict(sorted(self.by_source.items(), key=lambda kv: -kv[1])),
        }


class BudgetLedger:
    """节点数 + 字节两份账，以及"估算会被共享前缀放大"的说明字段。"""

    def __init__(self, nodes: int = constants.MAX_PROJECTED_NODES,
                 nbytes: int = constants.CATALOG_BUDGET_BYTES):
        self.nodes = Budget(nodes, "nodes")
        self.nbytes = Budget(nbytes, "bytes")
        self.entries = 0
        self.paths: set[str] = set()

    def reserve_path(self, path: str, *, nbytes: int = 0, source: str = "catalog") -> None:
        """登记一个路径。父目录也会被计一次——这就是误差来源。"""
        parts = path.split("/")
        for i in range(1, len(parts) + 1):
            sub = "/".join(parts[:i])
            if sub in self.paths:
                continue
            self.paths.add(sub)
            self.nodes.charge(1, f"{source}:dir" if i < len(parts) else source)
        self.entries += 1
        self.nbytes.charge(len(path.encode("utf-8")) + nbytes, source)

    def check(self) -> "BudgetLedger":
        self.nodes.enforce()
        self.nbytes.enforce()
        return self

    def as_dict(self) -> dict:
        return {
            "nodes": self.nodes.as_dict(),
            "bytes": self.nbytes.as_dict(),
            "entries": self.entries,
            "prefix_amplification": round(len(self.paths) / max(1, self.entries), 3),
        }


__all__ = ["Budget", "BudgetLedger"]
