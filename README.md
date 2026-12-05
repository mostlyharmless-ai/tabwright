# tabwright

Browser session manager. Windows, tab groups, tabs (and, soon, extensions) as a
browser-neutral model you can inspect, edit, save as named sets, recompose and
write back, from a CLI, a desktop GUI, or an agent.

Status: Phase 2. Chromium family (Brave, Chrome, Chromium, Edge, Vivaldi) offline
session read and write, process control, a CLI, a tool registry with starter tools,
a library of named sets, and a PySide6 desktop GUI. Firefox and the live companion
extension are planned; see `docs/PLAN.md`.

## Install

```sh
uv tool install git+https://github.com/mostlyharmless-ai/tabwright
# or, in a checkout
uv sync && uv run tabwright --help
```

## Use

```sh
tabwright list -b brave --tabs                  # tree of the live profile's newest session
tabwright stop -b brave --force                 # SIGKILL when hung: session files stay as on disk
tabwright drop w3 --rescue-to w0 --apply        # remove a window, keep its unique tabs, write back
tabwright start -b brave                        # browser offers to restore the edited session
tabwright save work w0/g2                       # save a group as a named set
tabwright compose work notes research --apply   # new session from three named sets
tabwright list --json                           # the model, for scripts and agents
```

Node paths: `w0` window, `w0/g2` item 2 of window 0 (a group), `w0/g2/t1` tab in a
group, `w0/t5` fifth tab of the window counting through groups.

Every command that produces a session accepts `--json`, `--out FILE` (SNSS),
`--apply` (into the stopped browser's profile) or `--dry-run`.

## Tools

Each tool is a subcommand that takes an optional scope path (default: the whole
session) and refuses scopes it does not apply to. `tabwright tools` lists them.

| Tool | Kind | Scopes |
|---|---|---|
| `find-duplicates` | report | session, window, group |
| `stats` | report | session, window, group |
| `export --format md\|urls` | report | session, window, group, tab |
| `check-urls --timeout --workers` | report | session, window, group, tab |
| `dedupe` | transform | session, window, group |
| `strip-tracking-params` | transform | session, window, group, tab |
| `sort --by domain\|title\|url` | transform | session, window, group |
| `group-by-domain --min N` | transform | session, window |
| `move SRC DST` | transform | tab or group into window or group |
| `drop PATH [--rescue-to W]` | transform | window, group, tab |

```sh
tabwright find-duplicates w2 --json
tabwright dedupe w2 --dry-run                   # shows what would change, writes nothing
tabwright check-urls w0/g3                      # dead and redirected URLs in one group
tabwright export w1 > vercel-tabs.md
```

Reports print as JSON with `--json`; transforms print their report to stderr and
the resulting session through the chosen sink. Adding a tool is one decorated
function in `tools.py`; the CLI, scope checks and help text follow from the registry.

Library: `save NAME [PATH]`, `library`, `show NAME`, `rename OLD NEW`, `delete NAME`,
`compose NAME... [--separate]`.

## GUI

```sh
uv sync --extra gui && uv run tabwright gui     # or: pip install 'tabwright[gui]'
```

A tree of windows, groups and tabs over the same model. Drag and drop moves tabs
between windows and groups and groups between windows; illegal drops are refused.
Right-click shows the tools that apply to the selected node kind, plus rename,
group, ungroup, drop and new window. The top row selects browser and profile, shows
whether it is running, and offers stop, forced stop, start, and apply (enabled only
while the browser is stopped). The library pane saves the selection as a named set
and loads sets into the selection. Reports appear in the pane below the tree.

## How the write path works

Chromium offers no CLI or DevTools route to tab groups, so tabwright edits the
`Session_*` SNSS file with the browser stopped, then marks the profile as crashed
so the browser offers to restore on next launch. A forced stop leaves the files
exactly as on disk; a graceful stop lets the browser rewrite them first.

## Model

```json
{"kind": "session", "browser": "brave", "windows": [
  {"kind": "window", "items": [
    {"kind": "tab", "url": "...", "title": "...", "pinned": false, "active": true, "extra": {}},
    {"kind": "group", "title": "work", "color": "blue", "collapsed": true, "tabs": [...], "extra": {}}
  ], "extra": {}}
], "extra": {}}
```

`extra` carries browser-specific identifiers; the model ignores it.

## License

MIT.
