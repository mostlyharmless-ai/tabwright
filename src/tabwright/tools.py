"""Tool registry. A tool declares the node kinds it accepts and whether it transforms.

Read-only tools return a report. Transforms mutate the node in place and return a
report of what changed; the CLI then emits the session through the usual sinks.
"""

from __future__ import annotations

import collections
import concurrent.futures
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from tabwright import model
from tabwright.model import Group, Node, Session, Tab, Window

Report = dict[str, Any]


@dataclass
class Tool:
    name: str
    fn: Callable[..., Report]
    scopes: tuple[str, ...]
    transform: bool
    help: str
    options: dict[str, dict] = None  # argparse add_argument kwargs by flag


REGISTRY: dict[str, Tool] = {}


def tool(name: str, scopes: tuple[str, ...], transform: bool = False, options: dict | None = None):
    def deco(fn):
        REGISTRY[name] = Tool(
            name, fn, scopes, transform, (fn.__doc__ or "").strip().splitlines()[0], options or {}
        )
        return fn

    return deco


def containers(node: Node) -> list[list]:
    """Every list that directly holds tabs within ``node``: window item lists and group tab lists."""
    if isinstance(node, Session):
        return [c for w in node.windows for c in containers(w)]
    if isinstance(node, Window):
        return [node.items, *[g.tabs for g in node.groups()]]
    if isinstance(node, Group):
        return [node.tabs]
    raise TypeError("a tab has no containers")


def tabs_of(node: Node) -> list[Tab]:
    if isinstance(node, Tab):
        return [node]
    if isinstance(node, Group):
        return list(node.tabs)
    return node.tabs()


def domain(url: str) -> str:
    return urllib.parse.urlsplit(url).netloc.lower().removeprefix("www.")


# ---------------------------------------------------------------- read-only


@tool("find-duplicates", ("session", "window", "group"))
def find_duplicates(node: Node, **_) -> Report:
    """Report URLs that occur more than once within the scope."""
    seen = collections.defaultdict(list)
    for t in tabs_of(node):
        seen[t.url].append(t.title)
    dups = {u: ts for u, ts in seen.items() if len(ts) > 1}
    return {"duplicates": dups, "count": sum(len(v) - 1 for v in dups.values())}


@tool(
    "find",
    ("session", "window", "group"),
    options={"text": {"help": "text to look for in tab URLs and titles (case-insensitive)"}},
)
def find_tabs(node: Node, text: str = "", session: Session | None = None, **_) -> Report:
    """Report every tab whose URL or title contains TEXT, with its path, window and group."""
    whole = session or node
    if not isinstance(whole, Session):
        raise SystemExit("find: paths need the session the scope belongs to")
    inside = {id(t) for t in tabs_of(node)}
    needle, matches, group = (text or "").casefold(), [], None  # the GUI passes None for an empty field
    for path, n in model.walk(whole):
        if isinstance(n, Group):
            group = n
        elif id(n) in inside and (needle in n.url.casefold() or needle in n.title.casefold()):
            matches.append(
                {
                    "path": path,
                    "window": path.split("/")[0],
                    "group": group.title if path.count("/") == 2 else None,
                    "title": n.title,
                    "url": n.url,
                }
            )
    lines = [
        f"{m['path']}  {'[' + m['group'] + ']' if m['group'] is not None else '(loose)'}  "
        f"{m['title'][:60]} | {m['url']}"
        for m in matches
    ]
    return {"matches": matches, "count": len(matches), "text": "".join(line + "\n" for line in lines)}


def ago(ms: int | None, now_ms: int) -> str:
    if not ms:
        return "never"
    s = (now_ms - ms) // 1000
    for unit, n in (("d", 86400), ("h", 3600), ("m", 60)):
        if s >= n:
            return f"{s // n}{unit} ago"
    return "now"


