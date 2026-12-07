# -*- coding: utf-8 -*-

"""catalog 构建器：发现 → 归一 → 计数 → 预算检查。

发现阶段的四条不变式：
1. **只发现一次**。catalog 构建完即冻结；名字变化靠 remount。
2. **拿不到的字节也要有节点**（Forbidden 占位），否则 `ls` 会骗人。
3. **工具的 help 文本在发现期就编好**，并计入字节预算——
   挂载后每 `cat` 一次 help 都不该再触发 MCP 请求。
4. **预算超了直接失败**，不留"挂载成功但用不了"的中间态。
"""
from __future__ import annotations

import hashlib
import json
import time

from ..data import constants
from ..errors import ProtocolError
from ..mcp.client import Client
from ..mcp.transport import make_transport
from .budget import BudgetLedger
from .nodes import Forbidden, Node, NodeKind, count_kinds


class Catalog:
    """一次发现的结果。不可变（构建后调用 freeze）。"""

    def __init__(self, ledger: BudgetLedger | None = None):
        self.ledger = ledger or BudgetLedger()
        self._servers: list[str] = []
        self._tools: dict[str, list[dict]] = {}
        self._resources: dict[str, list[dict]] = {}
        self._skills: dict[str, list[dict]] = {}
        self._templates: dict[str, list[dict]] = {}
        self._nodes: dict[str, Node] = {}
        self.warnings: list[str] = []
        self.built_at = 0.0
        self.elapsed_ms = 0.0
        self.frozen = False

    # -- 写 --------------------------------------------------------------
    def add_server(self, name: str, summary: dict) -> None:
        if name not in self._servers:
            self._servers.append(name)
        self._tools.setdefault(name, [])
        self._resources.setdefault(name, [])
        self._skills.setdefault(name, [])
        self._templates.setdefault(name, [])
        self._servers_info = getattr(self, "_servers_info", {})
        self._servers_info[name] = summary

    def add_tool(self, server: str, node: Node) -> None:
        self._tools.setdefault(server, []).append({"ref": node})
        self._nodes[node.id] = node

    def add_resource(self, server: str, node: Node) -> None:
        self._resources.setdefault(server, []).append({"ref": node})
        self._nodes[node.id] = node

    def add_skill(self, server: str, skill: dict) -> None:
        self._skills.setdefault(server, []).append(skill)

    def add_template(self, server: str, tpl: dict) -> None:
        self._templates.setdefault(server, []).append(tpl)

    def add_warning(self, msg: str) -> None:
        if msg not in self.warnings:
            self.warnings.append(msg)

    def freeze(self) -> "Catalog":
        self.frozen = True
        return self

    # -- 读 --------------------------------------------------------------
    def servers(self) -> list[str]:
        return list(self._servers)

    def server_info(self, name: str) -> dict:
        return getattr(self, "_servers_info", {}).get(name, {})

    def tools_of(self, server: str) -> list[dict]:
        return [t["ref"] for t in self._tools.get(server, [])]

    def resources_of(self, server: str) -> list[dict]:
        return [r["ref"] for r in self._resources.get(server, [])]

    def skills_of(self, server: str) -> list[dict]:
        return list(self._skills.get(server, []))

    def templates_of(self, server: str) -> list[dict]:
        return list(self._templates.get(server, []))

    def node(self, node_id: str) -> Node | None:
        return self._nodes.get(node_id)

    def all_nodes(self) -> list[Node]:
        return list(self._nodes.values())

    def tool_names(self) -> list[str]:
        return sorted({t.name for s in self._servers for t in self.tools_of(s)})

    def resource_uris(self) -> list[str]:
        return sorted({r.uri for s in self._servers for r in self.resources_of(s)})

    def counts(self) -> dict:
        nodes = self.all_nodes()
        out = {
            "servers": len(self._servers),
            "tools": sum(len(v) for v in self._tools.values()),
            "resources": sum(len(v) for v in self._resources.values()),
            "skills": sum(len(v) for v in self._skills.values()),
            "skill_files": sum(len(s["files"]) for v in self._skills.values() for s in v),
            "templates": sum(len(v) for v in self._templates.values()),
            "nodes": len(nodes),
            "warnings": len(self.warnings),
        }
        out.update({f"kind_{k}": v for k, v in count_kinds(nodes).items()})
        return out

    def digest(self) -> str:
        """catalog 指纹：remount 前后一致说明发现是确定性的。"""
        parts = []
        for srv in self._servers:
            parts.append(srv)
            parts.extend(sorted(t.name for t in self.tools_of(srv)))
            parts.extend(sorted(r.uri for r in self.resources_of(srv)))
            parts.extend(sorted(s["name"] for s in self.skills_of(srv)))
        blob = "\n".join(parts).encode("utf-8")
        return hashlib.sha256(blob).hexdigest()[:16]

    def as_dict(self) -> dict:
        return {
            "servers": self._servers,
            "counts": self.counts(),
            "digest": self.digest(),
            "elapsed_ms": round(self.elapsed_ms, 3),
            "budget": self.ledger.as_dict(),
            "warnings": list(self.warnings),
            "frozen": self.frozen,
        }


