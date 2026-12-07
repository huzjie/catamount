# -*- coding: utf-8 -*-

"""评测：4 个套件全绿 + 报告格式。"""
from __future__ import annotations

import json
import unittest

from catamount.eval.report import as_json, as_markdown, as_tsv
from catamount.eval.run import SUITES, run_eval


class TestSuites(unittest.TestCase):
    def test_smoke_all_pass(self):
        r = run_eval(config_path="config.yaml", suite="smoke")
        self.assertEqual(r["passed"], r["total"], r)

    def test_core_all_pass(self):
        r = run_eval(config_path="config.yaml", suite="core")
        self.assertEqual(r["passed"], r["total"], r)

    def test_naming_all_pass(self):
        r = run_eval(config_path="config.yaml", suite="naming")
        self.assertEqual(r["passed"], r["total"], r)

    def test_runtime_all_pass(self):
        r = run_eval(config_path="config.yaml", suite="runtime")
        self.assertEqual(r["passed"], r["total"], r)

    def test_all_suites_known(self):
        self.assertEqual(set(SUITES), {"smoke", "core", "naming", "runtime"})


class TestReport(unittest.TestCase):
    def setUp(self):
        self.result = run_eval(config_path="config.yaml", suite="smoke")

    def test_json_parseable(self):
        text = as_json(self.result)
        parsed = json.loads(text)
        self.assertIn("tasks", parsed)

    def test_markdown_has_table(self):
        text = as_markdown(self.result)
        self.assertIn("|", text)
        self.assertIn("✅", text + "✅")

    def test_tsv_has_tabs(self):
        text = as_tsv(self.result)
        self.assertIn("\t", text)


if __name__ == "__main__":
    unittest.main()
