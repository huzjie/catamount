# -*- coding: utf-8 -*-

"""可运行的 fixture MCP 服务器（离线、确定性）。

存在的理由：一个挂载层如果没有"不依赖网络也能跑通的服务器"，
它的正确性就只能靠运气。testkit 让 `python -m catamount.testkit serve --fixture docs`
变成一个真的能用 stdio 挂载的服务器。
"""
from .server import FixtureServer, build_from_fixture

__all__ = ["FixtureServer", "build_from_fixture"]
