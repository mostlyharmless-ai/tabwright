"""Tab usage: the companion's event log, and what it says about each page.

The companion reports what the user looks at; the native host appends each report as one JSON
line to ``$XDG_DATA_HOME/tabwright/usage/<key>-YYYY-MM.jsonl`` (``key`` as for the host's
socket, so a scratch profile keeps its own log). The log stays on this machine, readable by
the user only.

Events, each with ``t`` (ms since epoch) and ``ev``:

- ``sync``: the whole state on each connection: ``tabs`` ([{tab, win, url, title, group,
  active, lastAccessed, audible}]), ``groups`` ([{group, title, color}]), the ``focused`` window and
  the ``idle`` state
- ``focus``: ``tab`` became active in window ``win``
- ``window``: window ``win`` gained focus (``null``: none of the browser's)
- ``idle``: ``state`` is active, idle or locked
- ``url``: tab ``tab`` (window ``win``, group ``group``) shows ``url`` titled ``title``
- ``group``: tab ``tab`` moved to group ``group`` (-1: none)
- ``groupinfo``: group ``group`` is titled ``title`` in ``color``
- ``audio``: tab ``tab`` started (``on`` true) or stopped playing sound that can be heard (not
  muted)
- ``close``: tab ``tab`` closed
- ``replace``: tab ``old`` became tab ``tab`` (a prerendered page swapped in), now showing
  ``url`` titled ``title`` in window ``win``, group ``group``, with sound heard if ``audible``

A page is looked at while its tab is the active tab of the focused window and the user is
not idle, or is idle (not locked) while that tab plays sound (a video watched hands-off). A page's score counts each look as a minute plus its length, halved for every
``HALF_LIFE_DAYS`` since: a page looked at for four minutes today scores 5, and one looked at
for four minutes four weeks ago scores 1.25. Pages are keyed by URL without its fragment, trailing slash or ``utm_*`` query
parameters, since a tab's id changes across restarts and a page's address does not.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

# shortcut: one look counts at most an hour, in case a lost idle event left a tab "looked at"
# while the user was away; replace with a host-side heartbeat if focus times look inflated
CAP_MS = 3600_000
HALF_LIFE_DAYS = 14
LOOK_CREDIT_MS = 60_000  # a glance still counts a minute: a reference tab is used, if briefly


def decay(at_ms: int, now_ms: int) -> float:
    """The weight of something that happened at ``at_ms``: 1 now, halved every HALF_LIFE_DAYS."""
    return 0.5 ** (max(0, now_ms - at_ms) / (HALF_LIFE_DAYS * 86400_000))


def look_score(at_ms: int, looked_ms: int, now_ms: int) -> float:
    return (LOOK_CREDIT_MS + looked_ms) / 60_000 * decay(at_ms, now_ms)


def log_dir() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "tabwright" / "usage"


def append(key: str, event: dict) -> None:
    """Append one event to this month's log for ``key``, creating it readable by the user only."""
    d = log_dir()
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    when = time.gmtime((event.get("t") or time.time() * 1000) / 1000)
    path = d / f"{key}-{when.tm_year:04d}-{when.tm_mon:02d}.jsonl"
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    with os.fdopen(fd, "a") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def since(key: str) -> int | None:
    """When the log for ``key`` begins (ms since epoch), or None when there is none."""
    return next((e["t"] for e in events(key) if "t" in e), None)


def events(key: str) -> Iterator[dict]:
    """Every logged event for ``key``, oldest month first; a line that does not parse is skipped."""
    for path in sorted(log_dir().glob(f"{key}-[0-9][0-9][0-9][0-9]-[0-9][0-9].jsonl")):
        with open(path) as f:
            for line in f:
                try:
                    yield json.loads(line)
                except ValueError:
                    continue  # a line cut short by a crash mid-write


def norm(url: str) -> str:
    """The page a URL shows: no trailing slash or utm_* parameters, host lower-cased, and no
    fragment unless it is a route (#/… or #!…), which names a page in a one-page app."""
    s = urlsplit(url)
    q = [(k, v) for k, v in parse_qsl(s.query, keep_blank_values=True) if not k.startswith("utm_")]
    host = s.netloc.lower().removeprefix("www.")
    route = f"#{s.fragment}" if s.fragment[:1] in ("/", "!") else ""
    return f"{s.scheme}://{host}{s.path.rstrip('/')}" + (f"?{urlencode(q)}" if q else "") + route


@dataclass
class Page:
    url: str  # the key, from norm(): not always an address that reopens the page
    title: str = ""
    last_used: int | None = None  # ms since epoch
    uses: int = 0  # times it became the page looked at
    focus_ms: int = 0  # time spent looking at it
    score: float = 0.0  # see the module doc
    group: dict | None = None  # {title, color} of the group it was last in; None if never in one
    closed: int | None = None  # when its last tab closed; None if it is open at the end of the log
    extra: dict = field(default_factory=dict)
    address: str = ""  # the last full address it was seen at: the one to reopen


