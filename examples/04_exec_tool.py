# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

"""执行：真的调工具，看 RUN 的三种状态码。

    python examples/04_exec_tool.py

`exec_tool(path, argv)` 收的是 **argv 列表**（不是 dict），返回
`{code, stdout, stderr}`。code 就是 ioctl RUN 的 status：
  1 = JSON 成功   2 = 工具错误   3 = 纯文本   0 = legacy
"""
import json
import sys

from catamount.catalog.builder import build_catalog
from catamount.data import fixtures
from catamount.exec.executor import Executor
from catamount.namespace.layout import build_paths
from catamount.testkit.server import FixtureServer
from catamount.vfs.mount import Mount


def factory(spec):
    return FixtureServer(fixtures.get(spec.get("fixture", "docs"))).handle


STATUS = {0: "legacy", 1: "json_ok", 2: "tool_error", 3: "verbatim_text"}


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    specs = [{"name": "docs", "transport": "memory", "fixture": "docs"}]
    cat = build_catalog(specs, handler_factory=factory)
    mount = Mount(cat, build_paths(cat), config={"mount": {"named": False}})
    mount.executor = Executor(specs, handler_factory=factory)

    cases = [
        ("tools/fetch_page", ["--path=/guide/intro", "--format=md"]),
        ("tools/search_docs", ["--query=mount"]),
        ("tools/list_api_endpoints", []),
    ]
    for path, argv in cases:
        out = mount.exec_tool(path, argv)
        code = out.get("code")
        stdout = out.get("stdout") or b""
        stderr = out.get("stderr") or b""
        print(f"{path} {argv}")
        print(f"  code   = {code} ({STATUS.get(code, '?')})")
        print(f"  stdout = {len(stdout)} B")
        body = stdout.decode("utf-8", "replace")
        print(f"  body   = {body[:110].replace(chr(10), ' ')}")
        if stderr:
            print(f"  stderr = {stderr.decode('utf-8', 'replace')[:110]}")
        # 演示 status 1 与 3 的区别：1 能 json.loads，3 不能（或不该）
        if code == 1:
            try:
                parsed = json.loads(body)
                print(f"  json   = OK（{type(parsed).__name__}）")
            except json.JSONDecodeError:
                print("  json   = 解析失败（status 1 应该是合法 JSON）")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
