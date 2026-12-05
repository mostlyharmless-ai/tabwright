"""Chromium SNSS session-file format: read, parse to the model, build from the model, write.

Layout (components/sessions/core/session_service_commands.cc): the file is
``SNSS`` + int32 version, then commands as uint16 size, uint8 id, payload.
Raw-struct commands start with the SessionID; pickle commands start with a
4-byte length header, then the SessionID. SessionIDs are shared between tabs
and windows.
"""

from __future__ import annotations

import collections
import os
import struct

from tabwright.model import GROUP_COLORS, Group, Session, Tab, Window

SET_TAB_WINDOW, SET_TAB_INDEX, UPDATE_NAV, SET_SEL_NAV = 0, 2, 6, 7
SET_SEL_TAB, SET_WINDOW_TYPE, SET_PINNED, SET_BOUNDS = 8, 9, 12, 14
SHOW_STATES = {1: "normal", 2: "minimized", 3: "maximized", 5: "fullscreen"}  # ui::mojom::WindowShowState
TAB_CLOSED, WINDOW_CLOSED, SET_ACTIVE_WINDOW = 16, 17, 20
SET_TAB_GROUP, GROUP_META, MARKER = 25, 27, 255
PICKLE_CMDS = {6, 13, 15, 19, 23, 27, 28, 29, 30, 31, 33, 34}
VERSION = 3

Command = tuple[int, bytes]


def read_commands(path: str) -> tuple[int, list[Command]]:
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"SNSS":
        raise ValueError(f"{path}: not an SNSS file")
    version = struct.unpack("<i", data[4:8])[0]
    off, cmds = 8, []
    while off + 2 <= len(data):
        (size,) = struct.unpack("<H", data[off : off + 2])
        off += 2
        if size == 0 or off + size > len(data):
            break
        cmds.append((data[off], data[off + 1 : off + size]))
        off += size
    return version, cmds


def write_commands(path: str, cmds: list[Command], version: int = VERSION) -> None:
    with open(path, "wb") as f:
        f.write(b"SNSS" + struct.pack("<i", version))
        f.writelines(struct.pack("<H", 1 + len(p)) + bytes([cid]) + p for cid, p in cmds)


class Pickle:
    """Reader for base::Pickle payloads (4-byte length header, fields 4-byte aligned)."""

    def __init__(self, buf: bytes, off: int = 4):
        self.buf, self.off = buf, off

    def i32(self) -> int:
        (v,) = struct.unpack_from("<i", self.buf, self.off)
        self.off += 4
        return v

    def _bytes(self, n: int) -> bytes:
        s = self.buf[self.off : self.off + n]
        self.off = (self.off + n + 3) & ~3
        return s

    def string(self) -> str:
        return self._bytes(self.i32()).decode("utf-8", "replace")

    def string16(self) -> str:
        return self._bytes(2 * self.i32()).decode("utf-16-le", "replace")


class PickleWriter:
    def __init__(self):
        self.parts: list[bytes] = []

    def i32(self, v: int) -> PickleWriter:
        self.parts.append(struct.pack("<i", v))
        return self

    def raw(self, b: bytes) -> PickleWriter:
        self.parts.append(b + b"\0" * (-len(b) % 4))
        return self

    def string(self, s: str) -> PickleWriter:
        b = s.encode("utf-8")
        return self.i32(len(b)).raw(b)

    def string16(self, s: str) -> PickleWriter:
        return self.i32(len(s)).raw(s.encode("utf-16-le"))

    def bytes(self) -> bytes:
        body = b"".join(self.parts)
        return struct.pack("<I", len(body)) + body


def first_id(cid: int, p: bytes) -> int | None:
    off = 4 if cid in PICKLE_CMDS else 0
    return struct.unpack_from("<i", p, off)[0] if len(p) >= off + 4 else None


def _group_meta(p: bytes) -> tuple[str, dict]:
    token = p[4:20].hex()
    pk = Pickle(p, off=20)
    title = pk.string16()
    color = pk.i32()
    collapsed = pk.i32() != 0 if pk.off + 4 <= len(p) else False
    return token, {
        "title": title,
        "color": GROUP_COLORS[color] if 0 <= color < len(GROUP_COLORS) else "grey",
        "collapsed": collapsed,
    }


