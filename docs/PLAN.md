# tabwright plan

## Shape

Python, one package, three surfaces over one core:

- **Core**: browser-neutral model (`Session > Window > Tab | Group > Tab`, plus
  `Profile > Extension`), browser adapters, a tool registry, a library of named sets.
- **CLI** `tabwright`: every command takes `--json`; every transform takes `--dry-run`.
- **GUI**: PySide6 tree over the same model, optional extra (`tabwright[gui]`).

Two write paths feed the same model:

- **Offline**: edit the browser's session files with the browser stopped. Primary,
  because Chromium offers no CLI or DevTools route to tab groups.
- **Live**: a companion WebExtension (MV3, polyfilled for Chromium and Firefox) using
  `windows`, `tabs`, `tabGroups`, `management`, talking to the core over native
  messaging. DevTools protocol is not used: no groups, pinning, reorder or extensions.

## Extensions

Node kind `Extension` under a profile: id, name, version, enabled, source, permissions.
Inventory is read offline from the profile. State changes never edit Chromium's
`Secure Preferences` (MAC-protected); they go through the live `management` API, launch
flags for one session, or managed-policy files for durable state. Plugins (NPAPI/PPAPI,
Firefox media modules) are out of scope.

## Agent-friendly, concretely

Stable documented JSON for every command; `--dry-run` prints the change; idempotent where
the operation allows; meaningful exit codes; no prompts without a TTY; the model and the
library are plain files readable without the tool; `tabwright schema` prints the schema.
An MCP server is a thin later wrapper. `list --file FILE --json` is a compatibility surface:
scheduled archivers consume it, so a change to the model's JSON shape needs a schema version
bump and a note here before it ships.

## Tools (plugin registry, declared scope: tab | group | window | session)

Read-only: list, find-duplicates, check-urls, stats, export.
Transforms: dedupe, move, sort, strip-tracking-params, group-by-domain, drop (with rescue
of tabs whose URL exists nowhere else).

## Phases

0. **Scaffold and port** (done 2026-12-05): model, Chromium SNSS read/parse/build/write,
   profile discovery, process control, CLI `list drop save library show compose stop start`,
   tests, end-to-end check against a throwaway Brave profile.
1. **Tools and library** (done 2026-12-05): registry driving CLI subcommands with scope checks;
   find-duplicates, stats, export, check-urls, dedupe, strip-tracking-params, sort,
   group-by-domain, move; library rename and delete.
2. **GUI** (done 2026-12-05): PySide6 tree with drag-and-drop, tool context menus by node
   kind, browser and profile selector, running-state indicator with stop/start/apply,
   library pane, report pane; offscreen tests.
2b. **Companion extension** (done 2026-12-05): MV3 extension plus `native_host`
   relaying socket requests; `--live` on every source, `push`, `live install|status|
   extensions|extension`; GUI bridge buttons. Verified against a scratch Brave 157
   profile: snapshot, push with new group/tab/window, drop-group apply, extension toggle.
3. **Firefox** (done 2026-12-05): `adapters.firefox` with a pure-Python mozlz4 codec,
   profiles.ini resolution across deb and snap roots, tab groups, crashed-checkpoints
   restore trigger; Tor Browser profile detection with the no-session explanation; common
   adapter interface (`read`, `read_profile`, `write_file`, `apply`, `pids`, `stop`,
   `start`) used by CLI and GUI; `policy` prints managed-policy JSON for both families;
   extension manifest carries Firefox keys and `live install -b firefox`. Verified on a
   scratch snap Firefox 161 profile: a built session with a group restored, and an offline
   group drop after a stop restored. Live Firefox bridge not yet exercised.
4. **Agent surface** (done 2026-12-05): window `geometry` on every path (SNSS cmd
   14, Firefox screenX/screenY/width/height/sizemode, extension windows API); `color` for
   groups and tabs (one-tab group); `move --index/--before`; `schema` printing the model
   JSON Schema and the command contract. Live apply now recreates every group, because
   dissolving groups first deletes them and their ids (a bug since 2b, caught when moving an
   existing group live). `tabwright mcp` (extra `agent`, mcp 2.x `MCPServer`): tools `run`,
   `snapshot`, `push` with typed structured output, resource `tabwright://schema`; tested
   with the SDK's in-memory client and against the running Brave. Bad node paths now exit 1
   with a message instead of a traceback.

