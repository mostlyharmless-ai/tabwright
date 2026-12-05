"""Live path: talk to the companion extension through the native messaging host.

The browser launches ``tabwright.native_host`` when the extension connects; the host
listens on a Unix socket and relays one JSON request per connection to the extension.
This module is the client side plus the installer for the host manifest.
"""

from __future__ import annotations

import hashlib
import json
import os
import socket
import stat
import sys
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


def snapshot(browser: str = "brave", data_dir: Path | None = None) -> model.Session:
    s = model.from_dict(request("snapshot", browser, data_dir))
    s.browser = browser
    return s


def apply(session: model.Session, browser: str = "brave", data_dir: Path | None = None) -> model.Session:
    s = model.from_dict(request("apply", browser, data_dir, timeout=600, session=model.to_dict(session)))
    s.browser = browser
    return s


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