def usage_rows(node: Node, session: Session | None, now_ms: int) -> tuple[list[dict], str]:
    """Per tab in ``node``: its usage, from the log of the session's profile and the browser's
    own lastAccessed; with the tab (``node``) and its container (``parent``) for transforms."""
    from tabwright import usage

    whole = session or node
    if not isinstance(whole, Session):
        raise SystemExit("usage: paths need the session the scope belongs to")
    key = whole.extra.get("usage_key") or whole.browser or "brave"
    pages = usage.fold(usage.events(key), now_ms)
    inside, rows, group = {id(t) for t in tabs_of(node)}, [], None
    for path, n in model.walk(whole):
        if isinstance(n, Group):
            group = n
        elif isinstance(n, Window):
            window = n
        elif id(n) in inside:
            p = pages.get(usage.norm(n.url))
            seen = n.extra.get("lastAccessed")  # the browser's own record, from a live snapshot
            seen = int(seen) if seen else None
            last = max(filter(None, [p and p.last_used, seen]), default=None)
            score = p.score if p else 0.0
            if seen and seen > ((p.last_used or 0) if p else 0):
                score += usage.look_score(seen, 0, now_ms)  # a look the log did not see
            inner = path.count("/") == 2
            rows.append(
                {
                    "path": path,
                    "group": group.title if inner else None,
                    "title": n.title,
                    "url": n.url,
                    "last_used": last,
                    "uses": p.uses if p else 0,
                    "focus_s": (p.focus_ms // 1000) if p else 0,
                    "score": score,  # exact: cull compares it; reports round it
                    "node": n,
                    "window": window,
                    "parent": group if inner else window,
                }
            )
    rows.sort(key=lambda r: r["last_used"] or 0)
    return rows, key


def _usage_text(rows: list[dict], now_ms: int) -> str:
    lines = [
        f"{ago(r['last_used'], now_ms):>9}  {r['uses']:>4}x {r['focus_s'] // 60:>5}m {r['score']:>6.2f}  "
        f"{r['path']}  {'[' + r['group'] + ']' if r['group'] is not None else '(loose)'}  "
        f"{r['title'][:50]} | {r['url'][:70]}"
        for r in rows
    ]
    head = f"{'last used':>9}  {'uses':>5} {'focus':>6} {'score':>6}  path\n" if rows else ""
    return head + "".join(x + "\n" for x in lines)


def _public(r: dict) -> dict:
    return {
        **{k: v for k, v in r.items() if k not in ("node", "window", "parent")},
        "score": round(r["score"], 2),
    }


def _usage_by(node: Node, session: Session | None, by: str, now: int) -> Report:
    from tabwright import usage

    whole = session or node
    if not isinstance(whole, Session) or node is not whole:
        raise SystemExit("usage --by covers the whole log: give no path")
    key = whole.extra.get("usage_key") or whole.browser or "brave"
    looks: list = []
    pages = usage.fold(usage.events(key), now, looks)
    rows = usage.totals(looks, by)
    total = sum(r["ms"] for r in rows) or 1

    def name(k) -> str:
        if by == "group":
            return "(loose)" if k is None else f"[{k}]"
        if by == "hour":
            return f"{k:02d}:00"
        if by == "page":
            p = pages.get(k)
            return f"{(p.title if p else '')[:50]} | {k[:60]}"
        return str(k)

    def dur(ms: int) -> str:
        return f"{ms / 3600_000:.1f} h" if ms >= 3600_000 else f"{ms // 60_000} m"

    lines = [
        f"{dur(r['ms']):>7} {100 * r['ms'] / total:4.0f}% {r['looks']:>5}x  "
        f"{'#' * round(30 * r['ms'] / total):<30}  {name(r['key'])}"
        for r in rows
    ]
    head = f"{'time':>7} {'share':>5} {'looks':>6}\n" if rows else ""
    return {
        "by": by,
        "rows": [{"key": r["key"], "focus_s": r["ms"] // 1000, "looks": r["looks"]} for r in rows],
        "total_s": sum(r["ms"] for r in rows) // 1000,
        "log": key,
        "text": head + "".join(x + "\n" for x in lines),
    }


def now_ms() -> int:
    import time

    return int(time.time() * 1000)


@tool(
    "usage",
    ("session", "window", "group"),
    options={
        "--by": {
            "choices": ["group", "site", "page", "day", "hour"],
            "default": None,
            "help": "instead, total the time looked at per group, site, page, day or hour of the day, "
            "over the whole log (closed tabs included)",
        }
    },
)
def usage_report(node: Node, session: Session | None = None, by: str | None = None, **_) -> Report:
    """Report when each tab was last looked at, how often, for how long, and its score, oldest first."""
    now = now_ms()
    if by:
        return _usage_by(node, session, by, now)
    rows, key = usage_rows(node, session, now)
    return {
        "tabs": [_public(r) for r in rows],
        "count": len(rows),
        "log": key,
        "text": _usage_text(rows, now),
    }


@tool(
    "cull",
    ("session", "window", "group"),
    transform=True,
    options={
        "--days": {"type": int, "default": 30, "help": "unused for at least this many days (default 30)"},
        "--min-score": {
            "type": float,
            "default": 1.0,
            "help": "and scoring below this (default 1: about one recent look; see `usage`)",
        },
        "--keep": {"default": "", "help": "comma-separated group titles never culled"},
    },
)
def cull(
    node: Node, session: Session | None = None, days: int = 30, min_score: float = 1.0, keep: str = "", **_
) -> Report:
    """Close tabs unused for --days that score under --min-score; never pinned or active tabs, never a window's last."""
    from tabwright import usage

    now = now_ms()
    rows, key = usage_rows(node, session, now)
    kept_groups = {k.strip().casefold() for k in (keep or "").split(",") if k.strip()}
    cutoff = now - days * 86400_000
    begun = usage.since(key)
    # a tab with no record at all counts as unused only once the log covers --days
    unknown_ok = begun is not None and begun <= cutoff

    def unused(r):
        n = r["node"]
        if n.pinned or n.active or (r["group"] is not None and r["group"].casefold() in kept_groups):
            return False
        old = unknown_ok if r["last_used"] is None else r["last_used"] <= cutoff
        return old and r["score"] < min_score

    doomed = [r for r in rows if unused(r)]
    for w in {id(r["window"]): r["window"] for r in doomed}.values():
        mine = [r for r in doomed if r["window"] is w]
        if len(mine) == len(w.tabs()):  # never empty a window: keep its most recently used tab
            doomed.remove(max(mine, key=lambda r: r["last_used"] or 0))
    gone = {id(r["node"]) for r in doomed}
    for c in containers(node):
        c[:] = [it for it in c if id(it) not in gone]
    for r in doomed:  # a group the cull emptied goes too, whatever the scope
        g, w = r["parent"], r["window"]
        if isinstance(g, Group) and not g.tabs and model.contains(w.items, g):
            w.items[:] = [it for it in w.items if it is not g]
    return {
        "closed": [_public(r) for r in doomed],
        "count": len(doomed),
        "log": key,
        "log_since": begun,
    }


@tool("stats", ("session", "window", "group"))
def stats(node: Node, **_) -> Report:
    """Count tabs per domain, plus totals."""
    tabs = tabs_of(node)
    by_domain = collections.Counter(domain(t.url) for t in tabs)
    out = {"tabs": len(tabs), "domains": len(by_domain), "by_domain": dict(by_domain.most_common())}
    if isinstance(node, (Session, Window)):
        out["groups"] = sum(len(w.groups()) for w in (node.windows if isinstance(node, Session) else [node]))
    return out


@tool(
    "export",
    ("session", "window", "group", "tab"),
    options={"--format": {"choices": ["md", "urls"], "default": "md"}},
)
def export(node: Node, format: str = "md", **_) -> Report:
    """Render the scope as markdown (groups as headings) or a plain URL list."""
    if format == "urls":
        return {"text": "\n".join(t.url for t in tabs_of(node)) + "\n"}
    lines = []

    def tab_line(t: Tab) -> str:
        return f"- [{t.title or t.url}]({t.url})"

    def window(w: Window, i: int):
        lines.append(f"## Window {i}")
        for it in w.items:
            if isinstance(it, Group):
                lines.append(f"\n### {it.title or '(untitled group)'}")
                lines.extend(tab_line(t) for t in it.tabs)
            else:
                lines.append(tab_line(it))
        lines.append("")

    if isinstance(node, Session):
        for i, w in enumerate(node.windows):
            window(w, i)
    elif isinstance(node, Window):
        window(node, 0)
    elif isinstance(node, Group):
        lines.append(f"### {node.title}")
        lines.extend(tab_line(t) for t in node.tabs)
    else:
        lines.append(tab_line(node))
    return {"text": "\n".join(lines).strip() + "\n"}


def _probe(url: str, timeout: float) -> dict:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "tabwright/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return {"url": url, "status": r.status, "final_url": r.geturl()}
    except urllib.error.HTTPError as e:
        if e.code in (403, 405):  # servers that refuse HEAD get one GET
            try:
                with urllib.request.urlopen(
                    urllib.request.Request(url, headers=req.headers), timeout=timeout
                ) as r:
                    return {"url": url, "status": r.status, "final_url": r.geturl()}
            except urllib.error.HTTPError as e2:
                return {"url": url, "status": e2.code}
            except Exception as e2:  # noqa: BLE001
                return {"url": url, "status": None, "error": str(e2)}
        return {"url": url, "status": e.code}
    except Exception as e:  # noqa: BLE001
        return {"url": url, "status": None, "error": str(e)[:200]}


@tool(
    "check-urls",
    ("session", "window", "group", "tab"),
    options={"--timeout": {"type": float, "default": 10.0}, "--workers": {"type": int, "default": 8}},
)
def check_urls(node: Node, timeout: float = 10.0, workers: int = 8, **_) -> Report:
    """Probe each URL (HEAD, falling back to GET) and report status, redirects and failures."""
    urls = sorted({t.url for t in tabs_of(node) if t.url.startswith(("http://", "https://"))})
    with concurrent.futures.ThreadPoolExecutor(workers) as ex:
        results = list(ex.map(lambda u: _probe(u, timeout), urls))
    bad = [r for r in results if r["status"] is None or r["status"] >= 400]
    moved = [r for r in results if r.get("final_url") not in (None, r["url"])]
    return {"checked": len(results), "bad": bad, "redirected": moved, "results": results}


# ---------------------------------------------------------------- transforms

TRACKING = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "utm_id",
    "fbclid",
    "gclid",
    "dclid",
    "msclkid",
    "mc_cid",
    "mc_eid",
    "igshid",
    "ref_src",
    "ref_url",
    "_hsenc",
    "_hsmi",
    "vero_id",
    "yclid",
    "si",
}


@tool("dedupe", ("session", "window", "group"), transform=True)
def dedupe(node: Node, **_) -> Report:
    """Remove later tabs whose URL already appeared earlier in the scope."""
    seen: set[str] = set()
    removed = []
    for c in containers(node):
        keep = []
        for it in c:
            if isinstance(it, Tab):
                if it.url in seen:
                    removed.append(it.url)
                    continue
                seen.add(it.url)
            keep.append(it)
        c[:] = keep
    return {"removed": removed, "count": len(removed)}


@tool("strip-tracking-params", ("session", "window", "group", "tab"), transform=True)
def strip_tracking_params(node: Node, **_) -> Report:
    """Drop utm_* and similar click-tracking query parameters from URLs."""
    changed = []
    for t in tabs_of(node):
        parts = urllib.parse.urlsplit(t.url)
        q = [
            (k, v)
            for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
            if k not in TRACKING
        ]
        new = urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(q)))
        if new != t.url:
            changed.append({"from": t.url, "to": new})
            t.url = new
    return {"changed": changed, "count": len(changed)}


