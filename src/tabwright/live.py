"""Live path: talk to the companion extension through the native messaging host.

The browser launches ``tabwright.native_host`` when the extension connects; the host
listens on a Unix socket and relays one JSON request per connection to the extension.
This module is the client side plus the installer for the host manifest.
"""

from __future__ import annotations

import bisect
import hashlib
import json
import os
import socket
import stat
import sys
from collections import defaultdict
from importlib import resources
from pathlib import Path

from tabwright import adapters, model
from tabwright.adapters import chromium, firefox

HOST_NAME = "com.mostlyharmless.tabwright"
GECKO_ID = "tabwright@mostlyharmless.ai"


def extension_dir() -> Path:
    return Path(str(resources.files("tabwright") / "extension"))


def extension_id() -> str:
    """Chromium derives an unpacked extension's id from the manifest ``key`` (SPKI DER, sha256, a-p)."""
    import base64

    key = json.loads((extension_dir() / "manifest.json").read_text())["key"]
    digest = hashlib.sha256(base64.b64decode(key)).hexdigest()[:32]
    return "".join(chr(ord("a") + int(c, 16)) for c in digest)


def key(browser: str, data_dir: Path | None) -> str:
    """One host, socket and wrapper per browser user-data-dir."""
    if data_dir is None:
        return browser
    return f"{browser}-{hashlib.sha1(str(Path(data_dir).resolve()).encode()).hexdigest()[:8]}"


def socket_path(browser: str, data_dir: Path | None = None) -> Path:
    if p := os.environ.get("TABWRIGHT_SOCKET"):
        return Path(p)
    run = Path(os.environ.get("XDG_RUNTIME_DIR", f"/tmp/tabwright-{os.getuid()}"))
    return run / "tabwright" / f"{key(browser, data_dir)}.sock"


def request(op: str, browser: str = "brave", data_dir: Path | None = None, timeout: float = 60, **params):
    path = socket_path(browser, data_dir)
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(timeout)
    try:
        s.connect(str(path))
    except OSError as e:
        raise SystemExit(
            f"no live bridge at {path} ({e.strerror}); is {browser} running with the companion "
            "extension loaded? see `tabwright live install`"
        ) from None
    with s, s.makefile("rwb") as f:
        f.write(json.dumps({"op": op, **params}).encode() + b"\n")
        f.flush()
        line = f.readline()
    if not line:
        raise SystemExit("live bridge closed the connection without a reply")
    reply = json.loads(line)
    if not reply.get("ok"):
        raise SystemExit(f"browser refused {op}: {reply.get('error')}")
    return reply["result"]


def _id(t: model.Tab):
    return t.extra.get("tabId")


def snapshot(browser: str = "brave", data_dir: Path | None = None) -> model.Session:
    s = model.from_dict(request("snapshot", browser, data_dir))
    s.browser = browser
    s.extra["usage_key"] = key(browser, data_dir)  # which usage log is this browser's
    # The tabs this snapshot saw: apply refuses to close a tab that is not among them.
    s.extra["seen"] = [_id(t) for t in s.tabs()]
    return s


def _lis(seq: list[int]) -> int:
    """Length of the longest increasing subsequence: the tabs that can stay put."""
    tails: list[int] = []
    for x in seq:
        i = bisect.bisect_left(tails, x)
        tails[i : i + 1] = [x]
    return len(tails)


def change(session: model.Session, now: model.Session) -> dict:
    """What applying ``session`` would do to the running browser ``now``, matched by tab id
    exactly as the extension matches: close, open, the closes the session never saw, and moves.
    ``regroup`` counts kept tabs that change window or group; ``reorder`` the fewest of the
    other kept tabs that must move for each window's strip order to match, which catches a group
    moved past loose tabs as well as a reorder inside a group (a tab merely shifted by others
    leaving or arriving is neither); ``move`` is their sum."""
    live_ids = {_id(t): t for t in now.tabs()}
    kept = {_id(t) for t in session.tabs()} & live_ids.keys()
    seen = set(session.extra.get("seen", []))

    def brief(tabs):
        return [{"title": t.title, "url": t.url} for t in tabs]

    def places(s: model.Session) -> dict:
        """tab id -> (container, position in strip order). A container is a window (by id, or
        by index when new) and, for a grouped tab, its group (by id, or by title when new)."""
        out, pos = {}, 0
        for wi, w in enumerate(s.windows):
            win = w.extra["windowId"] if w.extra.get("windowId") is not None else ("new", wi)
            for it in w.items:
                group = None
                if isinstance(it, model.Group):  # an id of 0 is an id: test for absence, not truth
                    group = (
                        it.extra["groupId"] if it.extra.get("groupId") is not None else ("title", it.title)
                    )
                for t in it.tabs if isinstance(it, model.Group) else [it]:
                    if _id(t) in kept:
                        out[_id(t)] = ((win, group), pos)
                    pos += 1
        return out

    was, will = places(now), places(session)
    stay = defaultdict(list)  # window -> old positions of its tabs that keep their container, in new order
    for i in sorted(kept, key=lambda i: will[i][1]):
        if was[i][0] == will[i][0]:
            stay[will[i][0][0]].append(was[i][1])
    regroup = sum(was[i][0] != will[i][0] for i in kept)
    reorder = sum(len(seq) - _lis(seq) for seq in stay.values())
    closing = [t for i, t in live_ids.items() if i not in kept]
    return {
        "close": brief(closing),
        "open": brief(t for t in session.tabs() if _id(t) not in kept),
        "move": regroup + reorder,
        "regroup": regroup,
        "reorder": reorder,
        "unseen": brief(t for t in closing if _id(t) not in seen),
    }