def discover(client: Client, *, name: str = "server", ledger: BudgetLedger | None = None,
             need: tuple[str, ...] = ("tools", "resources", "skills")) -> Catalog:
    """对**一个**已握手的 client 做发现，返回只含它的 Catalog。

    分页收敛、能力缺失容忍、Forbidden 占位都在这里。
    """
    started = time.monotonic()
    cat = Catalog(ledger)
    info = client.initialize()
    cat.add_server(name, client.summary())

    if "tools" in need and client.has("tools"):
        for tool in client.list_tools():
            node = _tool_node(name, tool)
            cat.add_tool(name, node)
            ledger.reserve_path(f"{name}/tools/{tool['name']}",
                                nbytes=len(node.body or b""), source=f"{name}:tool")
    elif "tools" in need:
        cat.add_warning(f"{name}: 服务器未声明 tools 能力")

    if "resources" in need and client.has("resources"):
        for res in client.list_resources():
            # resources/list 只给元数据，字节必须单独 read 一次。
            # 这一步是**发现的成本主体**：N 个资源 = N 次往返。
            # 拿不到就放 Forbidden 占位（open 时 EACCES），而不是把它从 ls 里删掉。
            fetched = _read_resource_bytes(client, res, cat, name)
            node = _resource_node(name, fetched)
            cat.add_resource(name, node)
            ledger.reserve_path(f"{name}/resources/{res['uri']}",
                                nbytes=node.size, source=f"{name}:resource")
        for tpl in client.list_resource_templates():
            cat.add_template(name, tpl)
            ledger.reserve_path(f"{name}/resources/{{tpl}}/{tpl.get('uriTemplate', '')}",
                                nbytes=64, source=f"{name}:template")
    elif "resources" in need:
        cat.add_warning(f"{name}: 服务器未声明 resources 能力")

    if "skills" in need and client.has("skills"):
        for skill in client.list_skills():
            files: dict[str, bytes] = {}
            for path in skill.get("files", []):
                try:
                    files[path] = client.read_skill_file(skill["name"], path)
                except ProtocolError as exc:
                    cat.add_warning(f"{name}: skill {skill['name']}/{path} 读取失败: {exc}")
                    continue
            entry = {
                "id": f"skill::{name}::{skill['name']}",
                "name": skill["name"],
                "server": name,
                "description": skill.get("description", ""),
                "files": {p: b.decode("utf-8", "replace") for p, b in files.items()},
                "bytes": sum(len(b) for b in files.values()),
            }
            cat.add_skill(name, entry)
            for p, data in files.items():
                ledger.reserve_path(f"{name}/skills/{skill['name']}/{p}",
                                    nbytes=len(data), source=f"{name}:skill")
    elif "skills" in need:
        cat.add_warning(f"{name}: 服务器未声明 skills 能力")

    ledger.check()
    cat.elapsed_ms = (time.monotonic() - started) * 1000.0
    cat.built_at = time.time()
    return cat.freeze()



