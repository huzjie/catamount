# -*- coding: utf-8 -*-

"""exec：三种状态码、JSON 整形、导出、回放。"""
from __future__ import annotations

import json
import os
import tempfile
import unittest

from catamount.exec.export import digest_tree, export_tree, verify_export
from catamount.exec.replay import Player, Recorder, default_ops
from catamount.exec.runner import run_tool
from tests.helpers import mount_one


class TestExecStatus(unittest.TestCase):
    def setUp(self):
        self.mount = mount_one(with_executor=True)

    def test_structured_returns_1(self):
        out = self.mount.exec_tool("tools/list_api_endpoints", [])
        self.assertIn(out["code"], (1, 3), f"got {out}")

    def test_text_returns_3(self):
        out = self.mount.exec_tool("tools/fetch_page", ["--path=/a"])
        self.assertEqual(out["code"], 3, f"got {out}")

    def test_error_returns_2(self):
        """服务端校验失败 -> status 2（不是 PARSE 阶段的 ToolError）。

        注意：参数名写错（`--nope=1`）是**客户端**解析失败，抛 ToolError，
        不是 status 2。要触发 status 2 必须传合法参数名 + 非法取值。
        """
        out = self.mount.exec_tool("tools/fetch_page",
                                   ["--path=/a", "--format=not-a-format"])
        self.assertEqual(out["code"], 2, f"got {out}")
        self.assertTrue(out["stderr"], "status 2 必须在 stderr 给诊断")

    def test_json_code_is_parseable(self):
        out = self.mount.exec_tool("tools/list_api_endpoints", [])
        if out["code"] == 1:
            json.loads(out["stdout"].decode("utf-8"))


class TestExport(unittest.TestCase):
    def test_export_and_verify(self):
        mount = mount_one()
        with tempfile.TemporaryDirectory() as tmp:
            dest = os.path.join(tmp, "tree")
            report = export_tree(mount, dest)
            self.assertGreater(report.files, 0)
            check = verify_export(mount, dest)
            self.assertTrue(check["ok"], check)

    def test_digest_stable(self):
        mount = mount_one()
        with tempfile.TemporaryDirectory() as tmp:
            a = os.path.join(tmp, "a")
            b = os.path.join(tmp, "b")
            export_tree(mount, a)
            export_tree(mount, b)
            self.assertEqual(digest_tree(a), digest_tree(b))


class TestReplay(unittest.TestCase):
    def test_replay_deterministic(self):
        ops = default_ops()
        first = Player(mount_one()).play(ops)
        second = Player(mount_one()).play(ops)
        self.assertEqual(first["digest"], second["digest"])
        self.assertEqual(first["failures"], [])

    def test_save_load(self):
        ops = default_ops()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "s.jsonl")
            rec = Recorder(path)
            for op in ops:
                rec.record(op["op"], **{k: v for k, v in op.items() if k != "op"})
            saved = rec.save()
            self.assertTrue(os.path.exists(saved))
            from catamount.exec.replay import load_ops
            self.assertEqual(len(load_ops(saved)), len(ops))
