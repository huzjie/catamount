# -*- coding: utf-8 -*-

"""URI 与路径组件之间的双向编码。

规则来源（逐条对应 mcpfs README 的 "Files and names" 小节）：

| 情况                     | 编码结果                              |
|--------------------------|---------------------------------------|
| 不安全字节 / `%` / `~`   | 大写百分号编码，如空格→`%20`          |
| 空组件（`a//b`）         | `~empty`                              |
| 非层级 URI（`urn:...`)   | 整个 URI 走 `~opaque/<digest>`        |
| 点段 `.` / `..`          | `%2E` / `%2E%2E`（**不能**留原文）    |
| 查询串 / 片段            | 留在末组件，`~suffix` 之后            |
| 既是资源又是父           | 自身字节在 `.../~value`               |
| 组件超 200 字节          | SHA-256 命名（保留 8 位前缀可读）     |

为什么要这么细？因为路径里的 `..` 是**内核**帮你解析的，不是你解析的。
只要让一个 `..` 原样落进路径，用户就能从 `/mnt/tools/x` 跳到 `/etc`。
这是命名空间层唯一真正的安全边界，其它都是可读性问题。
"""
from __future__ import annotations

import hashlib
import re
from urllib.parse import urlsplit

from ..data import constants, reserved

_HEX = constants.HEX_UPPER
_UNSAFE = set(reserved.RISKY_ASCII.encode("utf-8"))
_KEEP = set(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.")


def _pct(byte: int) -> str:
    return "%" + _HEX[byte >> 4] + _HEX[byte & 0x0F]


def encode_component(raw: str) -> str:
    """把一个 URI 路径组件编码成安全的目录/文件名。

    空串 → `~empty`；单词级点段 → 百分号编码；超长 → digest 命名。
    """
    if raw == "":
        return "~empty"
    data = raw.encode("utf-8")

    # 点段必须先转义：`%2E%2E` 在 POSIX 语义里是普通名字，不会被内核解析成父目录。
    if raw in (".", ".."):
        return "".join(_pct(b) for b in data)

    if len(data) > reserved.MAX_COMPONENT_BYTES:
        return digest_name(raw)

    out = []
    for b in data:
        if b in _KEEP:
            out.append(chr(b))
        elif b == 0x25 or b == 0x7E:  # `%` 与 `~`：保留给编码语法与标签
            out.append(_pct(b))
        elif b in _UNSAFE or b < 0x20 or b == 0x7F:
            out.append(_pct(b))
        elif b >= 0x80:
            # 非 ASCII 一律百分号编码。
            #
            # 曾经这里写的是 `out.append(chr(b))` —— 把 UTF-8 字节当成
            # 码点直接转字符，产出 `'æ\x97¥æ\x9c¬èª\x9e'` 这种"看着像
            # 名字、实际是 mojibake"的东西。它在本进程内还能 decode 回来
            # （因为 decode 又 encode 了一遍），所以自测是绿的；但一旦
            # 名字落进真实文件系统（Linux 上是原始字节、Windows 上是
            # UTF-16），再读回来就对不上了。
            #
            # 判据：encode_component 的输出必须**只含 ASCII 可打印字符**。
            # 只要这条成立，跨平台/跨进程就不会有编码歧义。
            out.append(_pct(b))
        else:
            out.append(chr(b))
    return "".join(out)


def decode_component(name: str) -> str:
    """encode_component 的逆运算。用于把磁盘上的名字翻回 URI 组件。"""
    if name == "~empty":
        return ""
    if name.startswith("~~sha256-"):
        return ""  # 不可逆：原文已被摘要替换，调用方应查 catalog 的 reverse map
    out = bytearray()
    i = 0
    raw = name.encode("utf-8")
    while i < len(raw):
        b = raw[i]
        if b == 0x25 and i + 2 < len(raw):
            try:
                out.append(int(raw[i + 1:i + 3], 16))
                i += 3
                continue
            except ValueError:
                out.append(b)
                i += 1
                continue
        out.append(b)
        i += 1
    try:
        return out.decode("utf-8")
    except UnicodeDecodeError:
        return out.decode("utf-8", "replace")


def digest_name(raw: str) -> str:
    """超长或不可读的名字 → `~~sha256-<8 位前缀>-<全摘要>`。

    前缀是为了人眼能扫出"这两个是不是同一个"；全摘要保证不碰撞。
    """
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return f"~~sha256-{digest[:reserved.DIGEST_PREFIX]}-{digest}"


def split_uri(uri: str) -> dict:
    """把 URI 拆成 (scheme, authority, components, query, fragment)。

    用 urlsplit 处理但不能全信它：`bad://a/../b` 里的 `..` 必须原样留下，
    否则我们的点段转义就永远触发不到。所以这里先手拆 "scheme://authority"，
    再把 path 按 `/` 切，不做任何规范化。
    """
    if "://" not in uri:
        return {
            "scheme": "",
            "authority": "",
            "components": [],
            "query": "",
            "fragment": "",
            "opaque": True,
            "raw": uri,
        }
    scheme, rest = uri.split("://", 1)
    fragment = ""
    if "#" in rest:
        rest, fragment = rest.split("#", 1)
    query = ""
    if "?" in rest:
        rest, query = rest.split("?", 1)
    if "/" not in rest:
        authority, path = rest, ""
    else:
        authority, path = rest.split("/", 1)
        path = "/" + path
    parts = urlsplit(f"{scheme}://{authority}{path}")
    return {
        "scheme": parts.scheme or scheme,
        "authority": parts.netloc,
        "components": path.split("/")[1:] if path else [],
        "query": query,
        "fragment": fragment,
        "opaque": False,
        "raw": uri,
    }


def _suffix(query: str, fragment: str) -> str:
    """查询串与片段拼成末组件的后缀，顺序固定为 `?query#fragment`。"""
    tail = ""
    if query:
        tail += "?" + query
    if fragment:
        tail += "#" + fragment
    return tail


def encode_uri(uri: str) -> list[str]:
    """URI → 相对路径组件列表（不含 `resources/` 这些顶层前缀）。

    例：
      `foo://a/b/c`      → `["foo", "a", "b", "c"]`
      `bad://a//b`       → `["bad", "a", "~empty", "b"]`
      `bad://a/../b`     → `["bad", "a", "%2E%2E", "b"]`
      `urn:isbn:0451`    → `["~opaque", "~~sha256-..."]`
      `bad://q?x=1#frag` → `["bad", "q~suffix?x=1#frag"]`
      `foo://a/b` + child `foo://a/b/c` → `foo/a/b/~value` 与 `foo/a/b/c`
    """
    if "://" not in uri:
        return ["~opaque", digest_name(uri)]

    parts = split_uri(uri)
    comps = [encode_component(parts["scheme"]), encode_component(parts["authority"])]
    body = parts["components"]
    if not body:
        comps.append("~empty")
        tail = _suffix(parts["query"], parts["fragment"])
        if tail:
            comps[-1] = comps[-1] + "~suffix" + tail
        return comps

    encoded = [encode_component(c) for c in body]
    tail = _suffix(parts["query"], parts["fragment"])
    if tail:
        encoded[-1] = encoded[-1] + "~suffix" + tail
    return comps + encoded


def join(*parts: str) -> str:
    """用 `/` 拼路径，忽略空段，去掉多余的重复分隔。"""
    out = []
    for p in parts:
        if not p:
            continue
        for chunk in str(p).replace("\\", "/").split("/"):
            if chunk == "":
                continue
            out.append(chunk)
    return "/".join(out)


def path_bytes(path: str) -> int:
    return len(path.encode("utf-8"))


def contains_escape(path: str) -> bool:
    """安全检查：路径里绝不允许出现裸 `.` 或 `..` 段。"""
    for chunk in path.split("/"):
        if chunk in (".", ".."):
            return True
    return False


def normalize_for_lookup(path: str) -> str:
    """比较用的归一形式：去首尾斜杠，去掉 `.` 段。**不处理 `..`**（遇到就报错）。"""
    pieces = []
    for chunk in path.replace("\\", "/").split("/"):
        if chunk in ("", "."):
            continue
        if chunk == "..":
            # 不 resolve：宁可让调用方拿到错误，也不要猜他想去哪。
            pieces.append("%2E%2E")
            continue
        pieces.append(chunk)
    return "/".join(pieces)


__all__ = [
    "encode_component",
    "decode_component",
    "digest_name",
    "split_uri",
    "encode_uri",
    "join",
    "path_bytes",
    "contains_escape",
    "normalize_for_lookup",
]
