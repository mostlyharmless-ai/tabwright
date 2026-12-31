"""tabwright command line.

Sources: ``--browser NAME [--profile P]`` (newest live session file) or ``--file SNSS``.
Sinks for commands that produce a session: ``--json`` (model to stdout), ``--out FILE``
(SNSS file), ``--apply`` (write into the browser profile; browser must be stopped).
Default sink is a tree listing.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from tabwright import __version__, adapters, library, live, model, policy, tools


def _source(ap: argparse.ArgumentParser) -> None:
    ap.add_argument("--browser", "-b", default="brave")
    ap.add_argument(
        "--profile", "-p", default="Default", help="Chromium profile dir name, or Firefox profile name"
    )
    ap.add_argument("--data-dir", type=Path, help="Chromium user data dir, or a Firefox profile directory")
    ap.add_argument(
        "--file", "-f", type=Path, help="read this SNSS or model-JSON file instead of the profile"
    )
    ap.add_argument("--live", action="store_true", help="read (and with --apply, write) the running browser")


def _sink(ap: argparse.ArgumentParser) -> None:
    ap.add_argument("--json", action="store_true", help="print the model as JSON")
    ap.add_argument("--out", "-o", type=Path, help="write a session file in --browser's native format")
    ap.add_argument("--apply", action="store_true", help="write into the browser profile (browser stopped)")
    ap.add_argument("--dry-run", action="store_true", help="describe the change, write nothing")
    ap.add_argument(
        "--replace", action="store_true", help="with --live --apply: also close tabs the session never saw"
    )


def load_session(a) -> model.Session:
    if a.file and a.file.suffix == ".json":
        try:
            s = model.loads(a.file.read_text())
        except ValueError as e:  # JSON syntax or model shape; never reported as a missing node
            raise SystemExit(f"{a.file}: not a valid session: {e}") from None
        if not isinstance(s, model.Session):
            raise SystemExit(f"{a.file} holds a {model.KINDS[type(s)]}, not a session")
        return s
    ad = adapters.get(a.browser)
    if a.file:
        return ad.read(a.file, browser=a.browser)
    if a.live:
        return live.snapshot(a.browser, a.data_dir)
    s = ad.read_profile(a.browser, a.profile, a.data_dir)
    s.extra["usage_key"] = live.key(a.browser, a.data_dir)  # the same profile's usage log
    return s


def tree(s: model.Session, tabs: bool = False, only: model.Node | None = None) -> str:
    """Listing in which every line starts with the node's path. ``only`` limits it to one
    window, group or tab; the paths stay those of the whole session."""
    keep = None
    if isinstance(only, model.Window):
        keep = {id(n) for n in [only, *only.items, *only.tabs()]}
    elif only is not None:
        keep = {id(n) for n in [only, *getattr(only, "tabs", [])]}
    lines = []
    for path, n in model.walk(s):
        if keep is not None and id(n) not in keep:
            continue
        if isinstance(n, model.Window):
            lines.append(f"{path}: {len(n.tabs())} tabs, {len(n.groups())} groups")
        elif isinstance(n, model.Group):
            lines.append(
                f"  {path} [{n.title}] {n.color}{' collapsed' if n.collapsed else ''} ({len(n.tabs)})"
            )
        elif tabs:
            lines.append(
                f"{'      ' if path.count('/') == 2 else '  '}{path} {'*' if n.active else ' '} {t_short(n)}"
            )
    return "\n".join(lines)


def t_short(t: model.Tab) -> str:
    return f"{t.title[:60]} | {t.url[:90]}"


def emit(s: model.Session, a, note: str = "") -> None:
    if a.dry_run:
        if a.live:  # say what the running browser would lose and gain, not only the result
            ch = live.change(s, live.snapshot(a.browser, a.data_dir))
            print(
                f"live change: close {len(ch['close'])}, open {len(ch['open'])}, "
                f"move {ch['move']} (regroup {ch['regroup']}, reorder {ch['reorder']}), unseen {len(ch['unseen'])}",
                file=sys.stderr,
            )
            for k in ("close", "open"):
                for t in ch[k]:
                    print(f"  {k}: {t_short(model.Tab(**t))}", file=sys.stderr)
            if ch["unseen"]:
                print("apply would be refused without --replace (unseen tabs)", file=sys.stderr)
            if a.json:
                print(json.dumps(ch, indent=2, ensure_ascii=False))
        print(note or "dry run; would write:", file=sys.stderr)
        print(tree(s), file=sys.stderr)
        return
    if a.json:
        sys.stdout.write(model.dumps(s))
    elif a.out:
        adapters.get(a.browser).write_file(s, a.out)
        print(f"wrote {a.out}", file=sys.stderr)
    elif a.apply and a.live:
        after = live.apply(s, a.browser, a.data_dir, replace=a.replace)
        r = after.extra.get("reconcile")  # companion 0.1.3+
        groups = f"; groups kept {r['kept']}, created {r['created']}" if r else ""
        fell = f"; {r['fallback']} window(s) rebuilt by the fallback" if r and r["fallback"] else ""
        print(
            f"applied live: {len(after.windows)} windows, {len(after.tabs())} tabs{groups}{fell}",
            file=sys.stderr,
        )
    elif a.apply:
        ad = adapters.get(a.browser)
        if ad.pids(a.browser, a.data_dir):
            raise SystemExit(f"{a.browser} is running; run `tabwright stop` first (use --force if hung)")
        out = ad.apply(s, a.browser, a.profile, a.data_dir)
        print(f"wrote {out}; {a.browser} will offer to restore it on next start", file=sys.stderr)
    else:
        print(tree(s))
    if note:
        print(note, file=sys.stderr)


def _n(v) -> int:
    return v if isinstance(v, int) else len(v)


def cmd_list(a):
    s = load_session(a)
    node = model.find(s, a.path) if a.path else None
    if a.json:  # with no path this is the whole session, unchanged: a compatibility surface
        sys.stdout.write(model.dumps(node or s))
    else:
        print(tree(s, a.tabs or node is not None, node))


def cmd_drop(a):
    s = load_session(a)
    node = model.find(s, a.path)
    rescued = []
    if isinstance(node, model.Window):
        if a.rescue_to:
            target = model.find(s, a.rescue_to)
            elsewhere = {t.url for w in s.windows if w is not node and w is not target for t in w.tabs()}
            elsewhere |= {t.url for t in target.tabs()}
            rescued = [t for t in node.tabs() if t.url not in elsewhere]
            target.items.extend(rescued)
        model.remove(s.windows, node)
    else:
        for w in s.windows:
            if model.contains(w.items, node):
                model.remove(w.items, node)
            for g in w.groups():
                if model.contains(g.tabs, node):
                    model.remove(g.tabs, node)
    note = "\n".join(f"rescued to {a.rescue_to}: {t.url}" for t in rescued)
    emit(s, a, note)


def cmd_save(a):
    s = load_session(a)
    node = model.find(s, a.path) if a.path else s
    print(f"saved {model.KINDS[type(node)]} as {library.save(a.name, node, force=a.force)}", file=sys.stderr)


def cmd_library(a):
    for name, kind in library.names():
        print(f"{name}\t{kind}")


def cmd_show(a):
    node = library.load(a.name)
    if a.json or not isinstance(node, model.Session):
        sys.stdout.write(model.dumps(node))
    else:
        print(tree(node, True))


def windows_from_sets(names: list[str], separate: bool = False) -> list[model.Window]:
    """Sessions contribute their windows, windows stay windows, groups and tabs collect into one
    new window (or one each with ``separate``). Sets load as templates: no live ids."""
    out, bucket = [], model.Window()
    for name in names:
        node = library.load(name)
        if isinstance(node, model.Session):
            out.extend(node.windows)
        elif isinstance(node, model.Window):
            out.append(node)
        elif separate:
            out.append(model.Window(items=[node]))
        else:
            bucket.items.append(node)
    if bucket.items:
        out.append(bucket)
    return out


def cmd_compose(a):
    """Assemble a session from named sets."""
    emit(model.Session(browser=a.browser, windows=windows_from_sets(a.names, a.separate)), a)


def cmd_open(a):
    """Open named sets as new windows in the running browser, changing nothing else."""
    new = windows_from_sets(a.names, a.separate)
    if a.dry_run:
        n = sum(len(w.tabs()) for w in new)
        print(f"would open {len(new)} window(s), {n} tab(s); nothing else changes", file=sys.stderr)
        print(tree(model.Session(windows=new), True), file=sys.stderr)
        return
    try:
        r = live.open_windows(new, a.browser, a.data_dir)
    except SystemExit as e:
        if "unknown op open" not in str(e):
            raise
        print(
            "the running companion predates append-only open (0.1.4): reload the extension. Falling back "
            "to a reconcile, which can undo a tab change made while it runs.",
            file=sys.stderr,
        )
        r = _open_by_reconcile(new, a)
    print(
        f"opened {len(r['windows'])} window(s), {r['tabs']} tab(s), {r['groups']} group(s)", file=sys.stderr
    )


def _open_by_reconcile(new: list[model.Window], a) -> dict:
    """For a companion without the open request: read, append, apply; read again once if refused."""
    for attempt in (1, 2):
        s = live.snapshot(a.browser, a.data_dir)
        before = len(s.windows)
        s.windows.extend(new)
        try:
            after = live.apply(s, a.browser, a.data_dir)
        except SystemExit as e:
            if attempt == 2 or "refused: applying would close" not in str(e):
                raise
            continue
        opened = after.windows[before:]
        return {
            "windows": [w.extra.get("windowId") for w in opened],
            "tabs": sum(len(w.tabs()) for w in opened),
            "groups": sum(len(w.groups()) for w in opened),
        }
    raise AssertionError("unreachable")


def cmd_new_set(a):
    """Write a named set from URLs: a group or a window."""
    urls = [u.strip() for u in (sys.stdin.read().splitlines() if a.urls == ["-"] else a.urls)]
    urls = [u for u in urls if u]
    if not urls:
        raise SystemExit("new-set needs at least one URL (arguments, or - for one per line on stdin)")
    tabs = [model.Tab(url=u) for u in urls]
    if a.group is not None:
        node = model.Group(title=a.group, color=a.color, collapsed=a.collapsed, tabs=tabs)
    else:
        node = model.Window(items=tabs)
    print(f"saved {model.KINDS[type(node)]} as {library.save(a.name, node, force=a.force)}", file=sys.stderr)


def cmd_stop(a):
    ps = adapters.get(a.browser).stop(a.browser, a.data_dir, force=a.force)
    print(f"stopped {len(ps)} process(es): {ps}" if ps else f"{a.browser} not running", file=sys.stderr)


def cmd_start(a):
    pid = adapters.get(a.browser).start(a.browser, a.data_dir, a.args)
    print(f"started {a.browser} pid {pid}", file=sys.stderr)


def cmd_tool(a):
    t = tools.REGISTRY[a.cmd]
    s = load_session(a)
    node = model.find(s, a.path) if a.path else s
    kind = model.KINDS[type(node)]
    if kind not in t.scopes:
        raise SystemExit(f"{t.name} works on {', '.join(t.scopes)}, not on a {kind}")
    opts = {k.lstrip("-").replace("-", "_"): getattr(a, k.lstrip("-").replace("-", "_")) for k in t.options}
    report = t.fn(node, session=s, **opts)
    if t.transform:
        print(json.dumps(report, ensure_ascii=False) if a.json else _summary(report), file=sys.stderr)
        emit(s, a)
    elif "text" in report and not (a.json and len(report) > 1):
        sys.stdout.write(report["text"])
    elif a.json:
        report.pop("text", None)
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(_summary(report))


def _summary(report: dict) -> str:
    lines = []
    for k, v in report.items():
        if isinstance(v, (list, dict)) and len(v) > 12:
            lines.append(f"{k}: {len(v)} items (use --json for all)")
        else:
            lines.append(f"{k}: {json.dumps(v, ensure_ascii=False)}")
    return "\n".join(lines)


def cmd_move(a):
    s = load_session(a)
    tools.move(s, a.src, a.dst, index=a.index, before=a.before)
    emit(s, a)


def cmd_color(a):
    s = load_session(a)
    r = tools.color(s, a.path, a.color)
    print(_summary(r), file=sys.stderr)
    emit(s, a)


def cmd_schema(a):
    doc = {
        "schema_version": model.SCHEMA_VERSION,
        "model": model.SCHEMA,
        "browsers": sorted(adapters.BROWSERS),
        "sources": {
            "--browser/--profile/--data-dir": "newest session file of a stopped or running browser (read-only)",
            "--file": "an SNSS, mozlz4 or model-JSON file",
            "--live": "snapshot of the running browser through the companion extension",
        },
        "sinks": {
            "--json": "model JSON on stdout",
            "--out FILE": "session file in --browser's native format",
            "--apply": "write into the stopped browser's profile (restore offered on next start)",
            "--live --apply": "reconcile the running browser (tabs absent from the session are closed); "
            "refused, exit 1, if that would close a tab the session's source snapshot never saw",
            "--live --apply --replace": "the same, closing unseen tabs too",
            "--dry-run": "tree of the result on stderr, nothing written; with --live also the tabs "
            "that would close, open and move (--json: the same as data on stdout)",
        },
        "tools": {
            t.name: {
                "scopes": list(t.scopes),
                "transform": t.transform,
                "options": sorted(t.options),
                "help": t.help,
            }
            for t in tools.REGISTRY.values()
        },
        "exit_codes": {"0": "ok", "1": "refused or failed; reason on stderr", "2": "usage error"},
        "notes": [
            "Lists are ordered; order is the tab strip and is honoured on every write path.",
            "Only groups carry colour; `color` wraps a bare tab in a one-tab group.",
            "Window geometry x/y are ignored by Wayland compositors; width/height/state apply.",
            "Nothing prompts; stdout is data, stderr is commentary.",
            (
                "Every JSON document carries schema_version on its top-level object; one newer than "
                "schema_version above is refused."
            ),
        ],
    }
    print(json.dumps(doc, indent=2))


def cmd_gui(a):
    import os

    if a.action:
        return cmd_gui_port(a)

    # A conda interpreter resolves libxkbcommon to conda's copy, whose compiled-in xkb path is usually
    # missing; point it at the system keyboard config unless the caller already chose one.
    if "XKB_CONFIG_ROOT" not in os.environ and os.path.isdir("/usr/share/X11/xkb"):
        os.environ["XKB_CONFIG_ROOT"] = "/usr/share/X11/xkb"
    try:
        from tabwright import gui
    except ImportError as e:
        if e.name and e.name.split(".")[0] == "PySide6" and "No module named" in str(e):
            raise SystemExit("PySide6 not installed: pip install 'tabwright[gui]'") from None
        raise SystemExit(f"the GUI failed to load: {e}") from None
    raise SystemExit(gui.main([]))


def cmd_gui_port(a):
    """`gui get` prints the running GUI's tree; `gui stage FILE|-` loads a session into it."""
    from tabwright import gui_port

    if a.action == "get":
        if a.file:
            raise SystemExit("gui get takes no file")
        reply = gui_port.request({"op": "get"})
        s = model.from_dict(reply["session"])
        if a.json:
            sys.stdout.write(model.dumps(s))
        elif s.windows:
            print(tree(s))
        else:
            print("the GUI's tree is empty", file=sys.stderr)
        if reply.get("staged"):
            print(f"{reply['staged']} staged tree(s) can be undone in the GUI", file=sys.stderr)
        return
    if not a.file:
        raise SystemExit("gui stage needs a session file, or - for stdin")
    try:
        text = sys.stdin.read() if a.file == "-" else Path(a.file).read_text()
    except OSError as e:
        raise SystemExit(f"gui stage: cannot read {a.file}: {e.strerror}") from None
    s = model.loads(text)
    if not isinstance(s, model.Session):
        raise SystemExit(f"gui stage needs a session, got a {type(s).__name__.lower()}")
    reply = gui_port.request({"op": "stage", "session": model.to_dict(s), "note": a.note})
    print(f"staged in the GUI: {reply['windows']} windows, {reply['tabs']} tabs", file=sys.stderr)


