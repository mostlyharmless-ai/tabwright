"""Firefox-family adapter (Firefox, Tor Browser): sessionstore read/write, process control.

Session files are mozlz4 (``mozLz40\\0`` + u32 size + one LZ4 block) around JSON.
Clean exit leaves ``sessionstore.jsonlz4`` in the profile; while running (or after a
crash) ``sessionstore-backups/recovery.jsonlz4`` is newer. Apply writes both, with
``sessionCheckpoints.json`` left in the crashed shape so Firefox restores on launch
regardless of its startup-page setting. Tor Browser keeps no session on disk.
"""

from __future__ import annotations

import configparser
import json
import os
import signal
import subprocess
import time
from pathlib import Path

from tabwright.model import Group, Session, Tab, Window

HOME = Path.home()
TOR_ROOT = HOME / ".local/share/torbrowser/tbb/x86_64/tor-browser/Browser"
# name -> (profile roots holding profiles.ini, binaries)
BROWSERS = {
    "firefox": (
        [HOME / ".mozilla/firefox", HOME / "snap/firefox/common/.mozilla/firefox"],
        ["firefox", "firefox-esr", "firefox-bin"],
    ),
    "tor": (
        [TOR_ROOT / "TorBrowser/Data/Browser"],
        [str(TOR_ROOT / "start-tor-browser"), "torbrowser-launcher"],
    ),
}
COLORS = {"gray": "grey"}  # Firefox name -> model name; everything else matches
MAGIC = b"mozLz40\0"
CRASHED_CHECKPOINTS = {
    "profile-after-change": True,
    "final-ui-startup": True,
    "sessionstore-windows-restored": True,
}


# ----------------------------------------------------------------- mozlz4
def lz4_decompress(src: bytes) -> bytes:
    out = bytearray()
    i, n = 0, len(src)
    while i < n:
        token = src[i]
        i += 1
        lit = token >> 4
        if lit == 15:
            while True:
                x = src[i]
                i += 1
                lit += x
                if x != 255:
                    break
        out += src[i : i + lit]
        i += lit
        if i >= n:
            break
        off = src[i] | src[i + 1] << 8
        i += 2
        ml = token & 15
        if ml == 15:
            while True:
                x = src[i]
                i += 1
                ml += x
                if x != 255:
                    break
        ml += 4
        start = len(out) - off
        for k in range(ml):  # overlapping copies must go byte by byte
            out.append(out[start + k])
    return bytes(out)


def lz4_compress(data: bytes) -> bytes:
    """Literal-only LZ4 block: valid for every decoder, no size reduction (session files are small)."""
    n = len(data)
    if n == 0:
        return b"\0"
    head = bytearray([0xF0]) if n >= 15 else bytearray([n << 4])
    if n >= 15:
        rest = n - 15
        while rest >= 255:
            head.append(255)
            rest -= 255
        head.append(rest)
    return bytes(head) + data


def mozlz4_read(path: Path) -> dict:
    raw = path.read_bytes()
    if raw[:8] != MAGIC:
        raise SystemExit(f"{path} is not a mozlz4 file")
    return json.loads(lz4_decompress(raw[12:]))


def mozlz4_write(path: Path, data: dict) -> None:
    body = json.dumps(data, separators=(",", ":")).encode()
    path.write_bytes(MAGIC + len(body).to_bytes(4, "little") + lz4_compress(body))


# ----------------------------------------------------------------- profiles
def profile_dir(browser: str, profile: str = "Default", data_dir: Path | None = None) -> Path:
    """``data_dir`` is an explicit profile directory; otherwise resolve ``profile`` (a name, or
    "Default" for the default-marked one) through profiles.ini in the known roots."""
    if data_dir:
        return Path(data_dir)
    for root in BROWSERS[browser][0]:
        ini = root / "profiles.ini"
        if not ini.exists():
            continue
        cp = configparser.ConfigParser()
        cp.read(ini)
        sections = [cp[s] for s in cp.sections() if s.startswith("Profile")]
        for s in sections:
            if (profile == "Default" and s.get("Default") == "1") or s.get("Name") == profile:
                p = Path(s["Path"])
                return root / p if s.get("IsRelative", "1") == "1" else p
        if profile == "Default" and sections:
            s = sections[0]
            return root / s["Path"] if s.get("IsRelative", "1") == "1" else Path(s["Path"])
    raise SystemExit(f"no {browser} profile {profile!r} found under {[str(r) for r in BROWSERS[browser][0]]}")


