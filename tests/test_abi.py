# -*- coding: utf-8 -*-

"""ABI：帧往返、ioctl 编码、EOF、边界。"""
from __future__ import annotations

import unittest

from catamount.abi.frame import decode_frames, encode_frame, read_all, seal_append, split_frames
from catamount.abi.ioctl import (
    decode_ioctl_number,
    encode_ioctl_number,
    ioctl_numbers,
)
from catamount.data import constants as C


class TestFrame(unittest.TestCase):
    def test_frame_size(self):
        self.assertEqual(len(encode_frame(b"abc")), C.FRAME_BYTES)

    def test_roundtrip_all_lengths(self):
        for n in (0, 1, 2, 100, 4091, 4092, 4093, 8192, 20000):
            payload = bytes((i * 11) % 256 for i in range(n))
            back, _frames = read_all(split_frames(payload))
            self.assertEqual(back, payload, f"{n} B 往返失败")

    def test_trailing_zeros_preserved(self):
        """这是修过的真 bug：尾部 \\x00 曾被当成 padding 丢掉。"""
        for payload in (b"\x00", b"abc\x00", b"a\x00b\x00\x00", bytes(100)):
            back, _ = read_all(split_frames(payload))
            self.assertEqual(back, payload, f"{payload!r} 往返失败")

    def test_eof_frame_all_zero(self):
        frames = decode_frames(b"\x00" * C.FRAME_BYTES)
        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].kind, "eof")

    def test_eof_stops_decode(self):
        blob = encode_frame(b"data") + b"\x00" * C.FRAME_BYTES + encode_frame(b"ignored")
        frames = decode_frames(blob)
        self.assertEqual(frames[-1].kind, "eof")
        self.assertNotIn(b"ignored", b"".join(f.payload for f in frames))

    def test_split_appends_eof(self):
        blob = split_frames(b"x" * 100)
        self.assertEqual(len(blob) % C.FRAME_BYTES, 0)
        self.assertEqual(blob[-C.FRAME_BYTES:], b"\x00" * C.FRAME_BYTES)

    def test_seal_append_limit(self):
        seal_append(b"x" * C.FRAME_PAYLOAD)
        with self.assertRaises(ValueError):
            seal_append(b"x" * (C.FRAME_PAYLOAD + 1))

    def test_bad_blob_length(self):
        with self.assertRaises(ValueError):
            decode_frames(b"x" * 100)


class TestIoctl(unittest.TestCase):
    def test_append_number(self):
        self.assertEqual(encode_ioctl_number("W", 4096, 0x4D, 0x70), 0x50004D70)

    def test_next_number(self):
        self.assertEqual(encode_ioctl_number("R", 4096, 0x4D, 0x72), 0x90004D72)

    def test_run_number(self):
        self.assertEqual(encode_ioctl_number("", 0, 0x4D, 0x71), 0x00004D71)

    def test_direction_values(self):
        """取值 1 = WRITE（bit30），2 = READ（bit31）。"""
        write = encode_ioctl_number("W", 0, 0x4D, 0)
        read = encode_ioctl_number("R", 0, 0x4D, 0)
        self.assertEqual(write >> 30, 1)
        self.assertEqual(read >> 30, 2)

    def test_roundtrip_all_fields(self):
        for direction in ("", "W", "R", "WR"):
            for size in (0, 1, 4096, 0x3FFF):
                for nr in (0, 1, 0x70, 0xFF):
                    num = encode_ioctl_number(direction, size, 0x4D, nr)
                    dec = decode_ioctl_number(num)
                    self.assertEqual(dec["size"], size)
                    self.assertEqual(dec["nr"], nr)
                    self.assertEqual(dec["magic_value"], 0x4D)

    def test_size_overflow_rejected(self):
        """size 是 14 位，16384 会踩进方向段，必须拒绝。"""
        with self.assertRaises(Exception):
            encode_ioctl_number("W", 0x4000, 0x4D, 0x70)

    def test_nr_overflow_rejected(self):
        with self.assertRaises(Exception):
            encode_ioctl_number("W", 4096, 0x4D, 256)

    def test_numbers_are_32bit(self):
        for value in ioctl_numbers().values():
            self.assertLess(value, 1 << 32)


if __name__ == "__main__":
    unittest.main()
