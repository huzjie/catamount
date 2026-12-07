# -*- coding: utf-8 -*-

"""挂载点布局：把一台或多台服务器投影成一棵目录树。

布局形状（单服务器 mount 与多服务器 mount 的差别只有一层前缀）：

    <root>/
      search                     # 全 catalog 的检索脚本（可执行）
      tools/                     # 合并视图：所有服务器的工具
        search                   #   名字唯一时保持原名
        docs:search              #   重名时加 `<server>:` 前缀
      resources/                 # 合并视图：URI 编码后的资源
        foo/a/b/c
        foo/a/b                  # 根节点
      skills/
        demo/SKILL.md
      <server>/                  # 命名挂载才有这一层
        tools/
        resources/
        skills/

三条硬规则：
1. **目录只在有内容时出现**。没有 resources 能力的服务器不会在挂载点里
   留一个空 `resources/`——空目录会让 `ls` 看起来像坏了。
2. **同名冲突加前缀，不覆盖、不丢弃**。
3. **服务器名撞顶层保留字（search/tools/resources/skills）时加 `~server-` 前缀**。
"""
from __future__ import annotations

from ..data import constants, reserved
from .codec import contains_escape, encode_component, encode_uri, join, path_bytes


def server_dir(server_name: str, named_mount: bool) -> str:
    """服务器在命名挂载里的顶层目录名（非命名挂载返回空串）。"""
    if not named_mount:
        return ""
    name = encode_component(server_name)
    if server_name in constants.RESERVED_SERVER_NAMES:
        name = "~server-" + server_name
    return name


def collision_prefix(server_name: str, leaf: str, *, taken: bool) -> str:
    """碰撞时给叶子加 `<server>:` 前缀。`taken=False` 时原样返回。"""
    if not taken:
        return leaf
    return f"{server_name}{reserved.COLLISION_SEP}{leaf}"


def root_entries(named_mount: bool, server_names: list[str]) -> list[str]:
    """挂载根下的目录条目（不含 search 脚本，它由 VFS 虚拟提供）。"""
    out = []
    if not named_mount:
        return out
    for name in server_names:
        entry = server_dir(name, named_mount)
        if entry and entry not in out:
            out.append(entry)
    return sorted(out)


class Namespace:
    """catalog 节点 → POSIX 路径的双向映射。

    `add_*` 会同时写正反两张表；`lookup` 走正表，`path_of` 走反表。
    两张表都必须在 catalog 构建完成后**冻结**（`freeze()`），
    冻结后再加节点会抛异常——这条限制换来的是"挂载期间路径永不漂移"。
    """

    def __init__(self, named_mount: bool = False):
        self.named_mount = named_mount
        self.dirs: dict[str, dict] = {}
        self.files: dict[str, dict] = {}
        self.by_node: dict[str, str] = {}
        self._frozen = False
        self._taken_leaves: set[str] = set()

    # -- 写 --------------------------------------------------------------
    def add_dir(self, path: str, node: dict) -> str:
        path = join(path)
        self._guard(path)
        self.dirs[path] = node
        self.by_node[node["id"]] = path
        return path

    def add_file(self, path: str, node: dict) -> str:
        path = join(path)
        self._guard(path)
        if path in self.files:
            # 同名文件不该出现：上层必须已经用 collision_prefix 消解过。
            # 真撞了就抛，别静默覆盖——静默覆盖会让"根节点 ~value"这类
            # 特殊规则失效而毫无提示。
            raise ValueError(f"namespace collision at {path!r}")
        self.files[path] = node
        self.by_node[node["id"]] = path
        return path

    def _guard(self, path: str) -> None:
        if self._frozen:
            raise RuntimeError("namespace is frozen; remount to pick up new names")
        if not path:
            raise ValueError("empty path")
        if contains_escape(path):
            raise ValueError(f"path escapes mount root: {path!r}")
        if path_bytes(path) > reserved.MAX_PATH_BYTES:
            raise ValueError(f"path too long ({path_bytes(path)}B)")

    # -- 读 --------------------------------------------------------------
    def lookup(self, path: str) -> dict | None:
        p = join(path)
        if p in self.dirs:
            return self.dirs[p]
        return self.files.get(p)

    def path_of(self, node_id: str) -> str:
        return self.by_node.get(node_id, "")

    def children(self, dir_path: str) -> list[str]:
        base = join(dir_path)
        prefix = base + "/" if base else ""
        names: set[str] = set()
        for table in (self.dirs, self.files):
            for p in table:
                if p.startswith(prefix):
                    rest = p[len(prefix):]
                    if rest and "/" not in rest:
                        names.add(rest)
        if not base and self.named_mount:
            names.add("search")
        return sorted(names)

    def is_dir(self, path: str) -> bool:
        p = join(path)
        if p == "":
            return True
        if p in self.dirs:
            return True
        prefix = p + "/"
        return any(k.startswith(prefix) for k in self.files) or any(
            k.startswith(prefix) for k in self.dirs
        )

    def is_file(self, path: str) -> bool:
        return join(path) in self.files

    def freeze(self) -> "Namespace":
        self._frozen = True
        return self

    def stats(self) -> dict:
        return {
            "dirs": len(self.dirs),
            "files": len(self.files),
            "nodes": len(self.by_node),
            "frozen": self._frozen,
            "named_mount": self.named_mount,
        }

    def walk(self):
        """按路径字典序逐条产出 (path, kind, node)。"""
        merged = [(p, "dir", n) for p, n in self.dirs.items()]
        merged += [(p, "file", n) for p, n in self.files.items()]
        for item in sorted(merged, key=lambda t: (t[0], t[1])):
            yield item


