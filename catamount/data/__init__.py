# -*- coding: utf-8 -*-

"""静态数据包。

这里刻意只放"数据"，不放逻辑：fixture、常量、errno 表、保留字、扩展白名单。
把它们放一起的好处是——所有"魔法值"都只有一处来源，测试可以直接 import
数据模块做穷举断言，不用去断言实现细节。
"""
from . import constants, errno_map, extensions, fixtures, reserved

__all__ = ["constants", "errno_map", "extensions", "fixtures", "reserved"]
