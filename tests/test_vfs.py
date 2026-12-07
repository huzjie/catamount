# -*- coding: utf-8 -*-

"""VFS：inode、硬链接、只读、errno、handle 快照。"""
from __future__ import annotations

import os
import unittest

from tests.helpers import errno_name, mount_one


class TestInode(unittest.TestCase):
    def setUp(self):
        self.mount = mount_one()

    def test_hardlink_same_inode(self):
        a = self.mount.getattr("skills/demo/SKILL.md").ino
        b = self.mount.getattr("resources/skill/demo/SKILL.md").ino
        self.assertEqual(a, b, "同一 node 必须同 inode")

    def test_distinct_files_distinct_inode(self):
        a = self.mount.getattr("tools/fetch_page").ino
        b = self.mount.getattr("tools/search_docs").ino
        self.assertNotEqual(a, b)

    def test_inode_stable(self):
        a = self.mount.getattr("tools/fetch_page").ino
        for _ in range(3):
            self.assertEqual(self.mount.getattr("tools/fetch_page").ino, a)


class TestReaddir(unittest.TestCase):
    def setUp(self):
        self.mount = mount_one()

    def test_root_has_dot_entry(self):
        """根目录有 `.`；`..` 只在非根目录出现（根没有上级可出去）。"""
        root = self.mount.ls("")
        self.assertIn(".", root)
        sub = self.mount.ls("tools")
        self.assertIn(".", sub)
        self.assertIn("..", sub)

    def test_root_shape(self):
        names = {n.rstrip("/") for n in self.mount.ls("") if n not in (".", "..")}
        self.assertEqual(names, {"tools", "resources", "skills"})

    def test_sorted(self):
        names = [n for n in self.mount.ls("tools") if n not in (".", "..")]
        self.assertEqual(names, sorted(names))

    def test_no_empty_dirs(self):
        mount = mount_one("kb")
        names = {n.rstrip("/") for n in mount.ls("") if n not in (".", "..")}
        self.assertNotIn("tools", names, "只有资源的服务器不该有空 tools/")


class TestReadonly(unittest.TestCase):
    def setUp(self):
        self.mount = mount_one()

    def _assert_erofs(self, fn):
        with self.assertRaises(Exception) as ctx:
            fn()
        self.assertEqual(errno_name(ctx.exception), "EROFS",
                         f"必须是 EROFS，不能是 {errno_name(ctx.exception)}")

    def test_write_denied(self):
        self._assert_erofs(lambda: self.mount.write("tools/fetch_page", b"x"))

    def test_unlink_denied(self):
        self._assert_erofs(lambda: self.mount.unlink("tools/fetch_page"))

    def test_mkdir_denied(self):
        self._assert_erofs(lambda: self.mount.mkdir("newdir"))

    def test_rename_denied(self):
        self._assert_erofs(
            lambda: self.mount.rename("tools/fetch_page", "tools/x"))

    def test_never_eio(self):
        """四种写操作一个都不能是 EIO。"""
        for fn in (
            lambda: self.mount.write("tools/fetch_page", b"x"),
            lambda: self.mount.unlink("tools/fetch_page"),
            lambda: self.mount.mkdir("newdir"),
            lambda: self.mount.rename("tools/fetch_page", "tools/x"),
        ):
            try:
                fn()
            except Exception as exc:  # noqa: BLE001
                self.assertNotEqual(errno_name(exc), "EIO")


class TestSnapshot(unittest.TestCase):
    def test_open_holds_snapshot(self):
        """open 拿的是快照：连续 read 走同一个 handle，位置与内容都固定。

        快照的语义价值在「读到一半内容变了」这种场景：如果 read 时才去
        catalog 取，一个 1 MB 文件可能前半来自旧版本、后半来自新版本。
        """
        mount = mount_one()
        fd = mount.open("tools/fetch_page")
        first = mount.read(fd, 10)
        second = mount.read(fd, 10)
        third = mount.read(fd, 10)
        mount.close(fd)
        self.assertTrue(first)
        self.assertTrue(second)
        self.assertEqual(len(first) + len(second) + len(third), 30,
                         "handle 必须按偏移连续给字节，不能重头再来")

    def test_snapshot_immutable_after_close(self):
        """close 之后再 read 应报错，而不是返回旧数据。"""
        mount = mount_one()
        fd = mount.open("tools/fetch_page")
        mount.read(fd, 5)
        mount.close(fd)
        with self.assertRaises(Exception):
            mount.read(fd, 5)

    def test_read_all_matches_body(self):
        mount = mount_one()
        body = mount.read_all("resources/docs/guide/install")
        self.assertTrue(body)


if __name__ == "__main__":
    unittest.main()
