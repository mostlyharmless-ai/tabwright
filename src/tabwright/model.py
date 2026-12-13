"""Browser-neutral session model.

Session > Window > (Tab | Group > Tab). A window's ``items`` is the ordered tab
strip; a Group holds its contiguous tabs. ``extra`` on every node carries
browser-specific facts that adapters round-trip and the model ignores.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any

# The shape of the JSON documents tabwright writes. Raise it when that shape changes in a way an
# existing reader could misread, and say what changed in docs/PLAN.md.
SCHEMA_VERSION = 1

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


WINDOW_STATES = ["normal", "maximized", "minimized", "fullscreen"]


@dataclass
class Window:
    items: list[Tab | Group] = field(default_factory=list)
    # {"x", "y", "width", "height", "state"}: virtual-desktop pixels; None means "browser default".
    # Wayland compositors ignore x/y; size and state still apply.
    geometry: dict[str, Any] | None = None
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
    elif isinstance(node, Group):
        d["tabs"] = [to_dict(t) for t in node.tabs]
    elif isinstance(node, Session):
        d["windows"] = [to_dict(w) for w in node.windows]
    return d


# The JSON type each field must have (the schema's, below). Checked on every read, so a hand-edited
# file with, say, a numeric title is reported as malformed instead of failing later in a reader.
FIELD_TYPES = {
    "tab": {"url": str, "title": str, "pinned": bool, "active": bool, "extra": dict},
    "group": {"title": str, "color": str, "collapsed": bool, "tabs": list, "extra": dict},
    "window": {"items": list, "geometry": (dict, type(None)), "extra": dict},
    "session": {"windows": list, "browser": str, "extra": dict},
}


def from_dict(d: dict) -> Node:
    """Build a node from its JSON form. Raises ValueError naming what is wrong.

    Files written before group tabs carried a ``kind`` still load: a group's tabs, and any
    node with a ``url`` and no ``kind``, are tabs."""
    if not isinstance(d, dict):
        raise ValueError(f"expected an object, got {type(d).__name__}")  # noqa: TRY004 - one error type for a bad file
    d = dict(d)
    version = d.pop("schema_version", None)  # on the top-level document; tolerated anywhere
    if isinstance(version, int) and version > SCHEMA_VERSION:
        raise ValueError(
            f"written by a newer tabwright (schema_version {version}; this one reads up to {SCHEMA_VERSION})"
        )
    kind = d.pop("kind", "tab" if "url" in d else None)
    if not isinstance(kind, (str, type(None))):
        raise ValueError(f"kind must be text, not {type(kind).__name__}")  # noqa: TRY004 - one error type for a bad file
    for key, want in FIELD_TYPES.get(kind, {}).items():
        if key in d and not isinstance(d[key], want):
            raise ValueError(f"a {kind}'s {key} has the wrong type ({type(d[key]).__name__})")
    try:
        if kind == "tab":
            return Tab(**d)
        if kind == "group":
            return Group(**{**d, "tabs": [from_dict({**t, "kind": "tab"}) for t in d["tabs"]]})
        if kind == "window":
            return Window(**{**d, "items": [from_dict(i) for i in d["items"]]})
        if kind == "session":
            return Session(**{**d, "windows": [from_dict(w) for w in d["windows"]]})
    except KeyError as e:
        raise ValueError(f"a {kind} needs {e.args[0]!r}") from None
    except TypeError as e:  # an unknown or missing field
        raise ValueError(f"bad {kind}: {e}") from None
    raise ValueError(f"unknown kind {kind!r}" if kind else f"a node without a kind: {sorted(d)}")


def dumps(node: Node) -> str:
    """A JSON document: the node, with the schema version on its top-level object."""
    return (
        json.dumps({"schema_version": SCHEMA_VERSION, **to_dict(node)}, indent=2, ensure_ascii=False) + "\n"
    )


def loads(text: str) -> Node:
    return from_dict(json.loads(text))


# Nodes are dataclasses, so two tabs with the same URL, title and flags are equal. Finding,
# indexing or removing one by value can pick its twin; these match the very object instead.
def index_of(seq: list, node: Node) -> int:
    for i, x in enumerate(seq):
        if x is node:
            return i
    raise ValueError("node not in list")


def contains(seq: list, node: Node) -> bool:
    return any(x is node for x in seq)


def remove(seq: list, node: Node) -> None:
    del seq[index_of(seq, node)]


def walk(session: Session):
    """Every window, group and tab with its canonical path, in tab-strip order."""
    for wi, w in enumerate(session.windows):
        yield f"w{wi}", w
        flat = 0
        for ii, it in enumerate(w.items):
            if isinstance(it, Group):
                yield f"w{wi}/g{ii}", it
                for ti, t in enumerate(it.tabs):
                    yield f"w{wi}/g{ii}/t{ti}", t
                flat += len(it.tabs)
            else:
                yield f"w{wi}/t{flat}", it
                flat += 1


def describe(path: str, node: Node) -> str:
    if isinstance(node, Group):
        return f"{path} [{node.title}] ({len(node.tabs)} tabs)"
    if isinstance(node, Tab):
        return f"{path} {node.title[:60]} | {node.url[:90]}"
    return path


def _index(session: Session, path: str) -> Node:
    try:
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
    except (IndexError, ValueError):
        raise KeyError(path) from None
    return node


def _within(scope: Node) -> set[int]:
    """Identities of the groups and tabs inside ``scope`` (dataclass equality is by value)."""
    if isinstance(scope, Session):
        return {id(n) for w in scope.windows for n in [*w.items, *w.tabs()]}
    if isinstance(scope, Window):
        return {id(n) for n in [*scope.items, *scope.tabs()]}
    return {id(t) for t in scope.tabs} if isinstance(scope, Group) else set()


class NoMatch(SystemExit):
    """A selector matched nothing (as opposed to several nodes)."""


def _one(session: Session, scope: Node, kind: type, match, what: str) -> Node:
    """The single node of ``kind`` inside ``scope`` that matches; anything else is refused with
    the candidates listed, so the caller can pick one by path. Never the first match."""
    inside = _within(scope)
    hits = [(p, n) for p, n in walk(session) if isinstance(n, kind) and id(n) in inside and match(n)]
    if len(hits) == 1:
        return hits[0][1]
    if not hits:
        raise NoMatch(f"{what}: no match")
    shown = "\n".join("  " + describe(p, n) for p, n in hits[:20])
    more = f"\n  ... and {len(hits) - 20} more" if len(hits) > 20 else ""
    raise SystemExit(f"{what}: {len(hits)} matches; name one by its path:\n{shown}{more}")


_GROUP, _TAB = re.compile(r"(?:^|/)group:"), re.compile(r"(?:^|/)tab:")


def find(session: Session, path: str) -> Node:
    """Resolve a node path: ``w0``, ``w0/g2`` (item index), ``w0/g2/t1`` or ``w0/t3`` (flat tab
    index); or a selector: ``group:TITLE`` (exact title, case-insensitive) and ``tab:TEXT``
    (substring of URL or title, case-insensitive), alone, after a path prefix (``w1/group:TITLE``,
    ``w0/g2/tab:TEXT``) or together (``group:TITLE/tab:TEXT``). ``tab:TEXT`` runs to the end of
    the path, so TEXT may contain slashes. A selector must match exactly one node."""
    whole, text = path, None
    if not (_TAB.search(path) or _GROUP.search(path)):
        return _index(session, path)
    if m := _TAB.search(path):
        path, text = path[: m.start()], path[m.end() :].casefold()
    scope: Node = session
    if m := _GROUP.search(path):
        if m.start():
            scope = _index(session, path[: m.start()])
        title, rest = path[m.end() :], None

        def titled(t):
            return lambda g: g.title.casefold() == t.casefold()

        try:
            scope = _one(session, scope, Group, titled(title), f"group:{title}")
        except NoMatch:
            # `group:TITLE/t2`: a tab index after the title, only when no title is spelled that way.
            # Several groups with the full title stay a refusal.
            if not (ix := re.fullmatch(r"(.*)/t(\d+)", title)) or text is not None:
                raise
            scope, rest = _one(session, scope, Group, titled(ix[1]), f"group:{ix[1]}"), int(ix[2])
        if rest is not None:
            if rest >= len(scope.tabs):
                raise KeyError(whole)
            return scope.tabs[rest]
    elif path:
        scope = _index(session, path)
    if text is None:
        return scope
    return _one(
        session, scope, Tab, lambda t: text in t.url.casefold() or text in t.title.casefold(), f"tab:{text}"
    )


SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "tabwright session",
    "description": "Ordered tree: session.windows[] > window.items[] (tab | group) > group.tabs[]. "
    "List order is the tab-strip order and is honoured on every write path. Node paths: w0, w0/g1 "
    "(item index of a group), w0/g1/t0 (tab inside a group), w0/t3 (flat tab index across the window). "
    "Selectors, wherever a path is accepted: group:TITLE (exact title, case-insensitive), tab:TEXT "
    "(substring of URL or title, case-insensitive; runs to the end of the path), optionally after a "
    "path prefix (w1/group:TITLE) or combined (group:TITLE/tab:TEXT). A selector must match exactly "
    "one node; otherwise exit 1 with the candidates and their paths.",
    "$defs": {
        "tab": {
            "type": "object",
            "required": ["kind", "url"],
            "properties": {
                "kind": {"const": "tab"},
                "url": {"type": "string"},
                "title": {"type": "string"},
                "pinned": {"type": "boolean"},
                "active": {"type": "boolean", "description": "the window's selected tab; at most one"},
                "extra": {"type": "object", "description": "adapter-specific; round-tripped, never required"},
            },
        },
        "group": {
            "type": "object",
            "required": ["kind", "tabs"],
            "properties": {
                "kind": {"const": "group"},
                "title": {"type": "string"},
                "color": {"enum": GROUP_COLORS},
                "collapsed": {"type": "boolean"},
                "tabs": {"type": "array", "items": {"$ref": "#/$defs/tab"}},
                "extra": {"type": "object"},
            },
        },
        "window": {
            "type": "object",
            "required": ["kind", "items"],
            "properties": {
                "kind": {"const": "window"},
                "items": {
                    "type": "array",
                    "items": {"oneOf": [{"$ref": "#/$defs/tab"}, {"$ref": "#/$defs/group"}]},
                },
                "geometry": {
                    "type": ["object", "null"],
                    "properties": {
                        "x": {"type": "integer"},
                        "y": {"type": "integer"},
                        "width": {"type": "integer"},
                        "height": {"type": "integer"},
                        "state": {"enum": WINDOW_STATES},
                    },
                },
                "extra": {"type": "object"},
            },
        },
    },
    "type": "object",
    "required": ["kind", "windows"],
    "properties": {
        "schema_version": {
            "type": "integer",
            "description": "shape of this document; absent in files written before versioning",
        },
        "kind": {"const": "session"},
        "browser": {"type": "string"},
        "windows": {"type": "array", "items": {"$ref": "#/$defs/window"}},
        "extra": {"type": "object"},
    },
}
