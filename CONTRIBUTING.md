# Contributing

Issues and pull requests are welcome. Please keep the pieces you touch small and tested.

## Set up

```sh
git clone https://github.com/mostlyharmless-ai/tabwright && cd tabwright
uv sync --extra gui --extra agent
uv run pytest -q                 # add QT_QPA_PLATFORM=offscreen on a headless box
uv run ruff check src tests && uv run ruff format src tests
```

Never test writes against a profile you care about. Launch a scratch profile instead:

```sh
tabwright start -b brave --data-dir /tmp/tw-scratch -- --no-first-run https://example.com
tabwright start -b firefox --data-dir ~/snap/firefox/common/tw-scratch   # snaps cannot see /tmp
```

For live-bridge work, load `src/tabwright/extension` unpacked (Chromium) or as a temporary
add-on (Firefox) in that scratch browser. After editing `background.js`, reload the extension:
browsers cache the service worker.

## Where things live

| Path | What |
|---|---|
| `src/tabwright/model.py` | the browser-neutral model and its JSON Schema |
| `src/tabwright/adapters/` | one module per browser family: read, write, find, stop, start |
| `src/tabwright/tools.py` | the tool registry; a new tool is one decorated function |
| `src/tabwright/cli.py` | argparse front end; tools become subcommands automatically |
| `src/tabwright/gui.py` | PySide6 desktop GUI |
| `src/tabwright/gui_library.py` | the GUI's library pane: a view over the set files |
| `src/tabwright/usage.py` | the usage log: appended by the native host, read by the `usage` tool |
| `src/tabwright/gui_port.py` | the client of the GUI's agent port (`gui get`, `gui stage`); the server is in `gui.py` |
| `src/tabwright/library.py` | named sets: the one locked write path every writer uses |
| `src/tabwright/live.py`, `native_host.py`, `extension/` | the live bridge |
| `src/tabwright/mcp_server.py` | MCP server over the CLI contract |
| `docs/PLAN.md` | design, phases, what is verified and what is not |

## Adding a tool

```python
@tool("my-tool", ("window", "group"), transform=True, options={"--limit": {"type": int, "default": 5}})
def my_tool(node, limit=5, **_):
    ...
    return {"changed": n}
```

Reports are plain dicts. Transforms edit the node in place and return a report. The CLI and
the GUI context menu pick the new tool up without further wiring; over MCP, `run` serves it
as a report or a dry run, and `apply` runs it with a write sink.

## Compatibility promises

`tabwright list --json` output and `tabwright schema` are consumed by scripts and agents.
Every JSON document carries `schema_version` (`model.SCHEMA_VERSION`) on its top-level
object. A change to the model's JSON shape that an existing reader could misread raises
it, with a note in `docs/PLAN.md`, before it ships. Adding an optional key does not. A
reader refuses a document newer than it knows; one without the field predates versioning.

## Adding a browser

An adapter module exposes `read`, `read_profile`, `write_file`, `apply`, `pids`, `stop` and
`start`, and registers its browser names in `adapters/__init__.py`. Keep browser-specific
facts in each node's `extra` so they round-trip without the model learning about them.

## Releasing

1. Set the new version in `pyproject.toml`, `src/tabwright/__init__.py` and
   `src/tabwright/extension/manifest.json`, run `uv lock`, and turn the changelog's
   Unreleased notes into a dated section.
2. Open a pull request; merge it once CI and review pass.
3. Publish a GitHub release tagged `vX.Y.Z` with the changelog section as its notes.
   Publishing the release runs `.github/workflows/publish.yml`, which builds and uploads to
   PyPI by trusted publishing (no token).
4. Check the PyPI page: links in the README must be absolute, since PyPI cannot resolve
   paths relative to the repository.