@tool(
    "sort",
    ("session", "window", "group"),
    transform=True,
    options={"--by": {"choices": ["domain", "title", "url"], "default": "domain"}},
)
def sort(node: Node, by: str = "domain", **_) -> Report:
    """Sort tabs within each container by domain, title or URL; groups keep their position."""
    key = {
        "domain": lambda t: (domain(t.url), t.url),
        "title": lambda t: t.title.lower(),
        "url": lambda t: t.url,
    }[by]
    for c in containers(node):
        tabs = [it for it in c if isinstance(it, Tab)]
        tabs.sort(key=key)
        it_tabs = iter(tabs)
        c[:] = [next(it_tabs) if isinstance(it, Tab) else it for it in c]
    return {"sorted_by": by}


@tool(
    "group-by-domain",
    ("session", "window"),
    transform=True,
    options={"--min": {"type": int, "default": 2, "help": "minimum tabs per domain to form a group"}},
)
def group_by_domain(node: Node, min: int = 2, **_) -> Report:
    """Collect ungrouped tabs sharing a domain into a new group per domain."""
    made = []
    for w in node.windows if isinstance(node, Session) else [node]:
        loose = [it for it in w.items if isinstance(it, Tab)]
        by = collections.defaultdict(list)
        for t in loose:
            by[domain(t.url)].append(t)
        for d, ts in by.items():
            if len(ts) < min:
                continue
            for t in ts:
                w.items.remove(t)
            w.items.append(Group(title=d, tabs=ts))
            made.append({"domain": d, "tabs": len(ts)})
    return {"groups": made, "count": len(made)}