def cmd_push(a):
    if not a.file:
        raise SystemExit("push needs --file (SNSS or model JSON)")
    if a.live:
        a.apply = True
    emit(load_session(a), a)


def cmd_live(a):
    if a.live_cmd == "install":
        wrapper, manifest = live.install(a.browser)
        print(f"host wrapper:  {wrapper}\nhost manifest: {manifest}\nextension id:  {live.extension_id()}")
        print(
            f"Load the extension unpacked from {live.extension_dir()} (brave://extensions, Developer mode, "
            "Load unpacked), or start the browser with --load-extension=<that path>."
        )
    elif a.live_cmd == "status":
        r = live.request("ping", a.browser, a.data_dir, timeout=5)
        print(f"companion {r['version']} ({r['id']}) at {live.socket_path(a.browser, a.data_dir)}")
        if r.get("guard") and not r.get("open"):
            print("this companion predates append-only open (0.1.4): reload the extension", file=sys.stderr)
        if not r.get("guard"):
            print(
                "the running companion script predates the close guard: reload the extension on the "
                "browser's extensions page. Until then a live apply can close tabs in popup windows, "
                "and the guard is a preflight only.",
                file=sys.stderr,
            )
    elif a.live_cmd == "extensions":
        exts = live.extensions(a.browser, a.data_dir)
        if a.json:
            print(json.dumps(exts, indent=2))
        else:
            for e in sorted(exts, key=lambda e: e["name"].lower()):
                print(
                    f"{'on ' if e['enabled'] else 'off'} {e['id']} {e['name']} {e['version']} [{e['type']}]"
                )
    elif a.live_cmd == "extension":
        e = live.set_extension(a.id, a.enable, a.browser, a.data_dir)
        print(f"{e['name']}: {'enabled' if e['enabled'] else 'disabled'}")


