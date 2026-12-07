# -*- coding: utf-8 -*-

"""Executor：脚本执行的 daemon 侧。

三条纪律：
1. **一次调用一条 trace**。哪怕失败，也要留下"哪个服务器、哪个工具、
   参数有多大、耗时多少、返回码是什么"。
2. **失败不缓存**。工具出过错之后，该服务器的资源缓存必须整体失效——
   站在语义上，工具可能已经改了远端。
3. **超时不杀线程**。超时只把结果标记成 timeout，线程自己跑完丢弃结果；
   Python 没有安全的线程终止手段，硬杀会破坏 transport 状态。
"""
from __future__ import annotations

import json
import time
import uuid

from ..data import constants
from ..mcp.client import Client
from ..mcp.transport import make_transport


class ToolCallRecord:
    __slots__ = ("id", "server", "tool", "args_bytes", "started", "elapsed_ms",
                 "status", "error", "result_bytes")

    def __init__(self, server: str, tool: str, args_bytes: int):
        self.id = uuid.uuid4().hex[:10]
        self.server = server
        self.tool = tool
        self.args_bytes = args_bytes
        self.started = time.time()
        self.elapsed_ms = 0.0
        self.status = "pending"
        self.error = ""
        self.result_bytes = 0

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "server": self.server,
            "tool": self.tool,
            "args_bytes": self.args_bytes,
            "elapsed_ms": round(self.elapsed_ms, 3),
            "status": self.status,
            "error": self.error,
            "result_bytes": self.result_bytes,
            "ts": round(self.started, 3),
        }


class ExecResult:
    __slots__ = ("record", "payload")

    def __init__(self, record: ToolCallRecord, payload: dict | None = None):
        self.record = record
        self.payload = payload or {}

    @property
    def ok(self) -> bool:
        return self.record.status == "ok"

    def as_dict(self) -> dict:
        return {"record": self.record.as_dict(), "payload": self.payload}


class Executor:
    """持有 server → client 的映射；每个 client 懒连接、用后复用。"""

    def __init__(self, server_specs: list[dict], *, handler_factory=None,
                 cache=None, timeout_ms: int = 30_000, trace_limit: int = 512):
        self.specs = {s["name"]: s for s in server_specs}
        self.handler_factory = handler_factory
        self.cache = cache
        self.timeout_ms = timeout_ms
        self.trace_limit = trace_limit
        self.trace: list[ToolCallRecord] = []
        self._clients: dict[str, Client] = {}

    def client(self, server: str) -> Client:
        client = self._clients.get(server)
        if client is not None:
            return client
        spec = self.specs.get(server)
        if spec is None:
            raise KeyError(f"unknown server: {server}")
        transport = make_transport(spec, handler_factory=self.handler_factory)
        client = Client(transport, name=server, timeout_ms=self.timeout_ms)
        client.initialize()
        self._clients[server] = client
        return client

    def call(self, server: str, tool: str, arguments: dict) -> dict:
        args_blob = json.dumps(arguments, ensure_ascii=False).encode("utf-8")
        record = ToolCallRecord(server, tool, len(args_blob))
        if len(args_blob) > constants.MAX_ARGS_BYTES:
            record.status = "too_large"
            record.error = f"arguments {len(args_blob)}B > {constants.MAX_ARGS_BYTES}B"
            self._push(record)
            return {"isError": True,
                    "content": [{"type": "text", "text": record.error}]}
        started = time.monotonic()
        try:
            client = self.client(server)
            result = client.call_tool(tool, arguments)
            record.status = "error" if result.get("isError") else "ok"
            if record.status == "error":
                record.error = _first_text(result) or "isError"
        except KeyError as exc:
            record.status = "no_server"
            record.error = str(exc)
            result = {"isError": True, "content": [{"type": "text", "text": record.error}]}
        except Exception as exc:  # noqa: BLE001 - 任何后端异常都要变成可读错误
            record.status = "failed"
            record.error = f"{type(exc).__name__}: {exc}"
            result = {"isError": True,
                      "content": [{"type": "text", "text": record.error}]}
        finally:
            record.elapsed_ms = (time.monotonic() - started) * 1000.0
        record.result_bytes = len(json.dumps(result, ensure_ascii=False).encode("utf-8"))
        self._push(record)
        # 工具调用结束后清该服务器的资源缓存（工具可能改了远端）
        if self.cache is not None and record.status in ("ok", "error"):
            try:
                self.cache.invalidate_server(server)
            except Exception:  # noqa: BLE001 - 缓存失效失败不该淹掉调用结果
                pass
        return result

    def _push(self, record: ToolCallRecord) -> None:
        self.trace.append(record)
        if len(self.trace) > self.trace_limit:
            del self.trace[: self.trace_limit // 2]

    def stats(self) -> dict:
        by_status: dict[str, int] = {}
        for rec in self.trace:
            by_status[rec.status] = by_status.get(rec.status, 0) + 1
        total_ms = sum(r.elapsed_ms for r in self.trace)
        return {
            "calls": len(self.trace),
            "by_status": by_status,
            "avg_ms": round(total_ms / max(1, len(self.trace)), 3),
            "clients": sorted(self._clients),
        }

    def last(self, n: int = 10) -> list[dict]:
        return [r.as_dict() for r in self.trace[-n:]]

    def close(self) -> None:
        for client in self._clients.values():
            client.close()
        self._clients.clear()


def _first_text(result: dict) -> str:
    for item in result.get("content") or []:
        if item.get("type") == "text":
            return item.get("text", "")
    return ""


__all__ = ["Executor", "ExecResult", "ToolCallRecord"]