def move(session: Session, src: str, dst: str, index: int | None = None, before: str | None = None) -> Report:
    """Move a tab or group (src path) into a window or group (dst path): appended, at ``index``,
    or in front of the node at path ``before`` (which must live in dst)."""
    node = model.find(session, src)
    target = model.find(session, dst)
    anchor = model.find(session, before) if before else None
    if isinstance(node, Window) or isinstance(target, Tab):
        raise SystemExit("move: source must be a tab or group, destination a window or group")
    if isinstance(node, Group) and isinstance(target, Group):
        raise SystemExit("move: a group cannot go inside a group")
    for c in containers(session):
        if model.contains(c, node):
            model.remove(c, node)
            break
    dest = target.items if isinstance(target, Window) else target.tabs
    if anchor is not None:
        if not model.contains(dest, anchor):
            raise SystemExit(f"move: {before} is not directly inside {dst}")
        index = model.index_of(dest, anchor)
    dest.insert(len(dest) if index is None else index, node)
    return {"moved": src, "to": dst}


def color(session: Session, path: str, color: str) -> Report:
    """Colour a group, or a tab: browsers only colour groups, so a tab becomes a one-tab group
    with no title, which shows as a coloured chip and is remembered like any group."""
    if color not in model.GROUP_COLORS:
        raise SystemExit(f"color: choose one of {', '.join(model.GROUP_COLORS)}")
    node = model.find(session, path)
    if isinstance(node, Group):
        node.color = color
        return {"colored": path, "color": color}
    if not isinstance(node, Tab):
        raise SystemExit("color: path must be a tab or a group")
    for w in session.windows:
        if model.contains(w.items, node):
            w.items[model.index_of(w.items, node)] = Group(color=color, tabs=[node])
            return {"colored": path, "color": color, "wrapped": True}
        for g in w.groups():
            if model.contains(g.tabs, node):  # already grouped: the group is the coloured thing
                g.color = color
                return {"colored": path, "color": color, "group": g.title}
    raise SystemExit(f"color: {path} not found")
