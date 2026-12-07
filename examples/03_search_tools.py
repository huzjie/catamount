# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

"""检索：按关键词找工具，并从 payload 里读 description / inputSchema。

    python examples/03_search_tools.py
    python examples/03_search_tools.py page
"""
import sys

from catamount.catalog.builder import build_catalog
from catamount.data import fixtures
from catamount.namespace.layout import build_paths
from catamount.testkit.server import FixtureServer
from catamount.vfs.mount import Mount


def factory(spec):
    return FixtureServer(fixtures.get(spec.get("fixture", "docs"))).handle


def tool_meta(node) -> dict:
    """Node.payload["tool"] 才是真实的 MCP 工具定义。"""
    return (node.payload or {}).get("tool") or {}


def main(argv: list[str]) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    needle = (argv[0] if argv else "").lower()

    cat = build_catalog([{"name": "docs", "transport": "memory", "fixture": "docs"}],
                        handler_factory=factory)
    mount = Mount(cat, build_paths(cat), config={"mount": {"named": False}})

    print(f"查询：{needle!r}")
    print()
    hits = 0
    for node in cat.tools_of("docs"):
        meta = tool_meta(node)
        text = f"{node.name} {meta.get('description', '')}"
        if needle not in text.lower():
            continue
        hits += 1
        print(f"✔ {node.name}")
        print(f"  {meta.get('description', '')}")

        schema = meta.get("inputSchema") or {}
        props = schema.get("properties") or {}
        required = set(schema.get("required") or [])
        if props:
            flags = []
            for key, spec in props.items():
                star = "*" if key in required else ""
                extra = ""
                if spec.get("enum"):
                    extra = f"[{'|'.join(map(str, spec['enum']))}]"
                flags.append(f"{key}:{spec.get('type', '?')}{extra}{star}")
            print(f"  参数 {', '.join(flags)}")
        else:
            print("  参数（无）")
        print()

    print(f"{hits} 个命中")
    return 0 if hits or not needle else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
