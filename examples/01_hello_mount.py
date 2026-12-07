# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

"""最小挂载：建 catalog、算路径、列出根目录。

    python examples/01_hello_mount.py
"""
from catamount.catalog.builder import build_catalog
from catamount.data import fixtures
from catamount.namespace.layout import build_paths
from catamount.testkit.server import FixtureServer
from catamount.vfs.mount import Mount


def factory(spec):
    return FixtureServer(fixtures.get(spec.get("fixture", "docs"))).handle


def main() -> int:
    sys_stdout = sys.stdout
    try:
        sys_stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    specs = [{"name": "docs", "transport": "memory", "fixture": "docs"}]
    cat = build_catalog(specs, handler_factory=factory)
    mount = Mount(cat, build_paths(cat), config={"mount": {"named": False}})

    print(f"服务器：{cat.servers()}")
    print(f"节点数：{len(cat.all_nodes())}")
    print()
    print("根目录：")
    for name in mount.ls(""):
        print(f"  {name}")
    print()
    print("tools/：")
    for name in mount.ls("tools"):
        if name in (".", ".."):
            continue
        size = len(mount.read_all(f"tools/{name}"))
        print(f"  {name:<24} {size:>6} B")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
