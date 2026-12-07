# -*- coding: utf-8 -*-

"""命名空间：可逆、不逃逸、冲突消解。"""
from __future__ import annotations

import unittest

from catamount.namespace.codec import (
    decode_component,
    encode_component,
    encode_uri,
    normalize_for_lookup,
)

URIS = [
    "file:///a/b.txt",
    "file:///a/../b.txt",
    "file:///a//b.txt",
    "file:///",
    "foo:bar",
    "urn:isbn:9780134685991",
    "file:///very/" + "deep/" * 12 + "leaf.md",
    "file:///" + "n" * 200 + ".txt",
    "skill://demo/SKILL.md",
    "file:///a/b~empty",
]


class TestCodec(unittest.TestCase):
    def test_never_escapes(self):
        """编码后不能出现 . 或 .. 段。这是硬判据。"""
        for uri in URIS:
            segs = encode_uri(uri)
            for seg in segs:
                self.assertNotIn(seg, (".", ".."), f"{uri} -> {segs}")

    def test_seg_roundtrip(self):
        for raw in ("..", ".", "", "a", "a b", "~empty", "%2E%2E", "日本語"):
            enc = encode_component(raw)
            self.assertEqual(decode_component(enc), raw, f"{raw!r} -> {enc!r}")

    def test_dotdot_encoded(self):
        segs = encode_uri("file:///a/../b.txt")
        self.assertIn("%2E%2E", segs)
        self.assertNotIn("..", segs)

    def test_empty_seg_marked(self):
        segs = encode_uri("file:///a//b.txt")
        self.assertIn("~empty", segs)

    def test_opaque_has_digest(self):
        segs = encode_uri("foo:bar")
        self.assertIn("~opaque", segs)
        joined = "".join(segs)
        self.assertIn("sha256", joined)

    def test_tilde_escaped(self):
        """用户数据里的 ~ 必须转义，否则会与 ~empty 等标记混。"""
        segs = encode_uri("file:///a/b~empty")
        self.assertNotIn("~empty", segs[3:], "裸 ~empty 不应出现在数据段")

    def test_deterministic(self):
        for uri in URIS:
            self.assertEqual(encode_uri(uri), encode_uri(uri))


class TestLookup(unittest.TestCase):
    def test_strips_dot(self):
        self.assertEqual(normalize_for_lookup("/a/./b/"), "a/b")

    def test_dotdot_not_resolved(self):
        """.. 不 resolve，编码成 %2E%2E 让上层报错。"""
        out = normalize_for_lookup("a/../b")
        self.assertIn("%2E%2E", out)


if __name__ == "__main__":
    unittest.main()