def apply(
    session: model.Session, browser: str = "brave", data_dir: Path | None = None, replace: bool = False
) -> model.Session:
    """Reconcile the running browser to ``session``. Refused when that would close a tab the
    session's source snapshot never saw, unless ``replace`` says closing them is intended."""
    unseen = change(session, snapshot(browser, data_dir))["unseen"]
    if unseen and not replace:
        why = (
            "the browser changed since the snapshot; read it again and redo the edit"
            if "seen" in session.extra
            else "this session was not read from the running browser (a file, a named set or compose)"
        )
        raise SystemExit(
            f"refused: applying would close {len(unseen)} open tab(s) this session never saw: {why}. "
            "Pass --replace if closing them is intended."
        )
    # The companion (0.1.2+, `guard` in its ping) repeats the check on the tabs it is about to act on, which closes
    # the gap between the snapshot above and the apply; an older one ignores `replace`.
    s = model.from_dict(
        request("apply", browser, data_dir, timeout=600, session=model.to_dict(session), replace=replace)
    )
    s.browser = browser
    s.extra["seen"] = [_id(t) for t in s.tabs()]
    return s


def open_windows(windows: list[model.Window], browser: str = "brave", data_dir: Path | None = None) -> dict:
    """Append windows to the running browser through the companion (0.1.4+), touching nothing that
    exists. Returns {windows, tabs, groups}. An older companion refuses the request."""
    after = request("open", browser, data_dir, timeout=600, windows=[model.to_dict(w) for w in windows])
    return after["extra"]["opened"]


def extensions(browser: str = "brave", data_dir: Path | None = None) -> list[dict]:
    return request("extensions", browser, data_dir)


def set_extension(ext_id: str, enabled: bool, browser: str = "brave", data_dir: Path | None = None) -> dict:
    return request("set_extension", browser, data_dir, ext=ext_id, enabled=enabled)


def install(browser: str = "brave") -> tuple[Path, Path]:
    """Write the host wrapper and the browser's native-messaging manifest; returns both paths.

    Chromium reads manifests from the *default* user data dir even when launched with
    ``--user-data-dir``, so one manifest per browser serves every profile and data dir; the
    host works out which data dir it belongs to from its parent process (``native_host``).
    """
    adapters.get(browser)
    share = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "tabwright"
    share.mkdir(parents=True, exist_ok=True)
    wrapper = share / f"host-{browser}"
    wrapper.write_text(f"#!/bin/sh\nexec {_q(sys.executable)} -m tabwright.native_host {browser}\n")
    wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    body = {"name": HOST_NAME, "description": "tabwright live bridge", "path": str(wrapper), "type": "stdio"}
    if browser in firefox.BROWSERS:
        # Firefox (deb, snap via the WebExtensions portal, Tor Browser) reads the user-level dir
        hosts = Path.home() / ".mozilla/native-messaging-hosts"
        body["allowed_extensions"] = [GECKO_ID]
    else:
        hosts = chromium.user_data_dir(browser) / "NativeMessagingHosts"
        body["allowed_origins"] = [f"chrome-extension://{extension_id()}/"]
    hosts.mkdir(parents=True, exist_ok=True)
    manifest = hosts / f"{HOST_NAME}.json"
    manifest.write_text(json.dumps(body, indent=2) + "\n")
    return wrapper, manifest


def _q(s: str) -> str:
    import shlex

    return shlex.quote(s)
