# -*- coding: utf-8 -*-

"""最小可用的 MCP 客户端实现（零依赖）。

只实现挂载需要的四个方法：
  initialize / tools.list, tools.call / resources.list, resources.read
  / skills.manifest, skills.read（MCP Skills 扩展）
其余（prompts / sampling / elicitation）在协议层**显式拒绝**并给出原因，
不做静默退化。
"""
from .client import Client, Session
from .jsonrpc import (
    INTERNAL_ERROR,
    INVALID_PARAMS,
    INVALID_REQUEST,
    METHOD_NOT_FOUND,
    PARSE_ERROR,
    JsonRpcError,
    Response,
    build_request,
    parse_response,
)
from .transport import MemoryTransport, StdioTransport, StreamableHttpTransport, make_transport

__all__ = [
    "Client",
    "Session",
    "JsonRpcError",
    "Response",
    "build_request",
    "parse_response",
    "PARSE_ERROR",
    "INVALID_REQUEST",
    "METHOD_NOT_FOUND",
    "INVALID_PARAMS",
    "INTERNAL_ERROR",
    "MemoryTransport",
    "StdioTransport",
    "StreamableHttpTransport",
    "make_transport",
]