def cmd_policy(a):
    body, path = policy.build(a.browser, a.force, a.block)
    print(json.dumps(body, indent=2))
    print(f"install as root at {path} (e.g. sudo install -D -m 644 FILE {path})", file=sys.stderr)


def cmd_mcp(a):
    try:
        from tabwright import mcp_server
    except ImportError:
        raise SystemExit("mcp not installed: pip install 'tabwright[agent]'") from None
    mcp_server.main()


def cmd_recent(a):
    import time

    from tabwright import usage

    now = int(time.time() * 1000)
    q = (a.text or "").casefold()
    pages = usage.fold(usage.events(live.key(a.browser, a.data_dir)), now)
    rows = sorted(
        (p for p in pages.values() if p.closed and (q in p.address.casefold() or q in p.title.casefold())),
        key=lambda p: -p.closed,
    )[: a.limit]
    if a.json:
        print(
            json.dumps(
                [{"url": p.address, "title": p.title, "group": p.group, "closed": p.closed} for p in rows],
                indent=2,
                ensure_ascii=False,
            )
        )
        return
    for p in rows:
        g = f"[{p.group['title']}]" if p.group else "(loose)"
        print(f"{tools.ago(p.closed, now):>9}  {g}  {p.title[:60]} | {p.address[:90]}")


