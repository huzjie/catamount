# -*- coding: utf-8 -*-

"""评测套件：每个任务只依赖公开行为，不读私有字段。

为什么区分 `smoke` 与 `core`？
smoke 是"5 秒内能跑完、提交前必跑"的一档；
core 会做宽目录（200 资源）与碰撞消解，慢一些但覆盖真问题。
"""
from __future__ import annotations

import time

from ..catalog.builder import build_catalog
from ..config import load
from ..namespace.layout import build_paths
from ..testkit.server import FixtureServer
from ..vfs.mount import Mount


def _factory(spec):
    from ..data import fixtures

    fixed = {"docs": "docs", "local": "local", "kb": "kb", "nasty": "nasty"}
    key = spec.get("fixture", "docs")
    return FixtureServer(fixtures.get(fixed.get(key, "docs") if key not in fixtures.REGISTRY
                                      else key)).handle


def _mount(specs: list[dict], *, named: bool = False):
    cat = build_catalog(specs, handler_factory=_factory)
    ns = build_paths(cat, named_mount=named)
    return Mount(cat, ns, config={"mount": {"named": named}})


def task_root_shape() -> tuple[bool, str]:
    m = _mount([{"name": "docs", "transport": "memory", "fixture": "docs"}])
    names = [n.rstrip("/") for n in m.ls("") if n not in (".", "..")]
    ok = names == sorted(["tools", "resources", "skills"])
    return ok, f"根目录 = {names}"


def task_no_empty_dirs() -> tuple[bool, str]:
    m = _mount([{"name": "kb", "transport": "memory", "fixture": "kb"}])
    names = [n for n in m.ls("") if n not in (".", "..")]
    ok = "tools" not in [n.rstrip("/") for n in names]
    return ok, f"只有 resources 的服务器不出现 tools/（实际 {names}）"


def task_parent_value() -> tuple[bool, str]:
    m = _mount([{"name": "docs", "transport": "memory", "fixture": "docs"}])
    child = m.read_text("resources/foo/a/b/c")
    parent = m.read_text("resources/foo/a/b/~value")
    ok = child == "deep node" and parent == "parent node"
    return ok, f"child={child!r} parent={parent!r}"


def task_skill_hardlink() -> tuple[bool, str]:
    m = _mount([{"name": "docs", "transport": "memory", "fixture": "docs"}])
    a = m.getattr("skills/demo/SKILL.md").ino
    b = m.getattr("resources/skill/demo/SKILL.md").ino
    return a == b, f"skills/demo/SKILL.md ino={a}, resources/skill/... ino={b}"


def task_collision() -> tuple[bool, str]:
    """跨服务器同名工具 → 两侧都加 `<server>:` 前缀；唯一名保持原样。

    这个用例曾经是假绿的：原来只挂 docs + local，断言 `docs:search` 存在，
    但 docs fixture 里的工具叫 `search_docs`，压根没有 `search` ——
    断言从第一天起就不可能成立，却因为 `ok` 里还并列了 `search_docs`
    而被误读成"部分通过"。真正要验的是"两个服务器都有 search 时会怎样"，
    所以这里用 deepcopy 真的造出两份同名工具，而不是靠 fixture 碰巧撞上。
    """
    import copy as _copy

    from ..data import fixtures as _fx

    a = _copy.deepcopy(_fx.DEMO_SERVER)
    a["name"] = "alpha"
    a["tools"] = list(a["tools"]) + [{
        "name": "search", "description": "alpha 侧搜索",
        "inputSchema": {"type": "object", "properties": {}},
    }]
    a["toolBehavior"] = dict(a.get("toolBehavior") or {}, search={"kind": "text"})
    b = _copy.deepcopy(_fx.COLLIDING_SERVER)
    b["name"] = "beta"

    def factory(spec):
        return FixtureServer(a if spec.get("name") == "alpha" else b).handle

    cat = build_catalog(
        [{"name": "alpha", "transport": "memory", "fixture": "alpha"},
         {"name": "beta", "transport": "memory", "fixture": "beta"}],
        handler_factory=factory,
    )
    ns = build_paths(cat)
    m = Mount(cat, ns, config={"mount": {"named": False}})
    names = [n.rstrip("/") for n in m.ls("tools") if n not in (".", "..")]

    # 撞名的两侧都必须带前缀，且不能有一个裸 `search` 幸存下来
    # （裸 search 意味着后挂的服务器静默覆盖了先挂的）。
    both_prefixed = "alpha:search" in names and "beta:search" in names
    no_bare = "search" not in names
    unique_intact = "fetch_page" in names and "list_api_endpoints" in names
    ok = both_prefixed and no_bare and unique_intact
    detail = (f"tools = {names}"
              if ok else
              f"tools = {names}（both_prefixed={both_prefixed} "
              f"no_bare={no_bare} unique_intact={unique_intact}）")
    return ok, detail


