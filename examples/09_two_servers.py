# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

"""两个服务器：同名冲突两侧都加前缀，唯一名保持原样。

    python examples/09_two_servers.py
"""
import copy
import sys

from catamount.catalog.builder import build_catalog
from catamount.data import fixtures
from catamount.namespace.layout import build_paths
from catamount.testkit.server import FixtureServer
from catamount.vfs.mount import Mount


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    # alpha 本来没有 search，手动加一个，造出真冲突
    alpha = copy.deepcopy(fixtures.DEMO_SERVER)
    alpha["name"] = "alpha"
    alpha["tools"] = list(alpha["tools"]) + [{
        "name": "search", "description": "alpha 侧搜索",
        "inputSchema": {"type": "object", "properties": {}},
    }]
    alpha["toolBehavior"] = dict(alpha.get("toolBehavior") or {}, search={"kind": "text"})

    beta = copy.deepcopy(fixtures.COLLIDING_SERVER)
    beta["name"] = "beta"

    def factory(spec):
        return FixtureServer(alpha if spec["name"] == "alpha" else beta).handle

    specs = [
        {"name": "alpha", "transport": "memory", "fixture": "alpha"},
        {"name": "beta", "transport": "memory", "fixture": "beta"},
    ]
    cat = build_catalog(specs, handler_factory=factory)
    mount = Mount(cat, build_paths(cat), config={"mount": {"named": False}})

    names = [n for n in mount.ls("tools") if n not in (".", "..")]
    print("tools/：")
    for name in names:
        print(f"  {name}")
    print()

    checks = [
        ("alpha:search 存在", "alpha:search" in names),
        ("beta:search  存在", "beta:search" in names),
        ("裸 search 不存在", "search" not in names),
        ("fetch_page 保持原样", "fetch_page" in names),
    ]
    for label, ok in checks:
        print(f"  {'✔' if ok else '✘'} {label}")

    print()
    print("裸 search 幸存 = 后挂的服务器静默覆盖了先挂的。")
    print("那是最难查的一类不确定性：挂载顺序变了，导出结果就变了。")
    return 0 if all(ok for _, ok in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
