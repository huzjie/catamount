# -*- coding: utf-8 -*-

"""catalog：发现、预算、分页、合并、冲突。"""
from __future__ import annotations

import unittest

from catamount.catalog.budget import Budget, BudgetLedger
from catamount.data import fixtures
from catamount.errors import BudgetError
from tests.helpers import factory, mount_one, mount_two, with_tool


class TestDiscover(unittest.TestCase):
    def test_tools_present(self):
        mount = mount_one()
        names = [n for n in mount.ls("tools") if n not in (".", "..")]
        self.assertIn("fetch_page", names)
        self.assertIn("search_docs", names)

    def test_resources_have_body(self):
        """resources/list 只给元数据，discover 必须额外 read。"""
        mount = mount_one()
        body = mount.read_all("resources/docs/guide/install")
        self.assertTrue(body, "资源必须有内容，不能是空文件")

    def test_skills_mounted(self):
        mount = mount_one()
        names = [n.rstrip("/") for n in mount.ls("skills") if n not in (".", "..")]
        self.assertIn("demo", names)


class TestCollision(unittest.TestCase):
    def test_both_prefixed(self):
        alpha = with_tool(fixtures.DEMO_SERVER, "search", "alpha 搜索")
        alpha["name"] = "alpha"
        beta = fixtures.COLLIDING_SERVER
        mount = mount_two(alpha, beta)

        names = [n for n in mount.ls("tools") if n not in (".", "..")]
        self.assertIn("alpha:search", names)
        self.assertIn("beta:search", names)

    def test_no_bare_name(self):
        alpha = with_tool(fixtures.DEMO_SERVER, "search", "alpha 搜索")
        alpha["name"] = "alpha"
        mount = mount_two(alpha, fixtures.COLLIDING_SERVER)
        names = [n for n in mount.ls("tools") if n not in (".", "..")]
        self.assertNotIn("search", names,
                         "裸名幸存 = 后挂服务器静默覆盖，必须避免")

    def test_unique_names_intact(self):
        alpha = with_tool(fixtures.DEMO_SERVER, "search", "alpha 搜索")
        alpha["name"] = "alpha"
        mount = mount_two(alpha, fixtures.COLLIDING_SERVER)
        names = [n for n in mount.ls("tools") if n not in (".", "..")]
        self.assertIn("fetch_page", names)


class TestBudget(unittest.TestCase):
    """账本是「边发现边记」，不是发现完再算 —— 否则 OOM 时已经来不及。"""

    def test_charge_counts(self):
        budget = Budget(1000, "nodes")
        budget.charge(10, "test")
        self.assertEqual(budget.used, 10)
        self.assertEqual(budget.remaining(), 990)

    def test_overflow_raises_on_enforce(self):
        budget = Budget(5, "nodes")
        budget.charge(10, "test")
        with self.assertRaises(BudgetError):
            budget.enforce()

    def test_would_exceed(self):
        budget = Budget(10, "nodes")
        budget.charge(8, "test")
        self.assertFalse(budget.would_exceed(1))
        self.assertTrue(budget.would_exceed(5))

    def test_ledger_reserve_path_counts_parents(self):
        """父目录也计一次 —— 这就是「估算偏大」的来源，是刻意的。"""
        ledger = BudgetLedger()
        ledger.reserve_path("a/b/c", nbytes=10)
        self.assertEqual(ledger.entries, 1)
        self.assertEqual(ledger.nodes.used, 3, "a / a/b / a/b/c 各计一次")

    def test_shared_prefix_not_double_counted(self):
        ledger = BudgetLedger()
        ledger.reserve_path("x/y/one", nbytes=10)
        before = ledger.nodes.used
        ledger.reserve_path("x/y/two", nbytes=10)
        # 只多计了 two 这一层，x 与 x/y 是共享的
        self.assertEqual(ledger.nodes.used - before, 1)

    def test_as_dict_has_amplification(self):
        ledger = BudgetLedger()
        ledger.reserve_path("a/b", nbytes=1)
        d = ledger.as_dict()
        self.assertIn("prefix_amplification", d)
        self.assertGreater(d["prefix_amplification"], 0)

    def test_headroom_positive(self):
        mount = mount_one()
        ledger = mount.catalog.ledger
        self.assertGreater(ledger.nodes.remaining(), 0)