5. **Agent safety** (2026-12-12): `live.change` computes what an apply would do by tab id,
   as the extension matches; `live.apply` refuses closes the session's snapshot never saw
   (`extra.seen`, written by `live.snapshot`; inside `extra`, so the JSON shape is unchanged)
   unless `--replace`; live `--dry-run` prints the change; `--version`. Python only, no
   extension change. Verified on a scratch Brave profile: a tab opened after the snapshot
   refuses the push; a session-file session refuses; the dry-run's close and open lists
   matched the apply; an id-less push with `--replace` closed and recreated every tab.
   Review then showed two holes a Python-side check cannot close, so the companion (0.1.2)
   enforces the guard itself before changing anything and limits apply to normal windows.
   Verified on a fresh scratch profile with a debug port as independent observer: a tab in
   an app window survived applies, with and without `--replace`; the extension refused an
   unseen close when called with the Python preflight bypassed. On a profile that had loaded
   the older extension, two browser restarts still ran the old script under the new manifest
   version (and it closed the app-window tab), so `live status` tests a flag the script
   itself reports, and the reload is done on the extensions page.

6. **Narrow reads and names** (2026-12-12): `model.walk` yields every node with its
   canonical path; `model.find` resolves `group:TITLE` and `tab:TEXT` selectors (exactly one
   match or exit 1 with candidates), so every command that takes a path takes a name; `find`
   in the tool registry; `list [PATH]`; full paths on every line of the text listing. Tools
   now receive the session as well as the scope node, and a tool option may be positional.
   `list --json` without a path is byte-identical (tested). Against a live session of about
   600 tabs: one group by title is under 1 KB where the full listing is 75 KB.

7. **MCP separation** (2026-12-12): `run` parses its arguments with the CLI's own parser
   and serves an allowlist of reads (a command it does not know is refused); `apply` runs the
   rest; `push` and `apply` carry the destructive annotation, `run` and `snapshot` the
   read-only one; `snapshot` prefers the live bridge and records `extra.source`; the
   instruction string names the schema resource, the dry-run habit and the close guard.
   The CLI itself is unchanged.

8. **Group-preserving reconcile** (2026-12-12): stage 4 measured the old apply on a scratch
   profile: tabs moved and nothing reloaded, but every group was re-created on every apply,
   leaving about one orphaned record per group per apply in Brave's saved-tab-group store
   (`Sync Data/LevelDB`, `saved_tab_group-dt-*`), which persisted across restarts. The
   companion (0.1.3) now keeps a group whose id names a live group in the same window:
   only tabs changing group are ungrouped, tabs are moved, kept groups get their members
   re-added and strays ejected, new groups are created, and properties are updated only
   when they differ from the group's current state. Each window is then read back, and a
   mismatch triggers the old rebuild for that window, reported in the result. Verified on
   scratch Brave profiles with a debug port as observer: twelve scripted edits (recolour,
   rename, collapse, tab between groups, tab out, tab in, group reorder, new group,
   dissolve, close, open, no change) all matched, every surviving group kept its id, no
   page reloaded, no fallback was needed; a group moved to another window and back was
   created each time, as designed; with the check forced to fail, all twelve matched
   through the fallback. Fourteen applies left 3 orphaned records where five old-style
   applies had left 200. Found on the way: Chrome expands a collapsed group that holds the
   active tab, so a session asking for both cannot be honoured; the old apply had the same
   limit.

9. **Group tabs carry `kind`** (2026-12-12, issue 17): `to_dict` wrote group tabs through
   `asdict`, without the `"kind": "tab"` the schema requires, so a tab moved out of a group
   by editing JSON failed to load. The JSON now matches the schema. This adds a key to the
   `list --file FILE --json` compatibility surface; it is additive and changes no existing
   key. The schema has no version field to bump; whether to add one is open. Older files
   still load: a node with a `url` and no `kind` is a tab.
