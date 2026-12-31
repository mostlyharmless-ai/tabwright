"""The GUI's agent port: a local socket on which a running ``tabwright gui`` answers two
requests, one JSON line each way. ``get`` returns the main tree as model JSON, tab ids kept, so
an edit of it can be applied live. ``stage`` replaces the main tree with a proposed session,
after keeping the current one for the GUI's Undo staging. The port never writes to a browser,
a profile or the library: applying stays the human's button. This module has no Qt
dependency; the server half lives in ``gui.py``."""

from __future__ import annotations

import json
import os
import socket
import tempfile
from pathlib import Path


def socket_path() -> Path:
    """Where the GUI listens: $TABWRIGHT_GUI_SOCKET, else a per-user path in the runtime dir."""
    if p := os.environ.get("TABWRIGHT_GUI_SOCKET"):
        return Path(p)
    base = os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()
    return Path(base) / f"tabwright-gui-{os.getuid()}.sock"


def request(msg: dict, path: Path | None = None, timeout: float = 30.0) -> dict:
    """Send one request to the running GUI and return its reply; SystemExit when none listens
    or the GUI refuses."""
    p = path or socket_path()
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect(str(p))
    except OSError:
        s.close()
        raise SystemExit(
            f"no tabwright gui is listening on {p}: start one with `tabwright gui` "
            "(a GUI that could not open its port shows 'agent port off')"
        ) from None
    with s:
        s.sendall(json.dumps(msg).encode() + b"\n")
        buf = b""
        while not buf.endswith(b"\n"):
            chunk = s.recv(1 << 16)
            if not chunk:
                break
            buf += chunk
    if not buf:
        raise SystemExit("the tabwright gui closed the connection without a reply")
    reply = json.loads(buf)
    if not reply.get("ok"):
        raise SystemExit(f"tabwright gui refused: {reply.get('error')}")
    return reply
