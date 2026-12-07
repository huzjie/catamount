# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

"""回放：录一段操作序列，重放并比对 digest。

    python examples/16_replay.py

`default_ops()` 返回一套覆盖主要语义的操作（readdir / read / search）。
`Player.play(ops)` 返回 `{played, failures, digest}`。两次 digest 相同
说明"同样输入产生同样输出"——这是可复现的判据。

如果两次 digest 不同，几乎一定是这几类原因之一：
  1. 遍历了 set / dict 的迭代顺序（Python 3.7+ dict 有序，set 没有）
  2. 结果里带了时间戳 / 随机数 / pid
  3. 依赖了文件系统的返回顺序（os.listdir 不保证顺序）
"""
import json
import os
import sys
import tempfile

from catamount.catalog.builder import build_catalog
from catamount.data import fixtures
from catamount.exec.replay import Player, Recorder, default_ops, load_ops
from catamount.namespace.layout import build_paths
from catamount.testkit.server import FixtureServer
from catamount.vfs.mount import Mount


def factory(spec):
    return FixtureServer(fixtures.get(spec.get("fixture", "docs"))).handle


def build() -> Mount:
    cat = build_catalog([{"name": "docs", "transport": "memory", "fixture": "docs"}],
                        handler_factory=factory)
    return Mount(cat, build_paths(cat), config={"mount": {"named": False}})


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    ops = default_ops()
    print(f"操作序列：{len(ops)} 条")
    for op in ops:
        rest = {k: v for k, v in op.items() if k != "op"}
        print(f"  {op['op']:<9} {rest}")
    print()

    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "session.jsonl")

        recorder = Recorder(path)
        for op in ops:
            recorder.record(op["op"], **{k: v for k, v in op.items() if k != "op"})
        saved = recorder.save()
        print(f"录制落盘：{saved}（{os.path.getsize(saved)} B）")

        first = Player(build()).play(ops)
        second = Player(build()).play(ops)
        reloaded = Player(build()).play(load_ops(saved))

        print(f"第一次 digest：{first['digest']}  played={first['played']} "
              f"failures={len(first['failures'])}")
        print(f"第二次 digest：{second['digest']}")
        print(f"从文件重放：  {reloaded['digest']}")
        print()

        same = first["digest"] == second["digest"] == reloaded["digest"]
        if same:
            print("三个 digest 一致 ✔ —— 可复现")
        else:
            print("digest 不一致 ✘ —— 存在无序行为")
            for player, label in ((first, "第一次"), (second, "第二次"),
                                  (reloaded, "重放")):
                if player["failures"]:
                    print(f"  {label} 失败 {len(player['failures'])} 条：")
                    for f in player["failures"][:3]:
                        print(f"    {json.dumps(f, ensure_ascii=False)}")
        return 0 if same else 1


if __name__ == "__main__":
    raise SystemExit(main())