def parse(cmds: list[Command], browser: str = "") -> Session:
    """Build a Session from a command stream, honouring tab/window closes."""
    tabwin, idx, sel, grp, groups, pinned, seltab, bounds = {}, {}, {}, {}, {}, {}, {}, {}
    navs: dict[int, dict[int, tuple[str, str]]] = collections.defaultdict(dict)
    closed: set[int] = set()
    window_order: list[int] = []
    for cid, p in cmds:
        try:
            if cid == SET_TAB_WINDOW:
                w, t = struct.unpack_from("<ii", p, 0)
                tabwin[t] = w
                if w not in window_order:
                    window_order.append(w)
            elif cid == SET_TAB_INDEX:
                t, i = struct.unpack_from("<ii", p, 0)
                idx[t] = i
            elif cid == UPDATE_NAV:
                pk = Pickle(p)
                t, i = pk.i32(), pk.i32()
                navs[t][i] = (pk.string(), pk.string16())
            elif cid == SET_SEL_NAV:
                t, i = struct.unpack_from("<ii", p, 0)
                sel[t] = i
            elif cid == SET_SEL_TAB:
                w, i = struct.unpack_from("<ii", p, 0)
                seltab[w] = i
            elif cid == SET_PINNED:
                t, pn = struct.unpack_from("<i?", p, 0)
                pinned[t] = pn
            elif cid == SET_BOUNDS:
                w, x, y, wd, ht, st = struct.unpack_from("<iiiiii", p, 0)
                bounds[w] = {
                    "x": x,
                    "y": y,
                    "width": wd,
                    "height": ht,
                    "state": SHOW_STATES.get(st, "normal"),
                }
            elif cid in (TAB_CLOSED, WINDOW_CLOSED):
                closed.add(struct.unpack_from("<i", p, 0)[0])
            elif cid == SET_TAB_GROUP:
                t = struct.unpack_from("<i", p, 0)[0]
                has = len(p) <= 24 or p[24] != 0
                grp[t] = p[8:24].hex() if has else None
            elif cid == GROUP_META:
                tok, meta = _group_meta(p)
                groups[tok] = meta
        except (struct.error, IndexError):
            continue
    per_window: dict[int, list[tuple[int, int]]] = collections.defaultdict(list)
    for t, w in tabwin.items():
        if t in closed or w in closed or not navs.get(t):
            continue
        per_window[w].append((idx.get(t, -1), t))
    session = Session(browser=browser)
    for w in window_order:
        if w not in per_window:
            continue
        win = Window(geometry=bounds.get(w), extra={"session_id": w})
        active_index = seltab.get(w)
        for pos, (_, t) in enumerate(sorted(per_window[w])):
            n = navs[t]
            s = sel.get(t) if sel.get(t) in n else max(n)
            url, title = n[s]
            tab = Tab(
                url=url,
                title=title,
                pinned=pinned.get(t, False),
                active=(pos == active_index),
                extra={"session_id": t},
            )
            tok = grp.get(t)
            if tok is not None and tok in groups:
                last = win.items[-1] if win.items else None
                if not (isinstance(last, Group) and last.extra.get("token") == tok):
                    m = groups[tok]
                    last = Group(
                        title=m["title"], color=m["color"], collapsed=m["collapsed"], extra={"token": tok}
                    )
                    win.items.append(last)
                last.tabs.append(tab)
            else:
                win.items.append(tab)
        session.windows.append(win)
    return session


def build(session: Session) -> list[Command]:
    """Emit a fresh, minimal command stream that restores ``session``.

    SessionIDs are allocated from 1; Chromium remaps them on restore. Navigation
    entries carry an empty page state, so each tab reloads from its URL.
    """
    cmds: list[Command] = []
    next_id = 1

    def alloc() -> int:
        nonlocal next_id
        next_id += 1
        return next_id - 1

    group_tokens: dict[int, bytes] = {}
    for wi, win in enumerate(session.windows):
        w = alloc()
        cmds.append((SET_WINDOW_TYPE, struct.pack("<ii", w, 0)))
        g = win.geometry or {}
        st = {v: k for k, v in SHOW_STATES.items()}.get(g.get("state", "normal"), 1)
        bounds = (g.get("x", 0), g.get("y", 0), g.get("width", 1600), g.get("height", 1000), st)
        cmds.append((SET_BOUNDS, struct.pack("<iiiiii", w, *bounds)))
        tabs = win.tabs()
        active = next((i for i, t in enumerate(tabs) if t.active), 0)
        cmds.append((SET_SEL_TAB, struct.pack("<ii", w, active)))
        pos = 0
        for item in win.items:
            group = item if isinstance(item, Group) else None
            if group is not None:
                token = os.urandom(16)
                group_tokens[id(group)] = token
                color = GROUP_COLORS.index(group.color) if group.color in GROUP_COLORS else 0
                meta = PickleWriter().raw(token).string16(group.title).i32(color).i32(int(group.collapsed))
                cmds.append((GROUP_META, meta.bytes()))
            for tab in group.tabs if group is not None else [item]:
                t = alloc()
                cmds.append((SET_TAB_WINDOW, struct.pack("<ii", w, t)))
                cmds.append((SET_TAB_INDEX, struct.pack("<ii", t, pos)))
                if tab.pinned:
                    cmds.append((SET_PINNED, struct.pack("<i?xxx", t, True)))
                if group is not None:
                    cmds.append(
                        (
                            SET_TAB_GROUP,
                            struct.pack("<ii", t, 0) + group_tokens[id(group)] + b"\x01" + b"\0" * 7,
                        )
                    )
                # index, virtual_url, title, page_state, transition (typed), type_mask
                nav = (
                    PickleWriter().i32(t).i32(0).string(tab.url).string16(tab.title).string("").i32(1).i32(0)
                )
                cmds.append((UPDATE_NAV, nav.bytes()))
                cmds.append((SET_SEL_NAV, struct.pack("<ii", t, 0)))
                pos += 1
        if wi == 0:
            cmds.append((SET_ACTIVE_WINDOW, struct.pack("<i", w)))
    cmds.append((MARKER, b""))
    return cmds
