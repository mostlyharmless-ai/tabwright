"""MCP server: the CLI contract over the Model Context Protocol (stdio).

``run`` is the whole CLI (same arguments, same stdout/stderr split, same exit codes);
``snapshot`` and ``push`` are typed shortcuts for the two calls an agent makes most.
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

from tabwright import cli, model

server = MCPServer(
    "tabwright", instructions="Browser session manager; call `run` with tabwright CLI arguments."
)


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


@server.tool()
def run(args: list[str]) -> Result:
    """Run tabwright with CLI arguments, e.g. ["list", "--live", "--json"]. Returns code, stdout, stderr."""
    return _cli(args)


@server.tool()
def snapshot(
    browser: str = "brave", profile: str = "Default", live: bool = False, data_dir: str = ""
) -> SessionDoc:
    """Current session as model JSON: from the session file, or from the running browser with live=True."""
    argv = ["list", "-b", browser, "-p", profile, "--json", *(["--live"] if live else [])]
    if data_dir:
        argv += ["--data-dir", data_dir]
    r = _cli(argv)
    if r["code"]:
        raise RuntimeError(r["stderr"].strip())
    return json.loads(r["stdout"])


@server.tool()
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
