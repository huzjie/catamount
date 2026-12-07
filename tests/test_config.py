# -*- coding: utf-8 -*-

"""config：mini-YAML 解析、schema 校验、全部预设可加载。"""
from __future__ import annotations

import os
import unittest

from catamount.config import load, validate
from catamount.config.loader import dump

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_DIR = os.path.join(ROOT, "configs")


class TestLoader(unittest.TestCase):
    def _write(self, text: str, tmp: str) -> str:
        path = os.path.join(tmp, "c.yaml")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def test_nested_mapping(self):
        with tempfile_dir() as tmp:
            path = self._write("mount:\n  root: /m\n  readonly: true\n", tmp)
            cfg = load(path)
            self.assertEqual(cfg["mount"]["root"], "/m")
            self.assertIs(cfg["mount"]["readonly"], True)

    def test_top_level_list(self):
        """曾是 bug：servers: 后跟 - name: 的形状反复解析错。"""
        with tempfile_dir() as tmp:
            path = self._write(
                "servers:\n  - name: docs\n    transport: memory\n", tmp)
            cfg = load(path)
            self.assertIsInstance(cfg["servers"], list)
            self.assertEqual(cfg["servers"][0]["name"], "docs")

    def test_two_servers(self):
        with tempfile_dir() as tmp:
            path = self._write(
                "servers:\n  - name: a\n    transport: memory\n"
                "  - name: b\n    transport: stdio\n    command: npx\n", tmp)
            cfg = load(path)
            self.assertEqual(len(cfg["servers"]), 2)
            self.assertEqual(cfg["servers"][1]["command"], "npx")

    def test_comment_ignored(self):
        with tempfile_dir() as tmp:
            path = self._write("# 注释\nmount:\n  root: /m  # 尾注释\n", tmp)
            cfg = load(path)
            self.assertEqual(cfg["mount"]["root"], "/m")

    def test_inline_list(self):
        with tempfile_dir() as tmp:
            path = self._write("eval:\n  seeds: [1, 2, 3]\n", tmp)
            cfg = load(path)
            self.assertEqual(cfg["eval"]["seeds"], [1, 2, 3])


class TestValidate(unittest.TestCase):
    def test_valid_config(self):
        cfg = load(os.path.join(ROOT, "config.yaml"))
        self.assertEqual(validate(cfg), [])

    def test_missing_name(self):
        cfg = load(os.path.join(ROOT, "config.yaml"))
        cfg["servers"] = [{"transport": "memory"}]
        self.assertTrue(validate(cfg))

    def test_stdio_needs_command(self):
        cfg = load(os.path.join(ROOT, "config.yaml"))
        cfg["servers"] = [{"name": "x", "transport": "stdio"}]
        self.assertTrue(validate(cfg))

    def test_http_needs_endpoint(self):
        cfg = load(os.path.join(ROOT, "config.yaml"))
        cfg["servers"] = [{"name": "x", "transport": "http"}]
        self.assertTrue(validate(cfg))


class TestAllPresetsLoad(unittest.TestCase):
    """给每个 shipped 资产写一个加载测试。

    没有这个测试的资产，过一版就会腐烂而没人知道。
    """

    def test_all_configs(self):
        files = sorted(f for f in os.listdir(CONFIG_DIR) if f.endswith(".yaml"))
        self.assertGreater(len(files), 10, "configs/ 下应该有 10+ 个预设")
        for name in files:
            with self.subTest(config=name):
                cfg = load(os.path.join(CONFIG_DIR, name))
                problems = validate(cfg)
                self.assertEqual(problems, [], f"{name}: {problems}")


class TestDump(unittest.TestCase):
    def test_roundtrip(self):
        cfg = load(os.path.join(ROOT, "config.yaml"))
        text = dump(cfg)
        self.assertIn("servers:", text)
        self.assertIn("mount:", text)


class tempfile_dir:
    """极简临时目录上下文（避免每个测试都 import tempfile 写 with）。"""

    def __enter__(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        return self._tmp.name

    def __exit__(self, *exc):
        self._tmp.cleanup()
        return False


if __name__ == "__main__":
    unittest.main()