def build_paths(catalog, *, named_mount: bool = False) -> Namespace:
    """把 Catalog 投影成 Namespace。

    步骤（顺序不能换）：
      1. 先收集所有 tools 叶子名，统计重名情况；
      2. 再收集所有 resources 的相对路径，处理"既是资源又是父"的 `~value`；
      3. skills 按目录名冲突加前缀；
      4. 最后补父目录节点并冻结。
    """
    ns = Namespace(named_mount=named_mount)
    servers = catalog.servers()

    # --- 1. tools 重名统计 ------------------------------------------------
    tool_leaves: dict[str, int] = {}
    for srv in servers:
        for tool in catalog.tools_of(srv):
            tool_leaves[tool.name] = tool_leaves.get(tool.name, 0) + 1

    # --- 2. resources -----------------------------------------------------
    res_bases: set[str] = set()
    res_files: list[tuple[str, dict]] = []
    for srv in servers:
        prefix = server_dir(srv, named_mount)
        for res in catalog.resources_of(srv):
            comps = encode_uri(res.uri)
            rel = join(*comps)
            res_bases.add(join(prefix, "resources", rel))
            res_files.append((join(prefix, "resources", rel), res))
            # 模板实例：`records://team/{id}` 没有具体值时不投影成文件，
            # 但保留一个目录，让人知道"这里可以实例化"。
            for tpl in catalog.templates_of(srv):
                if rel.startswith(join(*encode_uri(tpl["uriTemplate"])[:2])):
                    pass

    base_set = set(res_bases)
    for path, res in res_files:
        target = path
        if any(b.startswith(path + "/") for b in base_set):
            target = join(path, "~value")
        ns.add_file(target, {"id": res.id, "kind": "resource", "ref": res})

    # --- 3. tools 文件 ----------------------------------------------------
    for srv in servers:
        prefix = server_dir(srv, named_mount)
        for tool in catalog.tools_of(srv):
            leaf = collision_prefix(srv, tool.name, taken=tool_leaves[tool.name] > 1)
            ns.add_file(join(prefix, "tools", leaf),
                        {"id": tool.id, "kind": "tool", "ref": tool})

    # --- 4. skills --------------------------------------------------------
    skill_names: dict[str, int] = {}
    for srv in servers:
        for skill in catalog.skills_of(srv):
            skill_names[skill["name"]] = skill_names.get(skill["name"], 0) + 1
    for srv in servers:
        prefix = server_dir(srv, named_mount)
        for skill in catalog.skills_of(srv):
            taken = skill_names[skill["name"]] > 1
            leaf = collision_prefix(srv, skill["name"], taken=taken)
            for rel_path, body in skill["files"].items():
                res_id = f"{skill['id']}::{rel_path}"
                ns.add_file(join(prefix, "skills", leaf, rel_path), {
                    "id": res_id,
                    "kind": "skill_file",
                    "ref": {"skill": skill, "path": rel_path, "body": body},
                })
            # resources/skill/<name>/... 是硬链接视图，指向同一 inode
            for rel_path in skill["files"]:
                res_id = f"{skill['id']}::{rel_path}"
                if res_id in ns.by_node:
                    alias = join(prefix, "resources/skill", leaf, rel_path)
                    if alias not in ns.files:
                        ns.files[alias] = ns.files[ns.by_node[res_id]]

    # --- 5. 补父目录 ------------------------------------------------------
    for path in list(ns.files):
        parts = path.split("/")
        for i in range(1, len(parts)):
            parent = "/".join(parts[:i])
            if parent and parent not in ns.dirs:
                ns.dirs[parent] = {"id": "dir::" + parent, "kind": "dir", "ref": {}}

    ns.freeze()
    return ns


__all__ = [
    "Namespace",
    "build_paths",
    "collision_prefix",
    "root_entries",
    "server_dir",
]