10. **Schema version** (2026-12-12): every JSON document tabwright writes now carries
   `"schema_version": 1` on its top-level object (`model.dumps`). Version 1 is the shape
   after item 9. A document without the field predates versioning and loads as before; a
   higher version is refused as written by a newer tabwright. `tabwright schema` reports
   the version. Raise it for any shape change an existing reader could misread, with a note
   here; an optional key does not need it. Messages to the companion carry no version.

11. **Library hygiene** (2026-12-12, library stage A): `library.template` drops the live
   snapshot's keys (`tabId`, `groupId`, `windowId`, `focused`, `seen`, `live`, `reconcile`)
   on save and on load; session-file ids (`session_id`, `token`, Firefox `id`) stay, since
   offline writes use them. `save` refuses an existing name without `--force`; the GUI
   asks. The GUI's 2-second poll re-reads the library when `library.signature()` (names and
   mtimes) changes, keeping the selection.

12. **Open sets as a new window** (2026-12-13, library stage B): `tabwright open` sends the
   companion (0.1.4) an `open` request carrying only the new windows; the companion creates
   them (tabs, pinned, groups with title/colour/collapsed, active tab, size) and reads,
   moves and closes nothing that exists, so an edit made elsewhere at the same moment
   cannot be undone. An older companion refuses the request and `open` falls back to
   read-append-apply, with a warning. Verified on scratch Brave and Firefox: the original
   window's tabs and groups unchanged. The desktop gives the new window focus even though
   the companion asks it not to; that is the only change seen to an existing window.
   `new-set` makes a group or window set from URLs.

13. **Library tree** (2026-12-13, library stage C): `gui_library.LibraryTree` replaces the
   list. The set files are the model: a drop or rename edits the loaded set, writes it
   with `library.save(force=True)`, and records the files' previous contents as one undo
   step; Qt never moves items itself (every drop is ignored and the pane re-read). Nesting
   rules are `dest_list`: tabs into groups or windows, groups into windows, windows into
   sessions. "Open in browser" and "Deploy window" use the companion's `open` request; an
   older companion gets a message to reload, not a fallback. Tests drive the drop handlers
   directly, since synthesized drag events are not reliable offscreen; a real drag by
   hand is part of the stage's closure. Review drove two class-level rules: the pane
   writes a file only if its bytes are what it last read (an outside change refuses the
   edit and re-reads), with multi-file edits and undo all-or-nothing; and `from_dict`
   checks each field's type (`model.FIELD_TYPES`), so a malformed file is unreadable, not
   a crash. A fixed-seed fuzz test corrupts sets and requires the listing and the pane
   never to raise.

## Open verifications

Whether Brave inherited Chrome 136's restriction of remote debugging on the default
profile (moot while the live path is the extension). Brave 157 (1.99.57) still honours
`--load-extension` (verified 2026-12-05).

## Firefox live bridge (verified 2026-12-05)

Snap Firefox 161 with the extension loaded temporarily via about:debugging: the
WebExtensions portal (xdg-desktop-portal 1.21) launched the host from
`~/.mozilla/native-messaging-hosts`; status, snapshot, colour, moves, rename, collapse, new
tab and new window pushes, extension listing and `management.setEnabled` (theme switch) all
worked unchanged from the Chromium path. Firefox reports window x/y as 0 under Wayland like
Chromium. A permanent install needs a signed build (AMO unlisted) or Developer Edition;
until then the temporary load lasts one browser session. Policy file paths assume deb/snap
Firefox and Linux Chromium defaults.

## Known limits of the live path

One socket per browser data dir, so a second profile of the same browser running the
extension exits its host and logs it. Host-to-extension messages cap at 1 MB (Chromium);
a push of a few thousand tabs would need chunking. Reloading the unpacked extension
after editing `background.js` needs a profile restart or a reload in the extensions page:
the service worker script is cached.