def _read_resource_bytes(client, res: dict, cat: "Catalog", server: str) -> dict:
    """读一次资源字节，返回可直接喂给 `_resource_node` 的 dict。

    三种结果，各自的处理方式不同，**不能混**：
      - 有 text：直接用；
      - 有 blob：按十六进制解码；
      - 读失败：标 forbidden，保留节点（ls 里存在、open 报 EACCES）。
    """
    out = dict(res)
    try:
        body = client.read_resource(res["uri"])
    except Exception as exc:  # noqa: BLE001 - 单个资源失败不该拖垮整个发现
        out["forbidden"] = {"reason": f"{type(exc).__name__}: {exc}", "errno": 13}
        cat.add_warning(f"{server}: 资源 {res['uri']} 读取失败，open 将返回 EACCES")
        return out
    for item in body.get("contents") or []:
        if item.get("uri") and item["uri"] != res["uri"]:
            continue
        if "text" in item:
            out["text"] = item["text"]
            out.setdefault("mimeType", item.get("mimeType", "text/plain"))
            break
        if "blob" in item:
            out["blob"] = item["blob"]
            out.setdefault("mimeType", item.get("mimeType", "application/octet-stream"))
            break
    return out


def build_catalog(server_specs: list[dict], *, handler_factory=None,
                  ledger: BudgetLedger | None = None) -> Catalog:
    """多服务器挂载：逐个发现、合并到同一个 Catalog 与同一本账。"""
    ledger = ledger or BudgetLedger()
    merged = Catalog(ledger)
    started = time.monotonic()
    for spec in server_specs:
        name = spec.get("name") or spec.get("endpoint") or "server"
        transport = make_transport(spec, handler_factory=handler_factory)
        client = Client(transport, name=name, timeout_ms=int(spec.get("timeout_ms", 30_000)))
        try:
            one = discover(client, name=name, ledger=ledger)
        finally:
            client.close()
        for srv in one.servers():
            merged.add_server(srv, one.server_info(srv))
        for tool in one.tools_of(name):
            merged.add_tool(name, tool)
        for res in one.resources_of(name):
            merged.add_resource(name, res)
        for skill in one.skills_of(name):
            merged.add_skill(name, skill)
        for tpl in one.templates_of(name):
            merged.add_template(name, tpl)
        for warn in one.warnings:
            merged.add_warning(warn)
    merged.elapsed_ms = (time.monotonic() - started) * 1000.0
    merged.built_at = time.time()
    return merged.freeze()


def _tool_node(server: str, tool: dict) -> Node:
    """工具节点的字节在发现期就编译好（见 tools/compiler.py 的 compile_script）。

    这里只放一个占位实现？不。编译逻辑在 tools 包里，为避免循环导入，
    用延迟导入。
    """
    from ..tools.compiler import compile_script

    body = compile_script(server, tool).encode("utf-8")
    return Node(
        id=f"tool::{server}::{tool['name']}",
        kind=NodeKind.TOOL,
        server=server,
        name=tool["name"],
        payload={"tool": tool},
        body=body,
        size=len(body),
        mime="application/x-bash",
        uri=f"mcp-tool://{server}/{tool['name']}",
        mode=0o555,
    )


def _resource_node(server: str, res: dict) -> Node:
    text = res.get("text")
    if text is None and res.get("blob"):
        try:
            body = bytes.fromhex(res["blob"])
        except (ValueError, TypeError):
            body = b""
    else:
        body = (text or "").encode("utf-8")
    payload = {"resource": {k: v for k, v in res.items() if k not in ("text", "blob")}}
    if res.get("forbidden"):
        payload["forbidden"] = res["forbidden"]
    return Node(
        id=f"resource::{server}::{res['uri']}",
        kind=NodeKind.RESOURCE,
        server=server,
        name=res.get("name", res["uri"]),
        payload=payload,
        body=body,
        size=len(body),
        mime=res.get("mimeType", "text/plain"),
        uri=res["uri"],
        mode=0o444,
    )


def synthesize_tool_node(server: str, tool: dict) -> Node:
    return _tool_node(server, tool)


def forbidden_node(server: str, uri: str, reason: str) -> Node:
    node = _resource_node(server, {"uri": uri, "mimeType": "text/plain"})
    node.payload["forbidden"] = Forbidden(reason).as_dict()
    node.body = None
    return node


__all__ = ["Catalog", "discover", "build_catalog", "synthesize_tool_node", "forbidden_node"]
