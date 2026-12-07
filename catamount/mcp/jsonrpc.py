# -*- coding: utf-8 -*-

"""JSON-RPC 2.0 的严格子集。

严格点在哪：
- id 必须是 str 或 int，None 是 notification（我们不允许服务器给我们发 notification
  之外的 None-id 响应，收到就判协议错）；
- `error.code` 必须是整数，`error.message` 必须是非空字符串；
- 结果里出现 `result` 与 `error` 同时存在 → 协议错（JSON-RPC 明文禁止）。
"""
from __future__ import annotations

import json

from ..errors import ProtocolError

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603

CODE_NAMES = {
    PARSE_ERROR: "parse_error",
    INVALID_REQUEST: "invalid_request",
    METHOD_NOT_FOUND: "method_not_found",
    INVALID_PARAMS: "invalid_params",
    INTERNAL_ERROR: "internal_error",
}


class JsonRpcError(ProtocolError):
    code = "E_JSONRPC"

    def __init__(self, code: int, message: str, data=None):
        self.rpc_code = code
        self.rpc_name = CODE_NAMES.get(code, "server_error")
        self.data = data
        super().__init__(
            f"{self.rpc_name}({code}): {message}",
            hint="服务器返回错误；data 字段通常有可读原因，`catamount trace` 可见。",
        )


class Response:
    """一次 RPC 的规范化结果。"""

    __slots__ = ("id", "result", "error", "raw", "elapsed_ms")

    def __init__(self, id, result=None, error: JsonRpcError | None = None, raw=None, elapsed_ms=0.0):
        self.id = id
        self.result = result
        self.error = error
        self.raw = raw
        self.elapsed_ms = elapsed_ms

    @property
    def ok(self) -> bool:
        return self.error is None

    def unwrap(self):
        if self.error is not None:
            raise self.error
        return self.result

    def as_dict(self) -> dict:
        out = {"id": self.id, "ok": self.ok, "elapsed_ms": round(self.elapsed_ms, 3)}
        if self.error is not None:
            out["error"] = {"code": self.error.rpc_code, "message": self.error.message}
        else:
            out["result"] = self.result
        return out


def build_request(method: str, params: dict | None, req_id) -> dict:
    if not isinstance(method, str) or not method:
        raise ValueError("method must be a non-empty string")
    msg = {"jsonrpc": "2.0", "id": req_id, "method": method}
    if params is not None:
        msg["params"] = params
    return msg


def build_notification(method: str, params: dict | None = None) -> dict:
    msg = {"jsonrpc": "2.0", "method": method}
    if params is not None:
        msg["params"] = params
    return msg


def parse_response(payload: str | bytes | dict, expect_id=None) -> Response:
    if isinstance(payload, (str, bytes)):
        try:
            obj = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise JsonRpcError(PARSE_ERROR, f"invalid JSON: {exc.msg}") from exc
    else:
        obj = payload

    if not isinstance(obj, dict):
        raise JsonRpcError(INVALID_REQUEST, f"response must be an object, got {type(obj).__name__}")
    if obj.get("jsonrpc") != "2.0":
        raise JsonRpcError(INVALID_REQUEST, "missing or wrong jsonrpc version")
    if "id" not in obj:
        raise JsonRpcError(INVALID_REQUEST, "response without id (only notifications may omit it)")
    rid = obj["id"]
    if not isinstance(rid, (str, int)) or isinstance(rid, bool):
        raise JsonRpcError(INVALID_REQUEST, f"bad id type: {type(rid).__name__}")
    if expect_id is not None and rid != expect_id:
        raise JsonRpcError(INVALID_REQUEST, f"id mismatch: got {rid!r}, expected {expect_id!r}")
    has_result = "result" in obj
    has_error = "error" in obj
    if has_result and has_error:
        raise JsonRpcError(INVALID_REQUEST, "both result and error present")
    if not has_result and not has_error:
        raise JsonRpcError(INVALID_REQUEST, "neither result nor error present")
    if has_error:
        err = obj["error"]
        if not isinstance(err, dict):
            raise JsonRpcError(INVALID_REQUEST, "error must be an object")
        code = err.get("code")
        msg = err.get("message")
        if not isinstance(code, int) or isinstance(code, bool):
            raise JsonRpcError(INVALID_REQUEST, "error.code must be an integer")
        if not isinstance(msg, str) or not msg:
            raise JsonRpcError(INVALID_REQUEST, "error.message must be a non-empty string")
        return Response(rid, error=JsonRpcError(code, msg, err.get("data")), raw=obj)
    return Response(rid, result=obj["result"], raw=obj)


def is_error_code(result) -> bool:
    """MCP 约定：工具自身错误放在 result.isError，而不是 RPC error。"""
    return isinstance(result, dict) and bool(result.get("isError"))


__all__ = [
    "JsonRpcError", "Response", "build_request", "build_notification", "parse_response",
    "is_error_code", "CODE_NAMES",
    "PARSE_ERROR", "INVALID_REQUEST", "METHOD_NOT_FOUND", "INVALID_PARAMS", "INTERNAL_ERROR",
]