def cmd_tools(a):
    for t in tools.REGISTRY.values():
        print(
            f"{t.name:22s} {'transform' if t.transform else 'report   '}  {','.join(t.scopes):28s} {t.help}"
        )


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="tabwright", description=__doc__.splitlines()[0])
    ap.add_argument("--version", action="version", version=f"tabwright {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list", help="show windows, groups and tabs")
    _source(p)
    p.add_argument("--tabs", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("path", nargs="?", help="show only this node: a path or a group:/tab: selector")
    p.set_defaults(fn=cmd_list)

    p = sub.add_parser("drop", help="remove a window (w0), group (w0/g1) or tab (w0/t3, w0/g1/t0)")
    _source(p)
    _sink(p)
    p.add_argument("path")
    p.add_argument("--rescue-to", help="window to receive tabs whose URL exists nowhere else")
    p.set_defaults(fn=cmd_drop)

    p = sub.add_parser("save", help="save the session, or the node at PATH, as a named set")
    _source(p)
    p.add_argument("name")
    p.add_argument("path", nargs="?")
    p.add_argument("--force", action="store_true", help="replace an existing set of that name")
    p.set_defaults(fn=cmd_save)

    p = sub.add_parser("library", help="list named sets")
    p.set_defaults(fn=cmd_library)

    p = sub.add_parser("show", help="print a named set")
    p.add_argument("name")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_show)

    p = sub.add_parser("compose", help="build a session from named sets")
    _source(p)
    _sink(p)
    p.add_argument("names", nargs="+")
    p.add_argument("--separate", action="store_true", help="one window per group/tab set")
    p.set_defaults(fn=cmd_compose)

    p = sub.add_parser(
        "open", help="open named sets as new window(s) in the running browser, changing nothing else"
    )
    p.add_argument("--browser", "-b", default="brave")
    p.add_argument("--data-dir", type=Path)
    p.add_argument("names", nargs="+")
    p.add_argument("--separate", action="store_true", help="one window per group/tab set")
    p.add_argument("--dry-run", action="store_true", help="show what would open, open nothing")
    p.set_defaults(fn=cmd_open)

    p = sub.add_parser("new-set", help="save a named set made from URLs: a group or a window")
    p.add_argument("name")
    kind = p.add_mutually_exclusive_group(required=True)
    kind.add_argument("--group", metavar="TITLE", help="make a group with this title")
    kind.add_argument("--window", action="store_true", help="make a window of loose tabs")
    p.add_argument("--color", choices=model.GROUP_COLORS, default="grey", help="group colour")
    p.add_argument("--collapsed", action="store_true", help="group starts collapsed")
    p.add_argument("--force", action="store_true", help="replace an existing set of that name")
    p.add_argument("urls", nargs="+", metavar="URL", help="URLs, or - to read one per line from stdin")
    p.set_defaults(fn=cmd_new_set)

    p = sub.add_parser("move", help="move a tab or group (SRC) into a window or group (DST)")
    _source(p)
    _sink(p)
    p.add_argument("src")
    p.add_argument("dst")
    pos = p.add_mutually_exclusive_group()
    pos.add_argument("--index", type=int, help="position inside DST (default: end)")
    pos.add_argument("--before", metavar="PATH", help="insert in front of this node of DST")
    p.set_defaults(fn=cmd_move)

    p = sub.add_parser("color", help="colour a group, or a tab (wrapped in a one-tab group)")
    _source(p)
    _sink(p)
    p.add_argument("path")
    p.add_argument("color", choices=model.GROUP_COLORS)
    p.set_defaults(fn=cmd_color)

    p = sub.add_parser("schema", help="print the model JSON Schema and the command contract")
    p.set_defaults(fn=cmd_schema)

    p = sub.add_parser("rename", help="rename a named set")
    p.add_argument("old")
    p.add_argument("new")
    p.set_defaults(fn=lambda a: library.rename(a.old, a.new))

    p = sub.add_parser("delete", help="delete a named set")
    p.add_argument("name")
    p.set_defaults(fn=lambda a: library.delete(a.name))

    p = sub.add_parser(
        "recent", help="list recently closed pages and the group each was last in, newest first"
    )
    p.add_argument("--browser", "-b", default="brave")
    p.add_argument("--data-dir", type=Path, help="Chromium user data dir (its own usage log)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("text", nargs="?", help="only pages whose URL or title contains this")
    p.set_defaults(fn=cmd_recent)

    p = sub.add_parser("tools", help="list tools with their scopes")
    p.set_defaults(fn=cmd_tools)

    for t in tools.REGISTRY.values():
        p = sub.add_parser(t.name, help=f"{t.help} [{', '.join(t.scopes)}]")
        _source(p)
        if t.transform:
            _sink(p)
        else:
            p.add_argument("--json", action="store_true")
        for flag, kw in t.options.items():  # before the scope, so a positional option leads
            p.add_argument(flag, **kw)
        p.add_argument("path", nargs="?", help="scope node (default: whole session)")
        p.set_defaults(fn=cmd_tool)

    p = sub.add_parser(
        "push", help="write a session file unchanged to a sink (--live: into the running browser)"
    )
    _source(p)
    _sink(p)
    p.set_defaults(fn=cmd_push)

    p = sub.add_parser("live", help="companion-extension bridge: install, status, extensions")
    lsub = p.add_subparsers(dest="live_cmd", required=True)
    for name, h in [
        ("install", "write the native messaging host manifest for --browser"),
        ("status", "ping the companion extension"),
        ("extensions", "list installed extensions"),
        ("extension", "enable or disable an extension by id"),
    ]:
        lp = lsub.add_parser(name, help=h)
        _source(lp)
        lp.set_defaults(fn=cmd_live)
        if name == "extensions":
            lp.add_argument("--json", action="store_true")
        if name == "extension":
            lp.add_argument("id")
            g = lp.add_mutually_exclusive_group(required=True)
            g.add_argument("--enable", dest="enable", action="store_true")
            g.add_argument("--disable", dest="enable", action="store_false")

    p = sub.add_parser("policy", help="print a managed-policy file that force-installs or blocks extensions")
    p.add_argument("--browser", "-b", default="brave")
    p.add_argument("--force", action="append", default=[], metavar="ID", help="force-install this extension")
    p.add_argument("--block", action="append", default=[], metavar="ID", help="block this extension")
    p.set_defaults(fn=cmd_policy)

    p = sub.add_parser(
        "mcp", help="serve the CLI over the Model Context Protocol on stdio (needs the agent extra)"
    )
    p.set_defaults(fn=cmd_mcp)

    p = sub.add_parser(
        "gui",
        help="open the desktop GUI (needs the gui extra); `gui get` and `gui stage FILE|-` talk to a running one",
    )
    p.add_argument("action", nargs="?", choices=["get", "stage"])
    p.add_argument("file", nargs="?", help="with stage: a model-JSON session file, or - for stdin")
    p.add_argument("--json", action="store_true", help="with get: print the model JSON")
    p.add_argument("--note", default="", help="with stage: a line shown in the GUI's status bar")
    p.set_defaults(fn=cmd_gui)

    p = sub.add_parser("stop", help="stop the browser")
    _source(p)
    p.add_argument("--force", action="store_true", help="SIGKILL: leave session files exactly as on disk")
    p.set_defaults(fn=cmd_stop)

    p = sub.add_parser("start", help="start the browser")
    _source(p)
    p.add_argument("args", nargs="*")
    p.set_defaults(fn=cmd_start)

    return ap


def main(argv=None) -> None:
    a = build_parser().parse_args(argv)
    try:
        a.fn(a)
        sys.stdout.flush()  # output still in the buffer would otherwise fail at exit, past this handler
    except KeyError as e:
        raise SystemExit(f"no such node: {e.args[0]}") from None
    except BrokenPipeError:
        # The reader stopped early (head, a pager that quit): exit quietly, as Unix tools do.
        # Point stdout at devnull so the interpreter's final flush cannot raise again.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
