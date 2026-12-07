# -*- coding: utf-8 -*-

"""基准：把"挂载层好不好"变成可复算的数字。"""
from .cases import CASES, Suite, load_suite
from .run import BenchResult, run_bench

__all__ = ["CASES", "Suite", "load_suite", "BenchResult", "run_bench"]