def session_file(pdir: Path) -> Path:
    recovery = pdir / "sessionstore-backups/recovery.jsonlz4"
    clean = pdir / "sessionstore.jsonlz4"
    for p in (recovery, clean, pdir / "sessionstore-backups/previous.jsonlz4"):
        if p.exists():
            return p
    hint = " (Tor Browser keeps no session on disk; use --live)" if "tor-browser" in str(pdir) else ""
    raise SystemExit(f"no session file in {pdir}{hint}")


# ----------------------------------------------------------------- model <-> sessionstore
def parse(d: dict, browser: str = "") -> Session:
    s = Session(browser=browser, extra={"sessionstore": {k: v for k, v in d.items() if k != "windows"}})
    for w in d.get("windows", []):
        geo_keys = ("screenX", "screenY", "width", "height", "sizemode")
        win = Window(extra={k: v for k, v in w.items() if k not in ("tabs", "groups", "selected", *geo_keys)})
        if any(k in w for k in geo_keys):
            win.geometry = {
                "x": w.get("screenX", 0),
                "y": w.get("screenY", 0),
                "width": w.get("width", 1280),
                "height": w.get("height", 800),
                "state": w.get("sizemode", "normal"),
            }
        groups = {g["id"]: g for g in w.get("groups", [])}
        sel = w.get("selected", 1) - 1
        for i, t in enumerate(w.get("tabs", [])):
            entries = t.get("entries", [])
            cur = entries[min(max(t.get("index", 1), 1), len(entries)) - 1] if entries else {}
            tab = Tab(
                url=cur.get("url", ""),
                title=cur.get("title", ""),
                pinned=bool(t.get("pinned")),
                active=i == sel,
                extra={k: v for k, v in t.items() if k not in ("pinned", "groupId")},
            )
            gid = t.get("groupId")
            if gid is not None:
                last = win.items[-1] if win.items else None
                if isinstance(last, Group) and last.extra.get("id") == gid:
                    last.tabs.append(tab)
                else:
                    g = groups.get(gid, {})
                    win.items.append(
                        Group(
                            title=g.get("name", ""),
                            color=COLORS.get(g.get("color", "grey"), g.get("color", "grey")),
                            collapsed=bool(g.get("collapsed")),
                            tabs=[tab],
                            extra={**g, "id": gid},
                        )
                    )
            else:
                win.items.append(tab)
        s.windows.append(win)
    return s


def build(s: Session) -> dict:
    inv = {v: k for k, v in COLORS.items()}
    d = {"version": ["sessionrestore", 1], **s.extra.get("sessionstore", {}), "windows": []}
    d["session"] = {**d.get("session", {}), "recentCrashes": 0, "lastUpdate": int(time.time() * 1000)}
    for w in s.windows:
        tabs, groups, sel = [], [], 1
        for it in w.items:
            if isinstance(it, Group):
                gid = it.extra.get("id") or f"tw-{len(groups) + 1}"
                groups.append(
                    {
                        **it.extra,
                        "id": gid,
                        "name": it.title,
                        "color": inv.get(it.color, it.color),
                        "collapsed": it.collapsed,
                    }
                )
                members = [(t, gid) for t in it.tabs]
            else:
                members = [(it, None)]
            for t, gid in members:
                if t.active:
                    sel = len(tabs) + 1
                entry = {k: v for k, v in t.extra.items()}
                entries = entry.get("entries") or [{"url": t.url, "title": t.title}]
                idx = min(max(entry.get("index", 1), 1), len(entries))
                if entries[idx - 1].get("url") != t.url:  # model changed the URL: point at a fresh entry
                    entries, idx = [{"url": t.url, "title": t.title}], 1
                tab = {**entry, "entries": entries, "index": idx}
                if t.pinned:
                    tab["pinned"] = True
                if gid is not None:
                    tab["groupId"] = gid
                tabs.append(tab)
        geo = {}
        if w.geometry:
            g = w.geometry
            geo = {
                "screenX": g["x"],
                "screenY": g["y"],
                "width": g["width"],
                "height": g["height"],
                "sizemode": g["state"],
            }
        d["windows"].append({**w.extra, **geo, "tabs": tabs, "groups": groups, "selected": sel})
    d["selectedWindow"] = 1 if s.windows else 0
    return d


