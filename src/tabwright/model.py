"""Browser-neutral session model.

Session > Window > (Tab | Group > Tab). A window's ``items`` is the ordered tab
strip; a Group holds its contiguous tabs. ``extra`` on every node carries
browser-specific facts that adapters round-trip and the model ignores.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any

GROUP_COLORS = ["grey", "blue", "red", "yellow", "green", "pink", "purple", "cyan", "orange"]


@dataclass
class Tab:
    url: str
    title: str = ""
    pinned: bool = False
    active: bool = False
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class Group:
    title: str = ""
    color: str = "grey"
    collapsed: bool = False
    tabs: list[Tab] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class Window:
    items: list[Tab | Group] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    def tabs(self) -> list[Tab]:
        out: list[Tab] = []
        for it in self.items:
            out.extend(it.tabs if isinstance(it, Group) else [it])
        return out

    def groups(self) -> list[Group]:
        return [it for it in self.items if isinstance(it, Group)]


@dataclass
class Session:
    windows: list[Window] = field(default_factory=list)
    browser: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def tabs(self) -> list[Tab]:
        return [t for w in self.windows for t in w.tabs()]


Node = Session | Window | Group | Tab
KINDS = {Session: "session", Window: "window", Group: "group", Tab: "tab"}


def to_dict(node: Node) -> dict:
    d = asdict(node)
    d["kind"] = KINDS[type(node)]
    if isinstance(node, Window):
        d["items"] = [to_dict(i) for i in node.items]
    elif isinstance(node, Session):
        d["windows"] = [to_dict(w) for w in node.windows]
    return d


def from_dict(d: dict) -> Node:
    d = dict(d)
    kind = d.pop("kind")
    if kind == "tab":
        return Tab(**d)
    if kind == "group":
        return Group(**{**d, "tabs": [from_dict({**t, "kind": "tab"}) for t in d["tabs"]]})
    if kind == "window":
        return Window(**{**d, "items": [from_dict(i) for i in d["items"]]})
    if kind == "session":
        return Session(**{**d, "windows": [from_dict(w) for w in d["windows"]]})
    raise ValueError(f"unknown kind {kind!r}")


def dumps(node: Node) -> str:
    return json.dumps(to_dict(node), indent=2, ensure_ascii=False) + "\n"


def loads(text: str) -> Node:
    return from_dict(json.loads(text))


def find(session: Session, path: str) -> Node:
    """Resolve ``w0``, ``w0/g2`` (second-level item index), ``w0/g2/t1`` or ``w0/t3`` (flat tab index)."""
    parts = path.split("/")
    node: Node = session.windows[int(parts[0][1:])]
    for p in parts[1:]:
        if p[0] == "g" and isinstance(node, Window):
            node = node.items[int(p[1:])]
        elif p[0] == "t" and isinstance(node, Window):
            node = node.tabs()[int(p[1:])]
        elif p[0] == "t" and isinstance(node, Group):
            node = node.tabs[int(p[1:])]
        else:
            raise KeyError(path)
    return node
