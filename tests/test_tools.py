# -*- coding: utf-8 -*-

"""工具：argv 编解码、help 渲染、脚本编译、heredoc 防注入。"""
from __future__ import annotations

import unittest

from catamount.data import fixtures
import json

from catamount.tools.argv import (
    args_to_shell,
    coerce_typed,
    decode_args,
    encode_args,
    parse_argv,
)
from catamount.tools.compiler import compile_script
from catamount.tools.help import build_heredoc, help_text


SCHEMA = {
    "type": "object",
    "properties": {
        "url": {"type": "string"},
        "timeout": {"type": "integer"},
        "deep": {"type": "boolean"},
        "tags": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["url"],
}


class TestCoerce(unittest.TestCase):
    """coerce_typed(value, decl_type) 第二个参数是**类型名**，不是 schema dict。"""

    def test_integer(self):
        self.assertEqual(coerce_typed("30", "integer"), 30)

    def test_number(self):
        self.assertEqual(coerce_typed("30", "number"), 30.0)

    def test_boolean(self):
        self.assertIs(coerce_typed("true", "boolean"), True)
        self.assertIs(coerce_typed("false", "boolean"), False)

    def test_string_keeps_zeros(self):
        """字符串不能走 int 转换：007 必须还是 007。"""
        self.assertEqual(coerce_typed("007", "string"), "007")

    def test_array_needs_json(self):
        """array 类型要求 JSON 字面量；逗号分隔不合法。"""
        with self.assertRaises(Exception):
            coerce_typed("a,b", "array")
        self.assertEqual(coerce_typed('["a","b"]', "array"), ["a", "b"])

    def test_none_type_passthrough(self):
        self.assertEqual(coerce_typed("raw", None), "raw")


class TestArgv(unittest.TestCase):
    def test_parse_both_forms(self):
        a = parse_argv(["--url=x"])
        b = parse_argv(["--url", "x"])
        self.assertEqual(a.get("url"), "x")
        self.assertEqual(b.get("url"), "x")

    def test_encode_roundtrip(self):
        """encode_args 输出的是 wire bytes（JSON），不是 argv 列表。"""
        args = {"url": "https://x", "timeout": 30}
        wire = encode_args(args)
        self.assertIsInstance(wire, bytes)
        self.assertEqual(json.loads(wire.decode("utf-8"))["url"], "https://x")

    def test_decode_schema_types(self):
        raw = parse_argv(["--url=https://x", "--timeout=30"])
        self.assertEqual(raw["timeout"], "30", "parse 阶段全部是字符串")
        typed = decode_args(raw, SCHEMA)
        self.assertEqual(typed["timeout"], 30, "decode 阶段按 schema 转类型")
        self.assertEqual(typed["url"], "https://x")

    def test_args_to_shell(self):
        argv = args_to_shell({"url": "https://x", "timeout": 30})
        self.assertIn("--url=https://x", argv)


class TestHelp(unittest.TestCase):
    def test_help_mentions_required(self):
        text = help_text("fetch_page", "抓页面", SCHEMA)
        self.assertIn("fetch_page", text)
        self.assertIn("url", text)

    def test_heredoc_returns_body_not_tag(self):
        """build_heredoc 只输出正文 + 结束 tag，不带重定向头。

        重定向头（`$(cat <<'TAG'`）由调用方拼 —— 这个分工是修 bug 定下来的：
        两边都写一遍就是 `command not found`。
        """
        rendered = build_heredoc("hello")
        self.assertTrue(rendered.startswith("hello"))
        self.assertIn("CATAMOUNT_HELP", rendered)
        self.assertNotIn("$(cat <<", rendered, "重定向头不该出现在这里")

    def test_injection_not_executed(self):
        """带 $(...) 的帮助文本不能被当成命令。"""
        evil = "usage: x --u=$(touch /tmp/PWNED_CATAMOUNT)"
        script = compile_script("demo", {
            "name": "x", "description": evil, "inputSchema": SCHEMA,
        })
        # 只验脚本里 tag 带引号（真正执行验证靠 eval runtime 的注入用例）
        self.assertIn("<<'CATAMOUNT_HELP_EOF'", script)


class TestCompiler(unittest.TestCase):
    def test_shebang(self):
        tool = (fixtures.DEMO_SERVER["tools"])[0]
        script = compile_script("docs", tool)
        self.assertTrue(script.startswith("#!"))

    def test_help_marker_present(self):
        tool = (fixtures.DEMO_SERVER["tools"])[0]
        script = compile_script("docs", tool)
        self.assertIn("__CATAMOUNT_HELP", script)

    def test_only_one_heredoc_open(self):
        """曾是 bug：重定向头写两遍，bash 报 command not found。"""
        tool = (fixtures.DEMO_SERVER["tools"])[0]
        script = compile_script("docs", tool)
        self.assertEqual(script.count('"$(cat <<'), 1)


if __name__ == "__main__":
    unittest.main()
