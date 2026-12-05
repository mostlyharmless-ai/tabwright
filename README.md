# tabwright

Browser session manager. Windows, tab groups, tabs (and, soon, extensions) as a
browser-neutral model you can inspect, edit, save as named sets, recompose and
write back, from a CLI, a desktop GUI, or an agent.

Status: Phase 4 complete. Chromium family (Brave, Chrome, Chromium, Edge, Vivaldi) and Firefox
family (Firefox, Tor Browser) offline session read and write, process control, a CLI,
a tool registry with starter tools, a library of named sets, a PySide6 desktop GUI, a
live path through a companion extension (snapshot and edit the running browser's
windows, groups and tabs; list or toggle its extensions), managed-policy output for
durable extension state, window geometry, group colour, positional move, a `schema`
command and an MCP server. See `docs/PLAN.md` for what is verified and what is not.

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

## Live: the companion extension

Every source flag set accepts `--live`: the session is read from the running browser
instead of its session file, and `--apply` writes back into the running browser.

```sh
tabwright live install -b brave        # host manifest + wrapper; prints the extension dir
tabwright live install -b firefox      # Firefox: then about:debugging > Load Temporary Add-on (unsigned)
# load that dir unpacked (brave://extensions, Developer mode) or pass --load-extension=DIR
tabwright live status -b brave
tabwright list --live --tabs
tabwright dedupe --live --apply        # any transform, applied to the running browser
tabwright list --live --json > s.json  # edit, then:
tabwright push -f s.json --live        # reconcile the browser to the file
tabwright live extensions
tabwright live extension <id> --disable
```

The extension (`src/tabwright/extension`, MV3, permissions `tabs tabGroups management
nativeMessaging`) connects to the native messaging host `tabwright.native_host`, which
the browser launches. The host listens on `$XDG_RUNTIME_DIR/tabwright/<browser>.sock`
and relays one JSON request per connection. Reconcile rules on apply: tabs, groups and
windows carrying ids in `extra` are moved and regrouped; nodes without ids are created;
live tabs absent from the session are closed. In the GUI, "Load (bridge)" and "Apply
(bridge)" use the same path, and the running indicator shows "+ bridge" when the socket
is up.

Chromium reads host manifests from the browser's default user data dir even when it
runs on `--user-data-dir`; the host finds the actual data dir from its parent process,
so one `live install` per browser covers every profile and data dir.

## Agents

`tabwright schema` prints the model's JSON Schema and the command contract. Every command
is non-interactive: stdout is data, stderr is commentary, exit 0 ok, 1 refused or failed
with the reason on stderr, 2 usage. With the `agent` extra, `tabwright mcp` serves the
same contract over the Model Context Protocol on stdio: tools `run` (any CLI argument
list, returns code/stdout/stderr), `snapshot` (model JSON, live or from file) and `push`
(model JSON into the running or stopped browser), plus the `tabwright://schema` resource.

```json
{"mcpServers": {"tabwright": {"command": "tabwright", "args": ["mcp"]}}}
```

```sh
uv tool install --editable . --with mcp      # or: pip install 'tabwright[agent]'
```

## Geometry, colour, order

Every window carries `geometry` (`x`, `y`, `width`, `height`, `state`), read from and
written to Chromium session files, Firefox session stores and the live bridge, and kept in
library sets. Wayland compositors do not let applications place their own windows, so
there `x`/`y` are stored but ignored and the live snapshot reports them as 0; size and
state still apply, and under X11 or XWayland placement across screens works as stored.

Browsers colour groups, not tabs. `tabwright color PATH COLOR` colours a group, or wraps a
bare tab in a one-tab untitled group, which shows as a coloured chip and is remembered like
any group. In the GUI: right-click, Colour….

Order is the model. Every list is the tab-strip order and every write path honours it, so
an agent can reorder by editing the JSON and pushing it back. `move SRC DST` appends by
default; `--index N` or `--before PATH` places the node. `tabwright schema` prints the
model's JSON Schema and the command contract (sources, sinks, tools, exit codes).

## Firefox and Tor Browser

`-b firefox` reads the profile's session store (`sessionstore-backups/recovery.jsonlz4`
while running or after a crash, else `sessionstore.jsonlz4`). `--profile` is a name from
`profiles.ini` ("Default" picks the default-marked one); `--data-dir` is an explicit
profile directory. Both the deb and the snap profile roots are searched. Tab groups
(Firefox 138+) map onto the model with Firefox's `gray` spelled `grey`. The mozlz4 codec
is pure Python; files written by tabwright are stored as LZ4 literals, so they are a
little larger than Firefox's own.

Apply writes both session files and leaves `sessionCheckpoints.json` in the
unfinished-shutdown shape, so Firefox restores the session on launch whatever its
startup-page setting. `-b tor` resolves the Tor Browser Launcher profile; Tor keeps no
session on disk, so only the live path can read it.

## Extension policy

Durable extension state in both families comes from managed policy files, which live in
root-owned paths. tabwright prints the file and the path; you install it:

```sh
tabwright policy -b brave --block <id> --force <id> > tabwright.json
sudo install -D -m 644 tabwright.json /etc/brave/policies/managed/tabwright.json
tabwright policy -b firefox --force uBlock0@raymondhill.net
```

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
