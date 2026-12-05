"""Chromium-family adapter: profile discovery, session read/write, process control.

Write path is offline: the browser must be stopped. ``apply`` writes a new
``Session_*`` file and marks the profile as crashed so the browser offers to
restore it on next launch (``exit_type`` lives in ``Preferences``, which is
not MAC-protected).
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import time
from pathlib import Path

from tabwright.adapters import snss
from tabwright.model import Session

# name -> (user data dir under ~/.config, binary names to try)
BROWSERS = {
    "brave": ("BraveSoftware/Brave-Browser", ["brave-browser", "brave-browser-stable", "brave"]),
    "chrome": ("google-chrome", ["google-chrome", "google-chrome-stable"]),
    "chromium": ("chromium", ["chromium", "chromium-browser"]),
    "edge": ("microsoft-edge", ["microsoft-edge", "microsoft-edge-stable"]),
    "vivaldi": ("vivaldi", ["vivaldi", "vivaldi-stable"]),
}
WINDOWS_EPOCH_OFFSET = 11644473600


def user_data_dir(browser: str) -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / BROWSERS[browser][0]


def sessions_dir(browser: str, profile: str = "Default", data_dir: Path | None = None) -> Path:
    return (data_dir or user_data_dir(browser)) / profile / "Sessions"


def newest_session_file(sdir: Path) -> Path:
    files = sorted(sdir.glob("Session_*"), key=lambda p: int(p.name.split("_")[1]))
    if not files:
        raise SystemExit(f"no Session_* files in {sdir}")
    return files[-1]


def read(path: Path, browser: str = "") -> Session:
    _, cmds = snss.read_commands(str(path))
    return snss.parse(cmds, browser=browser)


def chromium_timestamp() -> int:
    return int((time.time() + WINDOWS_EPOCH_OFFSET) * 1_000_000)


def write(session: Session, sdir: Path) -> Path:
    """Write ``session`` as a new, newest Session_* file in ``sdir``; returns its path."""
    sdir.mkdir(parents=True, exist_ok=True)
    out = sdir / f"Session_{chromium_timestamp()}"
    snss.write_commands(str(out), snss.build(session))
    return out


def write_file(session: Session, path: Path) -> None:
    snss.write_commands(str(path), snss.build(session))


def read_profile(browser: str, profile: str = "Default", data_dir: Path | None = None) -> Session:
    return read(newest_session_file(sessions_dir(browser, profile, data_dir)), browser=browser)


def apply(session: Session, browser: str, profile: str = "Default", data_dir: Path | None = None) -> Path:
    """Offline write: new Session_* file plus the crashed flag so the browser offers to restore."""
    sdir = sessions_dir(browser, profile, data_dir)
    out = write(session, sdir)
    mark_crashed(sdir.parent)
    return out


def mark_crashed(profile_dir: Path) -> None:
    pref = profile_dir / "Preferences"
    data = json.loads(pref.read_text()) if pref.exists() else {}
    data.setdefault("profile", {})["exit_type"] = "Crashed"
    pref.write_text(json.dumps(data))


def pids(browser: str, data_dir: Path | None = None) -> list[int]:
    """Main-process pids for ``browser`` using ``data_dir`` (the default dir when None)."""
    bins = BROWSERS[browser][1]
    out = []
    for p in Path("/proc").iterdir():
        if not p.name.isdigit():
            continue
        try:
            raw = (p / "cmdline").read_bytes().rstrip(b"\0")
        except OSError:
            continue
        # Chromium rewrites its cmdline as one space-joined string, so split on spaces when no NULs remain
        argv = raw.split(b"\0") if b"\0" in raw else raw.split(b" ")
        if not argv or not any(
            os.path.basename(argv[0].decode(errors="replace")) == b_ for b_ in bins + ["brave"]
        ):
            continue
        if any(a.startswith(b"--type=") for a in argv):
            continue  # child process
        udd = next((a.split(b"=", 1)[1].decode() for a in argv if a.startswith(b"--user-data-dir=")), None)
        if (data_dir is None and udd is None) or (data_dir is not None and udd == str(data_dir)):
            out.append(int(p.name))
    return out


def stop(browser: str, data_dir: Path | None = None, force: bool = False, timeout: float = 10) -> list[int]:
    """Stop the browser. Graceful SIGTERM rewrites the session file and clears the crash
    flag; ``force`` sends SIGKILL immediately, leaving session files exactly as on disk."""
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
        if any((Path(d) / b).exists() for d in os.environ.get("PATH", "").split(os.pathsep)):
            cmd = [b, *([f"--user-data-dir={data_dir}"] if data_dir else []), *args]
            return subprocess.Popen(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True
            ).pid
    raise SystemExit(f"no binary found for {browser}: tried {BROWSERS[browser][1]}")
