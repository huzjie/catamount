# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

"""读文件：列出全部文件，打印每个的前 80 字节。

    python examples/02_list_and_cat.py
"""
import sys

from catamount.catalog.builder import build_catalog
from catamount.data import fixtures
from catamount.namespace.layout import build_paths
from catamount.testkit.server import FixtureServer
from catamount.vfs.mount import Mount


def factory(spec):
    return FixtureServer(fixtures.get(spec.get("fixture", "docs"))).handle


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    cat = build_catalog([{"name": "docs", "transport": "memory", "fixture": "docs"}],
                        handler_factory=factory)
    mount = Mount(cat, build_paths(cat), config={"mount": {"named": False}})

    files = sorted(p for p, kind, _ in mount.ns.walk() if kind == "file")
    print(f"共 {len(files)} 个文件")
    print()
    for path in files:
        body = mount.read_all(path)
        head = body[:80].decode("utf-8", "replace").replace("\n", "\\n")
        print(path)
        print(f"  {len(body)} B  |  {head}{'…' if len(body) > 80 else ''}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
