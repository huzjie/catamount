# -*- coding: utf-8 -*-

"""内置 fixture 服务器描述。

没有 fixture 的项目无法被独立验证——"跑起来才知道对错"是最坏的验证方式。
这里把 fixture 写成纯数据（不 import 任何包内模块），第 2 批的 testkit
负责把它翻译成可运行的服务器。
"""
from __future__ import annotations

#: 单服务器 fixture：一个资源模板、一个具体资源、两个技能、三个工具。
DEMO_SERVER = {
    "name": "docs",
    "protocolVersion": "2026-11",
    "capabilities": {
        "tools": {"listChanged": True},
        "resources": {"subscribe": True, "listChanged": True},
        "skills": {"version": "0.3"},
        "prompts": {},
    },
    "serverInfo": {"name": "catamount-fixture-docs", "version": "0.9.1"},
    "tools": [
        {
            "name": "list_api_endpoints",
            "description": "列出全部 API endpoint。无参数。",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "name": "search_docs",
            "description": "在文档库里做子串搜索。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "搜索词"},
                    "limit": {"type": "integer", "description": "条数上限", "default": 5},
                    "pretty": {"type": "boolean", "description": "是否缩进输出", "default": False},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
        {
            "name": "fetch_page",
            "description": "取一页文档正文。失败时返回错误对象。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "format": {"type": "string", "enum": ["md", "json", "text"]},
                },
                "required": ["path"],
                "additionalProperties": False,
            },
        },
    ],
    "toolBehavior": {
        "list_api_endpoints": {"kind": "json"},
        "search_docs": {"kind": "text"},
        "fetch_page": {"kind": "text", "failOn": ["/404", "/missing"]},
    },
    "resources": [
        {"uri": "foo://a/b/c", "name": "deep", "mimeType": "text/plain", "text": "deep node"},
        {"uri": "foo://a/b", "name": "parent", "mimeType": "text/plain", "text": "parent node"},
        {"uri": "docs://guide/install", "name": "install", "mimeType": "text/markdown",
         "text": "# Install\n\npip install catamount"},
        {"uri": "docs://guide/quickstart", "name": "quickstart", "mimeType": "text/markdown",
         "text": "# Quickstart\n\ncatamount mount ./mnt"},
    ],
    "resourceTemplates": [
        {"uriTemplate": "records://team/{id}", "name": "team record",
         "mimeType": "application/json"},
    ],
    "skills": [
        {
            "name": "demo",
            "description": "演示技能：如何在此仓库里跑冒烟。",
            "files": {
                "SKILL.md": "# demo skill\n\nrun `make smoke`\n",
                "references/guide.txt": "reference text\n",
            },
        },
        {
            "name": "audit",
            "description": "审计技能：检查 catalog 预算。",
            "files": {"SKILL.md": "# audit skill\n\ncheck catalog budget\n"},
        },
    ],
}

#: 两个服务器的 mount：docs 与 local 各有一个同名 `search` 工具，
#: 用来验证"跨服务器同名 → 加 `<server>:` 前缀"这条规则。
#: 注意：同服务器内部的工具重名由服务器自己保证唯一，挂载层不消解。
COLLIDING_SERVER = {
    "name": "local",
    "protocolVersion": "2026-11",
    "capabilities": {"tools": {}, "resources": {}, "prompts": {}},
    "serverInfo": {"name": "catamount-fixture-local", "version": "0.2.0"},
    "tools": [
        {
            "name": "search",
            "description": "本地文件搜索。",
            "inputSchema": {
                "type": "object",
                "properties": {"pattern": {"type": "string"}},
                "required": ["pattern"],
            },
        }
    ],
    "toolBehavior": {"search": {"kind": "text"}},
    "resources": [
        {"uri": "file:///repo/README.md", "name": "readme", "mimeType": "text/markdown",
         "text": "# repo\n"},
    ],
}

#: 一个只有 resources、没有 tools 的服务器：验证"目录只在有内容时出现"。
RESOURCES_ONLY = {
    "name": "kb",
    "protocolVersion": "2026-11",
    "capabilities": {"resources": {"listChanged": False}},
    "serverInfo": {"name": "catamount-fixture-kb", "version": "1.0.0"},
    "resources": [
        {"uri": "kb://policy/leave", "name": "leave", "mimeType": "text/plain",
         "text": "annual leave policy v3"},
        {"uri": "kb://policy/expense", "name": "expense", "mimeType": "text/plain",
         "text": "expense policy v2"},
    ],
}

#: 一个会把名字搞得很难看的服务器：空组件、点段、`%`、`~`、非层级 URI、超长名。
NASTY_SERVER = {
    "name": "nasty",
    "protocolVersion": "2026-11",
    "capabilities": {"resources": {}, "skills": {}},
    "serverInfo": {"name": "catamount-fixture-nasty", "version": "0.0.1"},
    "resources": [
        {"uri": "bad://a//b", "name": "empty-mid", "mimeType": "text/plain", "text": "x"},
        {"uri": "bad://a/../b", "name": "dotdot", "mimeType": "text/plain", "text": "y"},
        {"uri": "bad://pct/100%", "name": "percent", "mimeType": "text/plain", "text": "z"},
        {"uri": "bad://tilde/~x", "name": "tilde", "mimeType": "text/plain", "text": "w"},
        {"uri": "urn:isbn:0451450523", "name": "opaque", "mimeType": "text/plain", "text": "v"},
        {"uri": "bad://q?x=1#frag", "name": "suffix", "mimeType": "text/plain", "text": "u"},
        {"uri": "bad://parent", "name": "both", "mimeType": "text/plain", "text": "t"},
        {"uri": "bad://parent/child", "name": "child", "mimeType": "text/plain", "text": "s"},
    ],
}

#: 全部 fixture 的注册表（按名字）。
REGISTRY = {
    "docs": DEMO_SERVER,
    "local": COLLIDING_SERVER,
    "kb": RESOURCES_ONLY,
    "nasty": NASTY_SERVER,
}


def get(name: str) -> dict:
    if name not in REGISTRY:
        return DEMO_SERVER
    return REGISTRY[name]


def names() -> list[str]:
    return sorted(REGISTRY)


def demo_tools() -> list[str]:
    return [t["name"] for t in DEMO_SERVER["tools"]]


def demo_resources() -> list[str]:
    return [r["uri"] for r in DEMO_SERVER["resources"]]


def server_names() -> list[str]:
    return [s["name"] for s in REGISTRY.values()]


__all__ = [
    "DEMO_SERVER", "COLLIDING_SERVER", "RESOURCES_ONLY", "NASTY_SERVER", "REGISTRY",
    "get", "names", "demo_tools", "demo_resources", "server_names",
]
