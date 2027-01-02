# Changelog

## Unreleased

### Usage
- `tabwright usage --by group|site|page|day|hour` totals the time looked at and the number of
  looks over the whole log, closed tabs included; a look crossing the hour or midnight is split.
- Sound counts as attention: while the active tab of the focused window plays sound, a look
  goes on even when you are idle, so a video watched hands-off is counted. The companion logs
  when tabs start and stop playing sound; reload it after upgrading.

## 0.4.0 (2027-01-01)

Tabwright now learns which tabs you use, offers to close the ones you don't, and brings
closed tabs back into their groups. Reload the companion after upgrading: it asks for two
more permissions, `idle` and `storage`, and registers the `tw` keyword.

### Usage
- The companion keeps a log of which tabs you use (#47): the host appends what the active tab
  of the focused window is, while you are not idle, with page loads, group changes and
  closes, to `~/.local/share/tabwright/usage/` (yours only, never sent anywhere; private
  windows are left out). `tabwright usage [PATH]` reports, for each tab, when it was last
  looked at, how often and for how long, oldest first; `--json` for the data, and `run`
  over MCP. Live snapshots carry each tab's `lastAccessed` from the browser, so tabs have a
  last-used date from the first day.
- A score per tab (#48): each look counts a minute plus its length, halved for every 14 days
  since. `usage` reports it, and the GUI shows when each tab was last used in a new
  **Last used** column (hover for looks, time and score).
- `tabwright cull [PATH] [--days 30] [--min-score 1] [--keep GROUPS]` (#48) closes the tabs last
  used at least `--days` ago that score under `--min-score`: never pinned or active tabs,
  `--keep` groups or a window's last tab; emptied groups go too. A transform, so
  `--dry-run`, `gui stage` and `--apply` work as for any other, and the GUI offers it on
  right-click.
- **Recall** (#49): type `tw` and part of a title or address in the address bar to list
  matching open tabs, then recently closed ones, each led by its group and state; title
  matches rank above site and path matches, and query strings are not searched. Enter
  switches to an open tab or reopens a closed one in its old group, in that group's window.
  Tabs a `cull` closed are in the list, so a cull is one `tw` from undone.
- **Homing** (#49): a new tab whose page was last in a group of the same window joins that group;
  never across windows, never a tab that opened inside a group or that the companion opens
  while writing. `tabwright recent [TEXT]` lists closed pages and their groups for agents.

## 0.3.0 (2026-12-31)

An agent port to stage proposals in the GUI, a simpler GUI layout, a dry run that counts the
moves that matter, and companion-made tabs that open unloaded. **After upgrading, reload the
companion extension** on the browser's extensions page; `tabwright live status` shows its
version.

### Live writes
- A live dry run's move count no longer counts tabs that only shift position as others leave
  or arrive: it reports `move N (regroup R, reorder O)`. Regroup counts tabs that change
  window or group; reorder, the fewest of the others that must move to match each window's
  new order, so a group moved past loose tabs counts as well as a reorder inside one. A
  triage that filed 75 tabs used to report 471 moves. `--json` carries `regroup` and
  `reorder` as well. (#42)

### Command line
- Output cut short by its reader (`| head`, a pager that quits) ends quietly with exit 1
  instead of a `BrokenPipeError` traceback. (#40)

### GUI
- **Agent port**: a running GUI listens on a local socket. `tabwright gui get` prints its
  main tree (tab ids kept) and `tabwright gui stage FILE|-` replaces the tree with a proposed
  session for the human to review and apply. **Undo staging** restores the tree from before
  the last stage. Over MCP, `gui get` is a read and `gui stage` goes through `apply`. The port
  never writes to a browser, a profile or the library. The top row shows whether agents can
  reach the GUI (**⇄ agent port** or **agent port off**, with the reason). (#41)
- Saving a set under a name the library already has asks **Merge**, **Replace** or
  **Rename** (or Cancel). The question comes at once when a group dropped on the library pane
  carries a taken title. Merge, offered when both are groups, keeps the library group's
  tabs, order and colour and appends the tabs it lacks. Ctrl+Z undoes any of them. (#34)
- The report pane under the tree and the four buttons under the library are gone; the tree
  and the library now fill the window. Report tools open their report in a window of their
  own, and transforms note what changed in the status bar. **Save as set…** (one node) and
  **Save session as set…** (empty space) moved to the tree's right-click menu; New set from
  URLs and Undo were already on the library's, and the library re-reads its folder by itself.
  (#38)

### Companion extension
- Tabs that `open` and a live apply create now open **unloaded**: each is discarded as soon
  as its URL commits, and loads when clicked, as with the browser's own session restore. At
  most 8 load at once. `open` makes each group as soon as its tabs exist, instead of after
  the whole window. On a scratch Brave, opening 102 tabs went from about 118 renderer
  processes and 20 GB to 4 renderers and 1.8 GB. An unloaded tab shows its URL until it is
  visited. **Reload the companion extension** after upgrading. (#36)

## 0.2.0 (2026-12-13)

Safer live writes, reading and naming by title, a split MCP surface, and a library you can
edit by drag and drop and deploy as running windows. **After upgrading, reload the companion
extension** on the browser's extensions page; `tabwright live status` shows its version.

### Live writes
- A live apply refuses to close a tab the session never saw (one opened since the snapshot,
  or any open tab when the session was not read live); `--replace` overrides. The check runs
  in the CLI and again inside the extension, and apply only touches normal windows: tabs in
  popup and app windows were previously closed by any live apply.
- `--dry-run` with `--live` lists the tabs that would close and open and counts the moves;
  `--json` prints the same as data.
- A live apply keeps existing groups and edits them in place instead of dissolving and
  rebuilding every group: group ids survive, and Brave's saved-tab-group store no longer
  gains an orphaned record per group per apply. Each window is checked afterwards and
  rebuilt the old way if it does not match; the CLI reports groups kept and created.

### Reading and naming
- `find TEXT [PATH]`: every tab whose URL or title contains TEXT, with its path, window and
  group.
- `list [PATH]` shows one window, group or tab; with `--json`, that node.
- Selectors wherever a path is accepted: `group:TITLE`, `tab:TEXT`, with an optional path
  prefix. Exactly one match resolves; otherwise exit 1 listing the candidates.
- The text listing starts every line with the node's full path.

### Agents (MCP)
- `run` is read-only. Anything that writes, controls a process, changes the library or an
  extension, reaches the network, or would block the server goes through `push` or the new
  `apply` tool, both annotated destructive. `snapshot` reads the running browser when the
  companion is connected. Fuller server instructions.
- The `agent` extra now requires `mcp>=2.0` (the server never worked with mcp 1.x).

### Library
- Named sets are templates: saving and loading drop the running browser's ids, so a set
  opens copies instead of moving open tabs.
- `new-set NAME --group TITLE | --window URL...` makes a set from URLs.
- `open NAME...` opens sets as a new window in the running browser and changes nothing else,
  through an append-only companion request.
- The GUI library pane is a tree of every set's windows, groups and tabs, edited by drag and
  drop (within the library, from the main tree, into the main tree), rename in place,
  right-click actions (Open in browser, Duplicate, Colour, Rename, Delete, New set from
  URLs…) and undo; it follows the library folder. The main tree's window menu gains Deploy
  window.
- Every library writer (CLI, GUI, agents) takes one library-wide lock and writes each file
  atomically: a full disk never truncates a set, concurrent writers never overwrite each
  other, and a move between sets can duplicate on failure but never lose. `save` refuses an
  existing name without `--force`.

### JSON and the model
- Every JSON document carries `"schema_version": 1`; a newer version is refused.
- Tabs inside a group carry `"kind": "tab"`, as the schema always required.
- Reading checks every field's type; a malformed file is reported, not a crash.

### Fixes
- With identical tabs in a session, the GUI main tree and the CLI's `drop`, `move` and
  `color` could act on a twin of the tab named; they now act on the tab itself.

### Other
- `tabwright --version`; an issue template for agent-friction reports.

## 0.1.1 (2026-12-05)

- README: absolute screenshot URL so the image renders on PyPI.

## 0.1.0 (2026-12-05)

First release.

- Browser-neutral model: session > windows > (tabs | groups > tabs), with window geometry,
  group colour and collapse state, pinned and active tabs; JSON Schema via `tabwright schema`.
- Chromium family (Brave, Chrome, Chromium, Edge, Vivaldi): SNSS session read and write,
  restore-on-start marking, process stop/start.
- Firefox family (Firefox, Tor Browser): sessionstore read and write with a pure-Python
  mozlz4 codec, profiles.ini resolution over deb and snap roots.
- Tools: find-duplicates, stats, export, check-urls, dedupe, strip-tracking-params, sort,
  group-by-domain; `move` with position; `color`; `drop` with rescue.
- Library of named sets at every scope and `compose` to build sessions from them.
- PySide6 desktop GUI with drag-and-drop, tool context menus, library pane and tooltips.
- Live bridge: companion MV3 extension plus native messaging host; `--live` on every
  command, `push`, extension listing and enable/disable; verified on Brave and Firefox.
- Managed-policy output for durable extension state.
- MCP server (`tabwright mcp`) exposing the CLI contract to agents.