def task_nasty_names() -> tuple[bool, str]:
    m = _mount([{"name": "nasty", "transport": "memory", "fixture": "nasty"}])
    files = sorted(p for p, k, _ in m.ns.walk() if k == "file")
    escaped = [p for p in files if any(seg in (".", "..") for seg in p.split("/"))]
    ok = not escaped and any("~empty" in p for p in files) and any("%2E%2E" in p for p in files)
    return ok, f"{len(files)} 个文件，无越界段，含 ~empty 与 %2E%2E"


def task_readonly() -> tuple[bool, str]:
    m = _mount([{"name": "docs", "transport": "memory", "fixture": "docs"}])
    blocked = 0
    for method, args in [
        ("write", ("tools/x", b"1")),
        ("unlink", ("tools/x",)),
        ("mkdir", ("newdir",)),
        ("chmod", ("tools/x", 0o777)),
    ]:
        try:
            getattr(m, method)(*args)
        except Exception:  # noqa: BLE001 - 这里就是在断言"一定抛"
            blocked += 1
    return blocked == 4, f"{blocked}/4 个写操作被拒绝"


def task_exec_output() -> tuple[bool, str]:
    from ..exec.executor import Executor

    specs = [{"name": "docs", "transport": "memory", "fixture": "docs"}]
    m = _mount(specs)
    m.executor = Executor(specs, handler_factory=_factory)
    text = m.exec_tool("tools/search_docs", ["--query", "abc", "--limit", "2"])
    structured = m.exec_tool("tools/list_api_endpoints", [])
    err = m.exec_tool("tools/fetch_page", ["--path", "/404"])
    ok = (text["code"] == 3 and structured["code"] == 1 and err["code"] == 2)
    return ok, f"text={text['code']} structured={structured['code']} error={err['code']}"


def task_wide_catalog() -> tuple[bool, str]:
    from ..bench.cases import EXTRA_FIXTURES

    cat = build_catalog([{"name": "wide", "transport": "memory", "fixture": "__wide_200"}],
                        handler_factory=lambda spec: FixtureServer(
                            EXTRA_FIXTURES["__wide_200"]).handle)
    ns = build_paths(cat, named_mount=False)
    files = len(ns.files)
    return files >= 200, f"200 资源 → {files} 个文件、{len(ns.dirs)} 个目录"


def task_abi_frame() -> tuple[bool, str]:
    from ..abi.simulator import simulate

    rep = simulate(rounds=50)
    return (rep["all_roundtrip_ok"], f"9 档长度全通过，最大单帧净荷 "
                                     f"{rep['max_single_frame']}")


TASKS = {
    "root_shape": task_root_shape,
    "no_empty_dirs": task_no_empty_dirs,
    "parent_value": task_parent_value,
    "skill_hardlink": task_skill_hardlink,
    "collision": task_collision,
    "nasty_names": task_nasty_names,
    "readonly": task_readonly,
    "exec_output": task_exec_output,
    "wide_catalog": task_wide_catalog,
    "abi_frame": task_abi_frame,
}

SUITES = {
    "smoke": ["root_shape", "parent_value", "skill_hardlink", "readonly", "abi_frame"],
    "core": list(TASKS),
    "naming": ["parent_value", "collision", "nasty_names", "skill_hardlink"],
    "runtime": ["exec_output", "readonly", "root_shape"],
}


def run_eval(config_path: str = "config.yaml", *, suite: str = "smoke",
             seeds: list[int] | None = None) -> dict:
    names = SUITES.get(suite, SUITES["smoke"])
    started = time.monotonic()
    tasks = []
    for name in names:
        fn = TASKS.get(name)
        if fn is None:
            tasks.append({"name": name, "ok": False, "detail": "no such task"})
            continue
        try:
            ok, detail = fn()
        except Exception as exc:  # noqa: BLE001 - 评测要报出异常而不是崩掉
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        tasks.append({"name": name, "ok": bool(ok), "detail": detail})
    return {
        "suite": suite,
        "seeds": seeds or [1],
        "tasks": tasks,
        "passed": sum(1 for t in tasks if t["ok"]),
        "total": len(tasks),
        "elapsed_ms": round((time.monotonic() - started) * 1000.0, 2),
    }


__all__ = ["TASKS", "SUITES", "run_eval"]
