# tabwright

[![ci](https://github.com/mostlyharmless-ai/tabwright/actions/workflows/ci.yml/badge.svg)](https://github.com/mostlyharmless-ai/tabwright/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/tabwright.svg)](https://pypi.org/project/tabwright/)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/mostlyharmless-ai/tabwright/blob/main/LICENSE)
![python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)
![linux](https://img.shields.io/badge/platform-linux-lightgrey)

**A tab manager for people with too many tabs, and for the AI agents that help them.**
tabwright reads your browser's windows, tab groups and tabs into a plain, editable model.
Find where a page is open, tidy and dedupe, save groups and windows as a reusable library,
assemble new windows from it, and write the result back, from a CLI, a desktop GUI, or an
agent over MCP. It also learns which tabs you actually use, offers to close the ones you
don't, and brings any closed tab back into its old group from the address bar. It works on the session files of a stopped browser, or live inside a running
one through a small companion extension, and supports Brave, Chrome, Chromium, Edge, Vivaldi,
Firefox and Tor Browser on Linux.

![tabwright GUI](https://raw.githubusercontent.com/mostlyharmless-ai/tabwright/main/docs/img/gui.png)

## Why

A browser with hundreds of tabs in thirty groups is a working environment, and browsers
give you almost no tools to manage it: no way to reorder groups in bulk, dedupe, save a
group for later, or recover an exact layout after a crash scrambles it. tabwright treats
the tab strip as data. Every write path honours the order you give it.

- **Browsers**: Brave, Chrome, Chromium, Edge, Vivaldi (Chromium session files) and
  Firefox, Tor Browser (sessionstore), with a browser-neutral model in between.
- **Offline**: read the newest session, edit, write it back; the browser restores it on
  the next start. A forced stop leaves a hung browser's files untouched.
- **Live**: a companion extension snapshots and reconciles the running browser, and lists
  or toggles its extensions.
- **Tools**: dedupe, find duplicates, check URLs, strip tracking parameters, sort, group by
  domain, export; colour; positional move. One decorated function adds a tool to the CLI,
  the GUI menu and the agent surface at once.
- **Usage**: a private, local log of which tabs you look at, a recency score for each, and
  `cull` to close the tabs unused for weeks, through the same dry-run and apply as any edit.
- **Recall and homing**: type `tw` in the address bar to switch to an open tab or reopen a
  closed one in its old group; a new tab whose page was last in a group rejoins it by itself.
- **Find and name**: `find` shows where a URL or title is open; `group:TITLE` and
  `tab:TEXT` select by name wherever a path is accepted.
- **Library**: save any session, window, group or tab as a reusable set, make sets from
  URLs, edit them as a tree by drag and drop, and open them as new running windows.
- **Safe live writes**: a dry-run lists exactly which tabs would close and open, and an apply
  that would close a tab you never saw is refused.
- **Agents**: non-interactive CLI with stable JSON, `tabwright schema`, and an MCP server
  whose read and write tools are separate, with writes annotated so a client can ask first.

Linux today. The model and the live bridge are platform-neutral; profile discovery and
process control are not yet ported elsewhere.

## Common tasks

| You want to… | Run |
|---|---|
| see every window and tab group of a running browser | `tabwright list --live` |
| find which window and group a page is open in | `tabwright find --live github.com/acme` |
| see which tabs you haven't looked at in weeks | `tabwright usage --live` |
| close the tabs you no longer use, safely | `tabwright cull --live --dry-run`, then `--apply` |
| get a closed tab back, in its old group | type `tw` and part of its title in the address bar |
| export a tab group's URLs, or a window as Markdown | `tabwright export --live group:reading --format urls` |
| remove duplicate tabs, safely | `tabwright dedupe --live --dry-run`, then `--apply` |
| save a tab group to reuse later | `tabwright save reading --live group:reading` |
| make a reusable set from a list of URLs | `tabwright new-set news --group News URL...` |
| open saved sets as a new browser window | `tabwright open reading news` |
| restore an exact layout after a crash | `tabwright stop --force`, edit, `--apply`, `tabwright start` |
| let an AI agent (Claude, or any MCP client) manage tabs | `tabwright mcp` (see [Agents](#agents)) |
| do it all by drag and drop | `tabwright gui` |

## Install

```sh
uv tool install tabwright --with 'PySide6>=6.7' --with mcp     # from PyPI
# or: pip install 'tabwright[gui,agent]'
# or, in a checkout
uv sync --extra gui --extra agent && uv run tabwright --help
```

The core has no dependencies. `PySide6` is only for `tabwright gui`, `mcp` only for
`tabwright mcp`.

## Quick start

```sh
tabwright list -b brave --tabs                  # tree of the profile's newest session
tabwright list --live --tabs                    # the running browser, via the companion
tabwright list --live group:work                # one group, by its title
tabwright find --live github.com/acme           # where is this open? every match with its path
tabwright dedupe --live --dry-run               # what would change; nothing written
tabwright dedupe --live --apply                 # do it, live
tabwright save work w0/g2                       # save a group as a named set
tabwright compose work notes research --apply   # new session from three named sets
tabwright new-set news --group News https://a.example https://b.example   # a set from URLs
tabwright open news work                        # open sets as a new window; nothing else changes
tabwright gui                                   # the desktop GUI
```

Recovering from a hang:

```sh
tabwright stop -b brave --force                 # SIGKILL: session files stay as on disk
tabwright drop w3 --rescue-to w0 --apply        # remove a window, keep its unique tabs
tabwright start -b brave                        # browser offers to restore the edited session
```

Node paths: `w0` window, `w0/g2` item 2 of window 0 (a group), `w0/g2/t1` tab in a
group, `w0/t5` fifth tab of the window counting through groups. Every line of `list`
starts with the path of its node.

Selectors work wherever a path does: `group:TITLE` (the exact title, case-insensitive)
and `tab:TEXT` (a substring of the URL or title, case-insensitive; it runs to the end of
the path, so TEXT may contain slashes). Narrow one with a prefix (`w1/group:TITLE`,
`w0/g2/tab:TEXT`) or combine them (`group:TITLE/tab:TEXT`, `group:TITLE/t2`). A selector
must match exactly one node; none or several is exit 1 with the candidates and their
paths, never a silent first match. `list PATH` shows just that node, and with `--json`
prints it in the model shape for its kind.

Every command that produces a session accepts `--json`, `--out FILE` (the browser's
native format), `--apply` (into the stopped browser's profile), `--live --apply` (into
the running browser) or `--dry-run`.

## Tools

Each tool is a subcommand that takes an optional scope path (default: the whole
session) and refuses scopes it does not apply to. `tabwright tools` lists them.

| Tool | Kind | Scopes |
|---|---|---|
| `find TEXT` | report | session, window, group |
| `find-duplicates` | report | session, window, group |
| `stats` | report | session, window, group |
| `usage [--by KIND]` (group, site, page, day or hour) | report | session, window, group (`--by`: session) |
| `export --format md\|urls` | report | session, window, group, tab |
| `check-urls --timeout --workers` | report | session, window, group, tab |
| `dedupe` | transform | session, window, group |
| `cull --days N --min-score S --keep GROUPS` | transform | session, window, group |
| `strip-tracking-params` | transform | session, window, group, tab |
| `sort --by domain\|title\|url` | transform | session, window, group |
| `group-by-domain --min N` | transform | session, window |
| `move SRC DST` | transform | tab or group into window or group |
| `drop PATH [--rescue-to W]` | transform | window, group, tab |

```sh
tabwright find docs.python.org --json           # path, window, group, title, url per match
tabwright export group:reading --format urls    # a group's URLs, by its title
tabwright find-duplicates w2 --json
tabwright usage --live group:reading      # when each tab was last looked at, oldest first
tabwright dedupe w2 --dry-run                   # shows what would change, writes nothing
tabwright check-urls w0/g3                      # dead and redirected URLs in one group
tabwright export w1 > vercel-tabs.md
```

Reports print as JSON with `--json`; transforms print their report to stderr and
the resulting session through the chosen sink. Adding a tool is one decorated
function in `tools.py`; the CLI, scope checks and help text follow from the registry.

Library: `save NAME [PATH] [--force]`, `library`, `show NAME`, `rename OLD NEW`, `delete NAME`,
`compose NAME... [--separate]`, `new-set NAME (--group TITLE [--color C] [--collapsed] |
--window) URL... | -`, `open NAME... [--separate] [--dry-run]`. A named set is a template: saving and loading drop the
running browser's ids, so applying a set opens copies of its tabs and never moves the
open ones. Saving over an existing name needs `--force`. Sets are plain JSON files in
`$XDG_DATA_HOME/tabwright/library`; the GUI's library pane follows that folder. Every writer
(the CLI, the GUI, an agent) takes one library-wide lock and writes each file atomically, so
concurrent writers never overwrite each other and a full disk never truncates a set.

## GUI

```sh
uv sync --extra gui && uv run tabwright gui     # or: pip install 'tabwright[gui]'
```

A tree of windows, groups and tabs over the same model, with when each tab was last used
(hover for how often, for how long and its score). Drag and drop moves tabs
between windows and groups and groups between windows; illegal drops are refused.
Right-click shows the tools that apply to the selected node kind, plus rename,
group, ungroup, drop, new window and **Save as set…**; right-click on empty space offers
**Save session as set…**; on a window, **Deploy window** opens a copy of it in
the running browser as a new window, sending only that window. The top row selects
browser and profile, shows whether it is running, and offers stop, forced stop, start,
and apply (enabled only while the browser is stopped). A report tool opens its report in
a window of its own; a transform notes what it changed in the status bar.

The **library pane** shows every named set as a tree: each set, then its windows, groups
and tabs. Editing happens in place and is written to the set files at once:

- drag within the library to move tabs between groups and sets, groups between windows
  and sets, and to reorder (tabs go into groups or windows, groups into windows);
- drag from the main tree onto empty library space to make a new set, or onto a set to
  copy into it; drag from the library into the main tree to insert a copy;
- double-click or F2 renames a set or a group; Delete removes the selection;
- right-click: Open in browser (a new window; nothing else changes), Duplicate, Colour,
  Rename, Delete, New set from URLs…;
- Ctrl+Z (or right-click, Undo last library edit) reverts the last library edit.

Sets stay templates, so copies never carry the running browser's ids. The pane re-reads the
library folder whenever it changes, so sets written by the CLI or an agent appear by
themselves.

**Agent port.** A running GUI listens on a local socket (`$XDG_RUNTIME_DIR/tabwright-gui-<uid>.sock`,
or `$TABWRIGHT_GUI_SOCKET`), so an agent can stage a proposal in the main tree for you to
review and apply:

```sh
tabwright gui get [--json]                  # the GUI's main tree, tab ids kept
tabwright gui stage plan.json --note "why"  # replace the main tree with a proposed session
```

`stage` keeps the tree it replaces: **Undo staging** puts it back (repeat to step further
back), discarding the staged tree and edits made to it since. The port never writes to the
browser, a profile or the library; Apply (bridge) stays your button. Staging a session whose
tabs carry the live ids (a `gui get` or `list --live --json`, edited) makes Apply move and
close the real tabs rather than open copies.

## Live: the companion extension

Every source flag set accepts `--live`: the session is read from the running browser
instead of its session file, and `--apply` writes back into the running browser.
`tabwright open` uses a separate, append-only request: it creates the new windows and
touches nothing that already exists.

```sh
tabwright live install -b brave        # host manifest + wrapper; prints the extension dir
tabwright live install -b firefox      # Firefox: then about:debugging > Load Temporary Add-on (unsigned)
# load that dir unpacked (brave://extensions, Developer mode) or pass --load-extension=DIR
tabwright live status -b brave
tabwright list --live --tabs
tabwright dedupe --live --apply        # any transform, applied to the running browser
tabwright list --live --json > s.json  # edit, then:
tabwright push -f s.json --live --dry-run   # which tabs would close, open, move
tabwright push -f s.json --live        # reconcile the browser to the file
tabwright live extensions
tabwright live extension <id> --disable
```

The extension (`src/tabwright/extension`, MV3, permissions `tabs tabGroups idle
storage management nativeMessaging`) connects to the native messaging host `tabwright.native_host`, which
the browser launches. The host listens on `$XDG_RUNTIME_DIR/tabwright/<browser>.sock`
and relays one JSON request per connection. Reconcile rules on apply: tabs and windows
carrying ids in `extra` are reused and tabs are moved, never reloaded; a group carrying the
id of a live group in the same window is kept and edited in place (title, colour, collapsed
state, members), so group ids survive an apply; other groups are created; live tabs absent
from the session are closed. The companion then reads each window back, and a window that
does not match the session is rebuilt group by group, and reported as such (`applied live:
... groups kept N, created M; K window(s) rebuilt by the fallback`). A group moved to
another window is created there. Chrome will not keep the active tab inside a collapsed
group: a session asking for both gets the group expanded.

A live snapshot records the tabs it saw. Apply takes a fresh look first and refuses (exit 1)
if it would close a tab the session never saw: one opened since the snapshot, or any open
tab when the session came from a file, a named set or `compose`. Read again and redo the
edit, or pass `--replace` when closing them is what you mean. `--dry-run` with `--live`
lists the tabs that would close and open and counts the moves: `regroup`, tabs that change
window or group, and `reorder`, the fewest tabs that must move inside a window or group, so a
tab merely shifted by others leaving is not counted (`--json` for the same as data). The
change can be shown before it is made. The companion repeats the check on
the tabs it is about to act on, and only ever touches normal windows: a tab in a popup or
app window is neither listed nor closed. After upgrading, reload the extension on the
browser's extensions page; `tabwright live status` says so while an older script is still
running (a browser restart alone may not replace it). In the GUI, "Load (bridge)" and "Apply
(bridge)" use the same path, and the running indicator shows "+ bridge" when the socket
is up.

### Usage log

The companion also reports what you look at: which tab is active in the focused window,
while you are not idle (five minutes without input) or that tab is playing sound (a video
watched hands-off still counts), along with page loads, group changes and closes. The host appends these events to `$XDG_DATA_HOME/tabwright/usage/<browser>-YYYY-MM.jsonl`,
one file a month, readable by you only. Nothing leaves the computer, and private windows are
not logged. `tabwright usage` reads the log and reports each tab in scope: when it was last
looked at, how many times, and for how long, oldest first. A live snapshot also carries the
browser's own last-active time for each tab, so tabs from before the log began have a date
too. Sets never keep either.

```sh
tabwright usage --live                 # every open tab, least recently used first
tabwright usage --live w0 --json       # path, group, title, url, last_used (ms), uses, focus_s, score
tabwright usage --live --by group      # time looked at per group over the whole log; or site, page, day, hour
tabwright cull --live --dry-run        # the tabs unused for 30 days that score under 1
tabwright cull --live --days 60 --keep reference,status --apply
```

`--by group|site|page|day|hour` totals the time looked at, and the number of looks, over the
whole log, closed tabs included: per group (the one the tab was in at the time), site, page,
local date or hour of the day. A look ends when you switch tab, the page changes or you leave
the browser, so many short looks can make one sitting.

A tab's **score** counts each look as a minute plus its length, halved for every 14 days
since: four minutes today score 5, the same four minutes four weeks ago 1.25. A last-active
time from the browser that the log did not see counts as one look; for a tab never
activated, the browser's time is when the tab was created or restored. `cull` closes the tabs
in scope that were last used at least `--days` ago (default 30) and score under
`--min-score` (default 1, about one recent look). It never closes a pinned or active tab, a
tab in a `--keep` group, or a window's last tab, and removes the groups it empties. A tab
with no record at all counts as unused only once the log is older than `--days`. Being a
transform, it goes through `--dry-run`, `gui stage` and `--apply` like any other.

### Recall and homing

Type `tw`, a space and part of a title or address in the address bar: the companion lists the
matching open tabs, then recently closed ones, each led by its group and state, such as
`[reading] open · …` or `[reading] closed 3m ago · …`. Title matches come before matches on the
address's site and path, each most recently used first; the query string after `?` is not
searched. Enter switches to an open tab, or reopens a closed one in the window that holds its
old group, inside that group (at its end, not its old position). Tabs a `cull` closed are in the
list too, so culling is easy to undo. Only web pages (`http`, `https`) are remembered when
closed, and a page's identity ignores `#section` anchors but keeps one-page-app routes
(`#/…`, `#!…`).

A new tab, from a link or given an address, whose page was last in a group of the same window
joins that group by itself. It never moves a tab to another window, never moves a tab that
opened inside a group, and never touches tabs the companion opens while it applies a session.
A page keeps the group it last occupied even if it was later reopened loose. The companion keeps
the last 1000 closed pages in its own storage, so `tw` works without the host. For agents,
`tabwright recent [TEXT] [--json]` lists recently closed pages and their groups from the log.

Chromium reads host manifests from the browser's default user data dir even when it
runs on `--user-data-dir`; the host finds the actual data dir from its parent process,
so one `live install` per browser covers every profile and data dir.

## Agents

`tabwright schema` prints the model's JSON Schema and the command contract. Every command
is non-interactive: stdout is data, stderr is commentary, exit 0 ok, 1 refused or failed
with the reason on stderr, 2 usage. With the `agent` extra, `tabwright mcp` serves the
same contract over the Model Context Protocol on stdio, split by what a call can do:

| Tool | Does | Annotation |
|---|---|---|
| `run` | any read-only command: listings, `find`, reports, transforms shown but not written | read-only |
| `snapshot` | the session as model JSON, live when the companion is connected (`extra.source` says which) | read-only |
| `push` | writes a model-JSON session into the running or stopped browser; `dry_run`, `replace` | destructive |
| `apply` | any command that changes something: a write sink, stop/start, the library, an extension, `check-urls` | destructive |

`run` refuses, with code 1, anything in the last row and tells the caller to use `apply`.
The destructive annotation lets a client ask its human before the call. `gui` and `mcp`
are refused by both, since they would block the server; `gui get` is a read for `run`, and
`gui stage` goes through `apply`. The `tabwright://schema` resource
holds the model and the command contract, and the server's instructions tell an agent to
read it, to dry-run before applying, and what the close guard refuses.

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
{"schema_version": 1, "kind": "session", "browser": "brave", "windows": [
  {"kind": "window", "items": [
    {"kind": "tab", "url": "...", "title": "...", "pinned": false, "active": true, "extra": {}},
    {"kind": "group", "title": "work", "color": "blue", "collapsed": true, "tabs": [...], "extra": {}}
  ], "extra": {}}
], "extra": {}}
```

`extra` carries browser-specific identifiers; the model ignores it. `schema_version` is on
the top-level object of every document tabwright writes; a document from a newer version is
refused rather than misread.

## Status and roadmap

Everything above is implemented and exercised against real Brave and Firefox profiles;
[docs/PLAN.md](https://github.com/mostlyharmless-ai/tabwright/blob/main/docs/PLAN.md) records the design, what has been verified and what has not. Not yet:
macOS and Windows profile paths, a signed Firefox build of the companion, Safari.

## Contributing

See [CONTRIBUTING.md](https://github.com/mostlyharmless-ai/tabwright/blob/main/CONTRIBUTING.md). Changes are listed in [CHANGELOG.md](https://github.com/mostlyharmless-ai/tabwright/blob/main/CHANGELOG.md).

## License

[MIT](https://github.com/mostlyharmless-ai/tabwright/blob/main/LICENSE).
