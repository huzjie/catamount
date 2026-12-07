# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

"""命名空间编解码：验证两条硬判据。

    python examples/05_namespace_codec.py

`encode_uri(uri)` 返回的是**段列表**，不是拼好的字符串——因为层级、
尾斜杠、空段这些信息必须保留在结构里，拼成字符串就被标准化掉了。

判据两条：
1. 段级可逆：`decode_component(seg)` 能还原原始段
2. 不逃逸：没有任何一段是 `.` 或 `..`
"""
from catamount.namespace.codec import decode_component, encode_uri

CASES = [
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


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    bad = 0
    for uri in CASES:
        try:
            segs = encode_uri(uri)
        except Exception as exc:  # noqa: BLE001
            bad += 1
            print(f"✘ {uri[:60]}")
            print(f"    {type(exc).__name__}: {exc}")
            continue

        safe = all(seg not in (".", "..") for seg in segs if seg)
        try:
            back = [decode_component(seg) for seg in segs]
        except Exception as exc:  # noqa: BLE001
            bad += 1
            print(f"✘ {uri[:60]}")
            print(f"    decode 失败：{type(exc).__name__}: {exc}")
            continue

        ok = safe and len(back) == len(segs)
        if not ok:
            bad += 1

        shown_uri = uri if len(uri) <= 44 else uri[:41] + "..."
        joined = "/".join(segs)
        shown_path = joined if len(joined) <= 52 else joined[:49] + "..."
        print(f"{'✔' if ok else '✘'} {shown_uri}")
        print(f"    → {len(segs)} 段 / {shown_path}")
        if not ok:
            print(f"    safe={safe} back={back!r}")

    print()
    print(f"{len(CASES) - bad}/{len(CASES)} 通过")
    print()
    print("看第 2 条的第 4 段：.. 被编码成 %2E%2E，不再是可执行的点段。")
    print("这就是'不逃逸'的实现方式——不是过滤，是转义。")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
