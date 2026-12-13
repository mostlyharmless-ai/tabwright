# Changelog

## Unreleased

- With identical tabs in a session (same URL, title and flags), the GUI main tree's drag,
  drop, ungroup and group-tabs, and the CLI's `drop`, `move` and `color`, could act on a twin
  instead of the tab named. They now match the node itself.

- GUI library pane is a tree of every set's windows, groups and tabs, edited by drag and
  drop (within the library, from the main tree, into the main tree), rename in place,
  right-click actions (Open in browser, Duplicate, Colour, Rename, Delete, New set from
  URLs…) and undo. The main tree's window menu gains Deploy window.
- Every library write (CLI `save`, `rename`, `delete`; the GUI pane; undo) goes through one
  library-wide lock, reads the sets it changes fresh, and writes each file by staging it and
  renaming it into place, so a full disk never truncates a set and a CLI or agent change is
  never overwritten. A move between sets writes the destination first: a failure can leave
  a duplicate, never a loss.
- Reading model JSON checks every field's type against the schema; a malformed file is
  reported as unreadable instead of failing later.

- `open NAME...` opens named sets as a new window (or one each with `--separate`) in the
  running browser, adding to it and changing nothing else; `--dry-run` shows what opens.
  Companion 0.1.4 does this with an append-only request that never reads or moves existing
  tabs; with an older companion, `open` falls back to a reconcile and says so. Reload the
  extension after upgrading.
- `new-set NAME --group TITLE | --window URL...` makes a named set from URLs (or `-` to read
  them from stdin).

- Named sets are templates: saving and loading drop the running browser's ids, so applying
  a set opens copies instead of moving open tabs. Older sets are stripped when loaded.
- `save` refuses to replace an existing set without `--force`; the GUI asks first.
- The GUI library pane follows the library folder, so sets written by the CLI or an agent
  appear without a restart; a Refresh button re-reads it on demand.

- JSON documents carry `"schema_version": 1` on their top-level object, and `tabwright
  schema` reports it. Files without it still load; a newer version is refused.

- Tabs inside a group now carry `"kind": "tab"` in the JSON, as the schema always required,
  so a tab can be moved out of a group by editing the JSON. Files without it still load. A
  session file that fails to load is reported as "not a valid session" instead of "no such
  node".

- Companion 0.1.3: a live apply keeps existing groups and edits them in place instead of
  dissolving and rebuilding every group. Group ids now survive an apply, and Brave's
  saved-tab-group store no longer gains an orphaned record per group per apply. Each window
  is checked after the apply and rebuilt the old way if it does not match; the CLI reports
  groups kept and created and any fallback. Reload the extension after upgrading.

- MCP: `run` is read-only and refuses anything that writes, controls a process, changes the
  library or an extension, reaches the network, or would block the server. Those go through
  `push` or the new `apply` tool, both annotated destructive. `snapshot` reads the running
  browser when the companion is connected and reports its source. Fuller server instructions.

- `find TEXT [PATH]`: every tab whose URL or title contains TEXT, with its path, window and
  group; `--json` for data.
- `list [PATH]` shows one window, group or tab; with `--json` it prints that node. `list
  --json` with no path is unchanged.
- Selectors wherever a path is accepted: `group:TITLE`, `tab:TEXT`, with an optional path
  prefix. Exactly one match resolves; otherwise exit 1 listing the candidates.
- The text listing starts every line with the node's full path, tabs included.

- Live apply refuses to close a tab the session never saw (opened since the snapshot, or
  any open tab when the session was not read live); `--replace` overrides (`replace` on the
  MCP `push` tool). The GUI asks.
- Companion 0.1.2: the close guard is enforced inside the extension as well, and apply only
  touches normal windows; tabs in popup and app windows were previously closed by any live
  apply. Reload the extension after upgrading; `live status` reports a stale script.
- `--dry-run` with `--live` reports the tabs that would close and open and the number moved;
  `--json` prints the same as data.
- `tabwright --version`.
- Issue template and `agent-friction` label for reports from agents.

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