def fold(evs: Iterable[dict], now_ms: int | None = None, looks: list | None = None) -> dict[str, Page]:
    """Per page (keyed by ``norm``): when it was last used, how often, and for how long. Given a
    list as ``looks``, appends each look to it as (start ms, length ms, page key, group title or
    None, first): a look whose tab changed group is split at each change, and only its first
    part has ``first`` true."""
    now = now_ms or int(time.time() * 1000)
    pages: dict[str, Page] = {}
    tabs: dict[int, dict] = {}  # tab id -> {url, title, group}
    groups: dict[int, dict] = {}  # group id -> {title, color}
    active: dict[int, int] = {}  # window id -> its active tab
    focused: int | None = None
    idle = "active"  # or idle, or locked
    audible: set[int] = set()  # tabs playing sound
    # the current look's parts: (start, group title then), a new part at each change of group.
    # shortcut: a group renamed mid-part keeps the part under its old title; split on groupinfo
    # if renames during a look ever matter
    parts: list[list] = []  # [start, group id, its title then (None: not known yet)]
    cur: tuple[int, int] | None = None  # (tab looked at, since when)
    t = 0

    def page(tab: int) -> Page | None:
        info = tabs.get(tab)
        if not info or not info.get("url"):
            return None  # never reported: a private window's tab, or one from before a sync
        key = norm(info["url"])
        p = pages.setdefault(key, Page(key))
        p.title = info.get("title") or p.title
        p.address = info["url"]
        if g := groups.get(info.get("group", -1)):  # loose keeps the group it last occupied
            p.group = {"title": g["title"], "color": g["color"]}
        return p

    # page -> the group it was last seen in while open: an id within this browser session, frozen
    # to {title, color} at each sync, since ids mean nothing across sessions
    page_group: dict[str, int | dict] = {}

    def note_group(tab: int) -> None:
        info = tabs.get(tab, {})
        if info.get("url") and info.get("group", -1) != -1:
            page_group[norm(info["url"])] = info["group"]

    def end(at: int) -> None:
        """Count the current look up to ``at`` (at most CAP_MS: a gap in the log is no look) and stop it."""
        nonlocal cur
        if cur and (p := page(cur[0])):
            looked = min(at - cur[1], CAP_MS)
            p.focus_ms += looked
            p.last_used = cur[1] + looked
            p.score += look_score(cur[1], looked, now)
            if looks is not None:
                # the first part always (a momentary look keeps its group), later ones that began in time
                cuts = (parts[:1] or [[cur[1], -1, None]]) + [x for x in parts[1:] if x[0] < cur[1] + looked]
                for i, (w, gid, title) in enumerate(cuts):
                    stop = cuts[i + 1][0] if i + 1 < len(cuts) else cur[1] + looked
                    looks.append((w, stop - w, p.url, title if title is not None else title_of(gid), i == 0))
        cur = None
        parts.clear()

    def settle(at: int) -> None:
        """Start or end a look when what the user looks at has changed."""
        nonlocal cur
        looked = active.get(focused) if focused is not None else None
        if not attending(looked):
            looked = None
        if cur and cur[0] == looked:
            return
        end(at)
        if looked is not None and (p := page(looked)):
            p.uses += 1
            p.last_used = at
            cur = (looked, at)
            g = tabs.get(looked, {}).get("group", -1)
            parts[:] = [[at, g, title_of(g)]]

    def title_of(group: int) -> str | None:
        g = groups.get(group)
        return g["title"] if g else None

    def regroup(tab: int, new: int) -> None:
        """Start a new part of the look when the looked-at tab moves to another group."""
        if cur and cur[0] == tab and new != tabs.get(tab, {}).get("group", -1):
            parts.append([t, new, title_of(new)])

    def attending(tab) -> bool:
        """Whether the user attends to ``tab``, the focused window's active tab: active, or idle
        while it plays sound; never with the screen locked."""
        return idle == "active" or (idle == "idle" and tab in audible)

    for e in evs:
        t = e.get("t", t)
        ev = e.get("ev")
        if ev == "sync":
            end(t)  # a sync follows a gap (a restart, a reconnect): count up to it, capped
            for k, v in list(page_group.items()):
                if isinstance(v, int):
                    if g := groups.get(v):
                        page_group[k] = {"title": g["title"], "color": g["color"]}
                    else:
                        del page_group[k]
            tabs = {x["tab"]: x for x in e.get("tabs", [])}
            for tab in tabs:
                note_group(tab)
            groups = {g["group"]: g for g in e.get("groups", [])}
            active = {x["win"]: x["tab"] for x in e.get("tabs", []) if x.get("active")}
            audible = {x["tab"] for x in e.get("tabs", []) if x.get("audible")}
            focused, idle = e.get("focused"), e.get("idle", "active")
            for x in e.get("tabs", []):
                seen = int(x.get("lastAccessed") or 0)
                if seen and (p := page(x["tab"])) and seen > (p.last_used or 0):
                    if not (x.get("active") and x["win"] == focused and attending(x["tab"])):
                        p.score += look_score(seen, 0, now)  # a look the log did not see
                    # else: the look this sync starts is that same look, and is credited when it ends
                    p.last_used = seen
        elif ev == "focus":
            active[e["win"]] = e["tab"]
        elif ev == "window":
            focused = e.get("win")
        elif ev == "idle":
            idle = e.get("state", "active")
        elif ev == "audio":
            (audible.add if e.get("on") else audible.discard)(e["tab"])
        elif ev == "url":
            old = tabs.get(e["tab"], {}).get("url")
            if cur and cur[0] == e["tab"] and "url" in e and (not old or norm(old) != norm(e["url"])):
                end(t)  # the page looked at changed: settle() starts a look at the new one
            if "group" in e:  # a url event can carry a group change before its own group event
                regroup(e["tab"], e["group"])
            tabs[e["tab"]] = {
                **tabs.get(e["tab"], {}),
                **{k: e[k] for k in ("url", "title", "group") if k in e},
            }
            note_group(e["tab"])
        elif ev == "replace":
            old = tabs.get(e["old"], {})
            if cur and cur[0] == e["old"]:
                if old.get("url") and norm(old["url"]) == norm(e.get("url", "")):
                    cur = (e["tab"], cur[1])  # the same page under a new id: the look goes on
                else:
                    end(t)  # before the old id is forgotten, so the look is counted
            tabs.pop(e["old"], None)
            tabs[e["tab"]] = {**old, **{k: e[k] for k in ("url", "title", "group") if k in e}}
            active = {w: e["tab"] if a == e["old"] else a for w, a in active.items()}
            audible.discard(e["old"])
            if e.get("audible"):  # the new tab's own state, not the old one's
                audible.add(e["tab"])
            note_group(e["tab"])
        elif ev == "group":
            regroup(e["tab"], e.get("group", -1))
            tabs.setdefault(e["tab"], {})["group"] = e.get("group", -1)
            note_group(e["tab"])
        elif ev == "groupinfo":
            groups[e["group"]] = {"title": e.get("title", ""), "color": e.get("color", "grey")}
            for x in parts:  # a part begun before its group's title was known takes its first title
                if x[1] == e["group"] and x[2] is None:
                    x[2] = groups[e["group"]]["title"]
        elif ev == "close":
            if cur and cur[0] == e["tab"]:
                end(t)
            if p := page(e["tab"]):
                p.closed = t  # a later close overwrites it; a page open at the end is not closed
                v = page_group.get(p.url)  # the group the page last occupied
                if g := (groups.get(v) if isinstance(v, int) else v):
                    p.group = {"title": g["title"], "color": g["color"]}
            tabs.pop(e["tab"], None)
            audible.discard(e["tab"])
            active = {w: a for w, a in active.items() if a != e["tab"]}
        settle(t)
    if cur:  # still being looked at: count up to now
        end(now)
    for x in tabs.values():  # open now: not closed, whatever its history
        if x.get("url") and (p := pages.get(norm(x["url"]))):
            p.closed = None
    return pages