def read(path: Path, browser: str = "firefox") -> Session:
    return parse(mozlz4_read(path), browser)


def write_file(session: Session, path: Path) -> None:
    mozlz4_write(path, build(session))


def read_profile(browser: str, profile: str = "Default", data_dir: Path | None = None) -> Session:
    return read(session_file(profile_dir(browser, profile, data_dir)), browser)


def write(session: Session, pdir: Path) -> Path:
    """Write the session as both the clean and the recovery file and mark the checkpoints as
    an unfinished shutdown so Firefox restores it on launch; returns the recovery path."""
    data = build(session)
    (pdir / "sessionstore-backups").mkdir(parents=True, exist_ok=True)
    recovery = pdir / "sessionstore-backups/recovery.jsonlz4"
    mozlz4_write(recovery, data)
    mozlz4_write(pdir / "sessionstore.jsonlz4", data)
    (pdir / "sessionCheckpoints.json").write_text(json.dumps(CRASHED_CHECKPOINTS))
    return recovery


def apply(session: Session, browser: str, profile: str = "Default", data_dir: Path | None = None) -> Path:
    return write(session, profile_dir(browser, profile, data_dir))


# ----------------------------------------------------------------- processes
def pids(browser: str, data_dir: Path | None = None) -> list[int]:
    """Main Firefox processes; with ``data_dir`` only the one started on that profile dir."""
    out = []
    for p in Path("/proc").iterdir():
        if not p.name.isdigit():
            continue
        try:
            argv = (p / "cmdline").read_bytes().rstrip(b"\0").split(b"\0")
        except OSError:
            continue
        if not argv or os.path.basename(argv[0].decode(errors="replace")) not in (
            "firefox",
            "firefox-bin",
            "firefox-esr",
        ):
            continue
        if b"-contentproc" in argv:
            continue
        if browser == "tor" and b"tor-browser" not in argv[0]:
            continue
        if browser == "firefox" and b"tor-browser" in argv[0]:
            continue
        prof = next((argv[i + 1] for i, a in enumerate(argv[:-1]) if a in (b"-profile", b"--profile")), None)
        if data_dir is None or (
            prof is not None and Path(prof.decode()).resolve() == Path(data_dir).resolve()
        ):
            out.append(int(p.name))
    return out


def stop(browser: str, data_dir: Path | None = None, force: bool = False, timeout: float = 15) -> list[int]:
    ps = pids(browser, data_dir)
    for pid in ps:
        os.kill(pid, signal.SIGKILL if force else signal.SIGTERM)
    deadline = time.time() + timeout
    while time.time() < deadline and pids(browser, data_dir):
        time.sleep(0.2)
    for pid in pids(browser, data_dir):
        os.kill(pid, signal.SIGKILL)
    return ps


def start(browser: str, data_dir: Path | None = None, args: list[str] = ()) -> int:
    for b in BROWSERS[browser][1]:
        found = Path(b).exists() or any(
            (Path(d) / b).exists() for d in os.environ.get("PATH", "").split(os.pathsep)
        )
        if found:
            cmd = [b, *(["--profile", str(data_dir), "--no-remote"] if data_dir else []), *args]
            return subprocess.Popen(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True
            ).pid
    raise SystemExit(f"no binary found for {browser}: tried {BROWSERS[browser][1]}")
