# -*- coding: utf-8 -*-

"""MCP 客户端：握手 + 四个方法 + 分页。

设计取舍：
- 握手只做一次，结果缓存在 Session 上；重复 initialize 是协议错的常见来源。
- 分页（nextCursor）在客户端统一成"取全量"，因为挂载点启动时要一次拿全 catalog，
  半截 catalog 比启动慢危险得多。
- 每次调用都记 trace（方法、耗时、结果字节数），`catamount trace` 直接读它。
"""
from __future__ import annotations

import itertools
import json
import time

from ..data import constants
from ..errors import ProtocolError
from .jsonrpc import (
    INVALID_PARAMS,
    JsonRpcError,
    Response,
    build_notification,
    build_request,
    parse_response,
)

_CLIENT_INFO = {"name": "catamount", "version": "1.0.0"}


class Session:
    """一次连接的状态：协议版本、能力、serverInfo、trace。"""

    def __init__(self, transport, *, name: str = "server", timeout_ms: int = 30_000):
        self.transport = transport
        self.name = name
        self.timeout_ms = timeout_ms
        self.protocol_version = ""
        self.capabilities: dict = {}
        self.server_info: dict = {}
        self.instructions: str = ""
        self.initialized = False
        self.trace: list[dict] = []
        self._ids = itertools.count(1)

    def next_id(self) -> int:
        return next(self._ids)

    def call(self, method: str, params: dict | None = None, *, retry: int = 0) -> Response:
        rid = self.next_id()
        frame = json.dumps(build_request(method, params, rid), ensure_ascii=False).encode("utf-8")
        started = time.monotonic()
        attempt = 0
        while True:
            try:
                raw = self.transport.send(frame)
                elapsed = (time.monotonic() - started) * 1000.0
                resp = parse_response(raw, expect_id=rid)
                resp.elapsed_ms = elapsed
                self._record(method, params, resp, elapsed)
                return resp
            except JsonRpcError:
                raise
            except Exception as exc:  # noqa: BLE001 - 统一成 transport 语义后再重试
                elapsed = (time.monotonic() - started) * 1000.0
                self._record(method, params, None, elapsed, error=str(exc))
                if attempt >= retry:
                    raise
                attempt += 1
                time.sleep(0.05 * attempt)

    def notify(self, method: str, params: dict | None = None) -> None:
        self.transport.send(json.dumps(build_notification(method, params), ensure_ascii=False)
                            .encode("utf-8"))

    def _record(self, method, params, resp, elapsed, error=None) -> None:
        self.trace.append({
            "method": method,
            "params_keys": sorted(list(params)) if isinstance(params, dict) else [],
            "ok": bool(resp and resp.ok),
            "elapsed_ms": round(elapsed, 3),
            "error": error or (str(resp.error) if resp and resp.error else ""),
        })
        if len(self.trace) > 512:
            del self.trace[:256]

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "initialized": self.initialized,
            "protocolVersion": self.protocol_version,
            "capabilities": sorted(self.capabilities),
            "serverInfo": self.server_info,
            "calls": len(self.trace),
        }

    def close(self) -> None:
        try:
            self.transport.close()
        except Exception:  # noqa: BLE001 - 关闭失败不该淹掉主流程报错
            pass