BY = ("group", "site", "page", "day", "hour")


def totals(looks: list, by: str) -> list[dict]:
    """Look time per group, site, page, day (local date) or hour of the day (local, 0-23): rows of
    {key, ms, looks}. A look that spans midnight or the hour is split between the two; it counts
    as one look where it starts. Days and hours in order, the rest most time first."""
    rows: dict = {}

    def add(key, ms: int, starts: bool) -> None:
        r = rows.setdefault(key, {"key": key, "ms": 0, "looks": 0})
        r["ms"] += ms
        r["looks"] += starts

    for start, ms, url, group, first in looks:
        if by in ("day", "hour"):
            t, end = start, start + ms
            if not ms:  # still a look, if a momentary one
                lt = time.localtime(t / 1000)
                add(time.strftime("%Y-%m-%d", lt) if by == "day" else lt.tm_hour, 0, first)
            while t < end:
                lt = time.localtime(t / 1000)
                # to the next local quarter hour: every offset and clock change in use falls on one,
                # so no piece spans a change; each piece then takes its local hour and date
                cut = min(end, t + 900_000 - ((lt.tm_min % 15) * 60 + lt.tm_sec) * 1000 - t % 1000)
                add(time.strftime("%Y-%m-%d", lt) if by == "day" else lt.tm_hour, cut - t, first)
                t, first = cut, False
        elif by == "group":
            add(group, ms, first)
        elif by == "site":
            add(urlsplit(url).netloc or url.split(":")[0], ms, first)
        else:
            add(url, ms, first)
    out = list(rows.values())
    if by in ("day", "hour"):
        return sorted(out, key=lambda r: r["key"])
    return sorted(out, key=lambda r: -r["ms"])
