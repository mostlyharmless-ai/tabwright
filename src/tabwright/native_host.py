"""Native messaging host: launched by the browser, relays socket requests to the extension.

Wire format on stdin/stdout: uint32 native-endian length + UTF-8 JSON (Chromium's native
messaging). On the Unix socket: one newline-terminated JSON request per connection, one
newline-terminated reply. Requests are served one at a time.
"""

from __future__ import annotations

import argparse
import json
import os
import select
import socket
import struct
import sys
from pathlib import Path

from tabwright import live, usage

LIMIT = 1_000_000  # Chromium rejects host->extension messages over 1 MB


def _exact(f, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = f.read(n - len(buf))
        if not chunk:
            break
        buf += chunk
    return buf


def read_msg(f):
    head = _exact(f, 4)
    if len(head) < 4:
        return None
    (n,) = struct.unpack("=I", head)
    return json.loads(_exact(f, n))


def write_msg(f, obj) -> None:
    data = json.dumps(obj).encode()
    if len(data) > LIMIT:
        raise ValueError(f"message of {len(data)} bytes exceeds the 1 MB native messaging limit")
    f.write(struct.pack("=I", len(data)) + data)
    f.flush()


def serve(path: Path, inp=None, out=None, log=None, ready=None, usage_key: str | None = None) -> None:
    # Unbuffered so select() on the fd never misses data a buffer already swallowed.
    inp = inp or open(sys.stdin.fileno(), "rb", buffering=0)  # noqa: SIM115
    out = out or sys.stdout.buffer
    log = log or (lambda *a: None)
    path.parent.mkdir(parents=True, exist_ok=True)
    srv = socket.socket(socket.AF_UNIX)
    try:
        srv.bind(str(path))
    except OSError:
        # A stale socket from a dead host, or a second profile of the same browser; see shortcut below.
        probe = socket.socket(socket.AF_UNIX)
        try:
            probe.connect(str(path))
        except OSError:
            path.unlink()
            srv.bind(str(path))
        else:
            # shortcut: one live profile per browser data dir, add per-profile sockets if that bites
            probe.close()
            log(f"{path} already served; exiting")
            return
    os.chmod(path, 0o600)
    srv.listen(8)
    log(f"listening on {path}")
    if ready:
        ready.set()

    def unsolicited(msg: dict) -> None:
        if "usage" in msg and usage_key:  # the companion's tab-usage events
            try:
                usage.append(usage_key, msg["usage"])
            except OSError as e:
                log(f"usage log write failed: {e!r}")
        else:
            log(f"unsolicited from extension: {msg}")

    seq = 0
    try:
        while True:
            ready, _, _ = select.select([inp, srv], [], [])
            if inp in ready:
                msg = read_msg(inp)
                if msg is None:
                    log("stdin closed; exiting")
                    return
                unsolicited(msg)
            if srv in ready:
                conn, _ = srv.accept()
                with conn, conn.makefile("rwb") as cf:
                    try:
                        req = json.loads(cf.readline() or b"{}")
                        seq += 1
                        write_msg(out, {**req, "id": seq})
                        while (reply := read_msg(inp)) is not None and reply.get("id") != seq:
                            unsolicited(reply)  # a usage event, or a stale reply
                        if reply is None:
                            cf.write(b'{"ok": false, "error": "browser disconnected"}\n')
                            cf.flush()
                            return
                        cf.write(json.dumps(reply).encode() + b"\n")
                    except Exception as e:  # noqa: BLE001 - keep serving after one bad request
                        log(f"request failed: {e!r}")
                        cf.write(json.dumps({"ok": False, "error": str(e)}).encode() + b"\n")
                    cf.flush()
    finally:
        srv.close()
        path.unlink(missing_ok=True)


def parent_data_dir() -> Path | None:
    """The browser that spawned us may run on a non-default ``--user-data-dir``; mirror its key."""
    import re

    try:
        cmd = Path(f"/proc/{os.getppid()}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
    except OSError:
        return None
    # shortcut: a data dir containing spaces is not recognised, revisit if anyone reports one
    m = re.search(r"--user-data-dir=(\S+)", cmd)
    return Path(m.group(1)) if m else None


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="tabwright.native_host")
    ap.add_argument("browser")
    ap.add_argument("--data-dir", type=Path)
    ap.add_argument("origin", nargs="*", help="extension origin and flags passed by the browser")
    a = ap.parse_args(argv)
    state = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "tabwright"
    state.mkdir(parents=True, exist_ok=True)
    with open(state / "host.log", "a") as lf:

        def log(s):
            lf.write(f"{os.getpid()} {s}\n")
            lf.flush()

        data_dir = a.data_dir or parent_data_dir()
        log(f"browser={a.browser} data_dir={data_dir}")
        serve(live.socket_path(a.browser, data_dir), log=log, usage_key=live.key(a.browser, data_dir))


if __name__ == "__main__":
    main()