class Client:
    """面向 catalog 构建的高层封装。"""

    def __init__(self, transport, *, name: str = "server", timeout_ms: int = 30_000):
        self.session = Session(transport, name=name, timeout_ms=timeout_ms)

    # -- 握手 ------------------------------------------------------------
    def initialize(self) -> dict:
        resp = self.session.call("initialize", {
            "protocolVersion": constants.__dict__.get("__protocol__", "") or "2026-11",
            "capabilities": {"roots": {"listChanged": False}},
            "clientInfo": _CLIENT_INFO,
        })
        result = resp.unwrap() or {}
        if not isinstance(result, dict):
            raise ProtocolError("initialize result must be an object")
        self.session.protocol_version = result.get("protocolVersion", "")
        self.session.capabilities = result.get("capabilities", {}) or {}
        self.session.server_info = result.get("serverInfo", {}) or {}
        self.session.instructions = result.get("instructions", "") or ""
        self.session.notify("notifications/initialized")
        self.session.initialized = True
        return result

    # -- 能力查询 ---------------------------------------------------------
    def has(self, capability: str) -> bool:
        caps = self.session.capabilities
        return capability in caps and caps[capability] is not None

    def summary(self) -> dict:
        return {
            "name": self.session.name,
            "protocolVersion": self.session.protocol_version,
            "serverInfo": self.session.server_info,
            "capabilities": {k: bool(v is not None) for k, v in self.session.capabilities.items()},
            "instructions_bytes": len(self.session.instructions.encode("utf-8")),
        }

    # -- tools -----------------------------------------------------------
    def list_tools(self) -> list[dict]:
        if not self.has("tools"):
            return []
        out: list[dict] = []
        cursor = None
        pages = 0
        while True:
            params = {"cursor": cursor} if cursor else {}
            resp = self.session.call("tools/list", params)
            result = resp.unwrap() or {}
            tools = result.get("tools") or []
            if not isinstance(tools, list):
                raise ProtocolError("tools/list result.tools must be a list")
            for tool in tools:
                _validate_tool(tool)
                out.append(tool)
            cursor = result.get("nextCursor")
            pages += 1
            if not cursor or pages > 100:
                break
        return out

    def call_tool(self, name: str, arguments: dict, *, timeout_ms: int | None = None) -> dict:
        params = {"name": name, "arguments": arguments or {}}
        resp = self.session.call("tools/call", params)
        result = resp.unwrap() or {}
        if not isinstance(result, dict):
            raise ProtocolError("tools/call result must be an object")
        if "content" not in result and "structuredContent" not in result:
            raise ProtocolError("tools/call result needs content or structuredContent")
        return result

    # -- resources -------------------------------------------------------
    def list_resources(self) -> list[dict]:
        if not self.has("resources"):
            return []
        out: list[dict] = []
        cursor = None
        pages = 0
        while True:
            params = {"cursor": cursor} if cursor else {}
            resp = self.session.call("resources/list", params)
            result = resp.unwrap() or {}
            items = result.get("resources") or []
            if not isinstance(items, list):
                raise ProtocolError("resources/list result.resources must be a list")
            for item in items:
                if not isinstance(item, dict) or not item.get("uri"):
                    raise ProtocolError("resource entry needs a uri")
                out.append(item)
            cursor = result.get("nextCursor")
            pages += 1
            if not cursor or pages > 100:
                break
        return out

    def list_resource_templates(self) -> list[dict]:
        if not self.has("resources"):
            return []
        resp = self.session.call("resources/templates/list", {})
        result = resp.unwrap() or {}
        return result.get("resourceTemplates") or []

    def read_resource(self, uri: str) -> dict:
        resp = self.session.call("resources/read", {"uri": uri})
        result = resp.unwrap() or {}
        if "contents" not in result:
            raise ProtocolError("resources/read result needs contents")
        return result

    def subscribe(self, uri: str) -> bool:
        try:
            self.session.call("resources/subscribe", {"uri": uri})
            return True
        except JsonRpcError as exc:
            if exc.rpc_code == INVALID_PARAMS:
                return False
            raise

    # -- skills（MCP Skills 扩展）-----------------------------------------
    def list_skills(self) -> list[dict]:
        if not self.has("skills"):
            return []
        out: list[dict] = []
        cursor = None
        pages = 0
        while True:
            params = {"cursor": cursor} if cursor else {}
            resp = self.session.call("skills/list", params)
            result = resp.unwrap() or {}
            for item in result.get("skills") or []:
                if isinstance(item, dict) and item.get("name"):
                    out.append(item)
            cursor = result.get("nextCursor")
            pages += 1
            if not cursor or pages > 100:
                break
        return out

    def read_skill_file(self, skill: str, path: str) -> bytes:
        resp = self.session.call("skills/read", {"skill": skill, "path": path})
        result = resp.unwrap() or {}
        body = result.get("content", "")
        if isinstance(body, str):
            return body.encode("utf-8")
        return bytes(body)

    # -- 清理 ------------------------------------------------------------
    def close(self) -> None:
        self.session.close()


def _validate_tool(tool) -> None:
    if not isinstance(tool, dict):
        raise ProtocolError("tool entry must be an object")
    if not tool.get("name"):
        raise ProtocolError("tool entry needs a name")
    schema = tool.get("inputSchema")
    if schema is not None and not isinstance(schema, dict):
        raise ProtocolError(f"tool {tool.get('name')}: inputSchema must be an object")
    if isinstance(schema, dict) and schema.get("type") not in (None, "object"):
        raise ProtocolError(f"tool {tool.get('name')}: inputSchema.type must be object")


__all__ = ["Client", "Session"]
