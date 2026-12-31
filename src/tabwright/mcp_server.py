"""MCP server: the CLI contract over the Model Context Protocol (stdio).

``run`` is the read-only part of the CLI (same arguments, same stdout/stderr split, same
exit codes); ``snapshot`` is the typed read. Anything that changes the browser, a profile,
the library, a process or an extension, or that reaches the network, goes through ``push``
or ``apply``, which carry the destructive annotation so a client can ask the human first.
The model schema is served as a resource. Needs the ``agent`` extra.
"""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
from pathlib import Path
from typing import Any, TypedDict

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from tabwright import cli, model, tools

server = MCPServer(
    "tabwright",
    instructions=(
        "A browser's windows, tab groups and tabs as editable data. Read the tabwright://schema "
        "resource first: it holds the model and the command contract, including node paths and the "
        "group:TITLE / tab:TEXT selectors. Name a group by its title when you talk about it. "
        "`run` is read-only: listings, `find`, reports, and transforms shown without being written, "
        'e.g. ["find", "--live", "TEXT"] or ["list", "--live", "group:TITLE"]. `snapshot` returns the '
        "whole session, from the running browser when the companion is connected. Changes go through "
        "`push` or `apply`, which are destructive: dry-run first (with a live target it lists the tabs "
        "that would close and open), show that to the human, and apply only on their word. A live "
        "apply closes every tab absent from the session; it is refused if that would close a tab the "
        "session never saw, in which case read again and redo the edit. `replace` overrides that "
        "refusal and needs the human's explicit word each time."
    ),
)

READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
DESTRUCTIVE = ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=True)

# Commands `run` serves. Fail closed: a command not listed here is refused until someone decides.
_READS = {"list", "schema", "tools", "library", "show", "policy", "recent"}
_SINKED = {"drop", "compose", "move", "color", "push"}  # read-only while no write sink is given
_BLOCKING = {"gui", "mcp"}  # would take over the server's process


def _parse(args: list[str]):
    """The CLI's own reading of ``args``, or None when it is a usage error."""
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        try:
            return cli.build_parser().parse_args(args)
        except SystemExit:
            return None


def _why_not_read(a) -> str | None:
    """Why ``run`` refuses the parsed command, or None when it only reads."""
    if a.cmd == "gui" and a.action:
        return None if a.action == "get" else "`gui stage` replaces the running GUI's tree"
    if a.cmd in _BLOCKING:
        return f"`{a.cmd}` would block this server"
    if a.cmd == "live":
        return None if a.live_cmd in ("status", "extensions") else f"`live {a.live_cmd}` changes the browser"
    t = tools.REGISTRY.get(a.cmd)
    if a.cmd == "check-urls":
        return "`check-urls` sends a request to every URL in scope"
    if not (a.cmd in _READS or a.cmd in _SINKED or t):
        return f"`{a.cmd}` changes a process, the library or the browser"
    if getattr(a, "apply", False) or getattr(a, "out", None) or (a.cmd == "push" and a.live):
        return "it writes (--apply, --out or push --live)"
    return None


class SessionDoc(TypedDict):
    """A session in the model shape; see the tabwright://schema resource."""

    kind: str
    browser: str
    windows: list[dict[str, Any]]
    extra: dict[str, Any]


class Result(TypedDict):
    code: int
    stdout: str
    stderr: str


def _cli(argv: list[str]) -> Result:
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            cli.main(argv)
        except SystemExit as e:  # argparse (2) and refusals (1 with a message)
            if isinstance(e.code, int):
                code = e.code
            else:
                code = 1
                err.write(f"{e.code}\n")
    return {"code": code, "stdout": out.getvalue(), "stderr": err.getvalue()}


@server.tool(annotations=READ_ONLY)
def run(args: list[str]) -> Result:
    """Run a read-only tabwright command, e.g. ["list", "--live", "--json"]. Returns code, stdout, stderr.

    Refused with code 1: anything that writes (--apply, --out, push --live), controls a process
    (stop, start), changes the library (save, rename, delete) or an extension, reaches the
    network (check-urls), or would block the server (gui, mcp). Use `apply` for those.
    """
    a = _parse(args)
    why = _why_not_read(a) if a else None  # a usage error is reported by the CLI as it always is
    if why:
        return {"code": 1, "stdout": "", "stderr": f"run is read-only: {why}. Use the `apply` tool.\n"}
    return _cli(args)


@server.tool(annotations=DESTRUCTIVE)
def apply(args: list[str]) -> Result:
    """Run a tabwright command that changes something: a write to the running browser or a
    profile, stop/start, a library change, an extension toggle, or check-urls (which requests
    every URL in scope). Dry-run first and act only on the human's word. Returns code, stdout, stderr."""
    a = _parse(args)  # the parsed command, not the first word: `-- gui` is still `gui`
    if a and a.cmd in _BLOCKING and not (a.cmd == "gui" and a.action):
        return {"code": 1, "stdout": "", "stderr": f"`{a.cmd}` would block this server\n"}
    if a and a.cmd == "gui" and a.action == "stage" and a.file == "-":
        return {
            "code": 1,
            "stdout": "",
            "stderr": "`gui stage -` would read this server's stdin: give a file\n",
        }
    return _cli(args)


@server.tool(annotations=READ_ONLY)
def snapshot(
    browser: str = "brave", profile: str = "Default", live: bool | None = None, data_dir: str = ""
) -> SessionDoc:
    """Current session as model JSON. By default from the running browser when the companion is
    connected, else from the session file; live=True or False forces one. `extra.source` says
    which ("live" or "file"): only a live snapshot can be edited and pushed back live."""
    base = ["list", "-b", browser, "-p", profile, "--json", *(["--data-dir", data_dir] if data_dir else [])]
    r = _cli([*base, "--live"]) if live is not False else None
    if r and r["code"] and live is None and "no live bridge" in r["stderr"]:
        r = None  # no companion connected: fall back to the session file
    source = "live" if r else "file"
    r = r or _cli(base)
    if r["code"]:
        raise RuntimeError(r["stderr"].strip())
    doc = json.loads(r["stdout"])
    doc["extra"]["source"] = source
    return doc


@server.tool(annotations=DESTRUCTIVE)
def push(
    session: dict,
    browser: str = "brave",
    profile: str = "Default",
    live: bool = False,
    data_dir: str = "",
    dry_run: bool = False,
    replace: bool = False,
) -> Result:
    """Write a model-JSON session: into the running browser (live=True) or the stopped browser's profile.

    A live push is refused (code 1) if it would close a tab the session never saw: one opened
    since the live snapshot, or any open tab when the session was not read live. dry_run with
    live lists what would close and open. replace=True closes those tabs too: only on the
    human's word.
    """
    model.from_dict(session)  # validate shape before touching anything
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        f.write(json.dumps(session))
    try:
        argv = ["push", "-f", f.name, "-b", browser, "-p", profile, "--live" if live else "--apply"]
        if data_dir:
            argv += ["--data-dir", data_dir]
        if dry_run:
            argv.append("--dry-run")
        if replace:
            argv.append("--replace")
        return _cli(argv)
    finally:
        Path(f.name).unlink(missing_ok=True)


@server.resource("tabwright://schema", mime_type="application/json")
def schema() -> str:
    """Model JSON Schema and command contract (same as `tabwright schema`)."""
    return _cli(["schema"])["stdout"]


def main() -> None:
    server.run()
