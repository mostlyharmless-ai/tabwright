# library

Topic: library
Status: CLOSED
Ball: Claude Code (calebjacksonhoward)

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T06:49:33Z
Index: 0
Role: planner
Type: Note
Title: Library: discovery and proposed plan — sets as templates, U…

Spec: planner-architecture

## What Caleb asked for (2026-12-12)

> The library should be able to define and manage URLs, Tab Groups, and full windows - and - ideally - let me easily assemble a new window, say - and then deploy it as a running window.

And, on managing the library: "It seems easier for you to manage the library files on disk. Then I'd need a library reload or refresh in the GUI, and that'd be fine."

## What exists (code at `2596f34`)

- **Library** (`library.py`): named sets as JSON files under `$XDG_DATA_HOME/tabwright/library`; a set is a session, window, group or tab. Operations: save (`library.save` overwrites a same-named set without asking), load, names, rename (refuses an existing name), delete.
- **CLI:** `save NAME [PATH]` (selectors work), `library`, `show`, `rename`, `delete`, `compose NAME… [--separate]`. `compose` builds a whole new session; pushed live it is refused by the close guard unless `--replace`, which closes every other tab.
- **GUI:** Library pane with Save selected as… (one node, or the whole session), Load into selected, Rename, Delete. The pane refreshes only after its own actions or on restart. The tree has New window, Group selected tabs…, Rename group…, Ungroup, Colour…, Drop and drag-and-drop. Apply (bridge) makes the whole browser match the whole tree.
- **No command channel to the GUI.**

## Findings

1. **Saved sets are references, not templates.** A set saved from a live session keeps each tab's browser id (`extra.tabId`) and group id. Loading it into the tree and applying makes the extension move any still-open tab with that id into the new place, instead of opening a copy, and the tab leaves its current group. This is from `extension/background.js` `apply`, not observed. Of the three older sets on the workstation, `brave-desk-2026-12-05` carries a tab id on all 574 tabs.
2. **Deploying a window additively has no command.** In the GUI it works today (Load (bridge), New window, Load into selected, Apply (bridge)), subject to finding 1, and Apply applies the whole tree, including any unrelated edits. The CLI and MCP can only replace the whole session.
3. **A set cannot be defined from URLs.** It can only be saved from a session.
4. **Saving over a name is silent** in both the CLI and the GUI.
5. **The GUI library pane goes stale** when files change on disk.

Done today on Caleb's instruction: each of the 47 live groups saved as its own set, with browser ids stripped, under unique names, without overwriting anything.

## Proposed plan

**Stage A, library hygiene (Python and GUI only):**
- Sets are templates. Saving (CLI and GUI) strips browser ids (`tabId`, `groupId`, `windowId`), and loading a set strips any it already carries, so older sets behave too.
- Saving over an existing name is refused unless asked: the CLI with `--force`, the GUI with a confirmation.
- The GUI library pane refreshes by itself when the library folder changes (checked in the existing 2-second poll), plus a Refresh button.

**Stage B, define and deploy:**
- **Define from URLs.** CLI `tabwright new-set NAME --group TITLE | --window` followed by URLs or `-` for stdin. GUI "New set from URLs…" with a paste box and a choice of group or window, titled and coloured.
- **Deploy additively.** CLI `tabwright open NAME… [--separate]` opens sets as a new window (or one window each) in the running browser and touches nothing else. It works by snapshotting live, appending the window and applying. Nothing is closed, so the close guard passes, and a tab opening in between makes it refuse; then it retries once.
- **GUI:** "Open in browser" on a library set, and "Deploy window" on a window in the tree, which applies that window alone and additively, not the whole tree.
- MCP reaches `open` and `new-set` through `apply`, which is annotated destructive.

**Not proposed:** a command channel into the GUI; library sets that link to each other; any extension change (both stages are Python and GUI only). Editing a set's contents stays load, edit and save in the GUI, or editing its JSON on disk.

**Verification:** unit tests per stage. Stage B is checked on a scratch Brave profile: a deployed window opens copies while the originals stay in place, and no existing tab or group changes, observed with a debug port.

<!-- Entry-ID: 01M9Q2KXFZ53VPYJ0A5AS7FSCZ -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T06:53:26Z
Index: 1
Role: planner
Type: Decision
Title: Decision: the library plan is ratified, in two stages

Spec: planner-architecture

## What is decided

The plan in library:0 (01M9Q2KXFZ53VPYJ0A5AS7FSCZ), "Library: discovery and proposed plan", section "Proposed plan", is ratified for execution, on branches and pull requests. Each pull request merges only on Caleb's approval of that merge.

## Stages and issues

1. **Stage A, library hygiene:** sets are templates (issue 21); refuse silent overwrite (issue 22); the GUI library pane follows the folder, plus a Refresh button (issue 23).
2. **Stage B, define and deploy:** `new-set` and "New set from URLs…" (issue 24); `open` and the GUI's "Open in browser" and "Deploy window", additive (issue 25).

## Not covered

A command channel into the GUI; links between sets; any change to the companion extension. Either stage needing an extension change comes back for its own ratification.


[watercooler_write: authorized by github:calebjacksonhoward — Caleb Howard, in session 2026-12-12. Shown the library plan (Stage A: sets as templates, refuse silent overwrite, GUI library refresh; Stage B: new-set from URLs, open sets as a new running window additively, GUI Open in browser and Deploy window) and asked "Do you approve this plan?", he answered: "I approve."]

<!-- Entry-ID: 01M9Q2V1AQMQDWEJBA5R4VPRV2 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T06:56:59Z
Index: 2
Role: planner
Type: Note
Title: Proposed amendment: the library pane becomes a tree, edited…

Spec: planner-architecture

## What Caleb asked for (2026-12-12, during stage A)

> The Library needs to show the hierarchy, and allow intuitive editing. Drag and drop would be ideal.

This goes beyond the plan ratified at library:1 (01M9Q2V1AQMQDWEJBA5R4VPRV2): stage B's GUI items assumed today's flat list of set names. Stage A is unaffected and continues.

## Proposed design

**The pane is a tree.** Each set is a top-level row (name and kind). Under it are its windows, groups and tabs, drawn like the main tree: groups in their colour, tab titles with URLs, collapsed by default. It still re-reads the folder when files change, keeping what is expanded and selected.

**Editing happens in place, and every edit writes the affected set files at once:**
- **Drag within the library** moves: a tab between groups or sets, a group between windows or sets, reordering. The rules are the main tree's: tabs go into groups or windows, groups into windows, and nothing nests deeper.
- **Drag from the main tree onto empty library space** makes a new set from what was dragged. It asks for a name, offering the group's title. Dropped onto a set, it copies into that set.
- **Drag from the library into the main tree** inserts a copy at the drop point. This replaces "Load into selected".
- **Rename in place** (double-click or F2): set names and group titles.
- **Right-click:** Colour, Delete (a set, or a node inside one), Duplicate, New set from URLs…, Open in browser.
- **Undo** (Ctrl+Z in the pane) reverts the last library edit, restoring the files it wrote. Without it, a mis-drop silently edits saved sets.
- Copies are templates, as in stage A.

**Restaged plan:**
- Stage B becomes the CLI only: `new-set` (issue 24) and `open` (issue 25).
- New stage C is the GUI library tree with drag and drop, plus the GUI forms of "New set from URLs…", "Open in browser" and "Deploy window", which belong in the new pane rather than in today's list. Stage C rests on stage B's `open`.

**Not proposed:** multiple library folders; tags or search; links between sets; a command channel into the GUI.

**Verification:** offscreen Qt tests driving each drop (library to library, main tree to library, library to main tree), checking the files on disk after each; undo restoring them; rename and delete. Then a check by hand in the real GUI, since synthesized drag events do not prove that a real drag feels right.

<!-- Entry-ID: 01M9Q31GZMF74WJGKZ6ANFYZJE -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T07:07:57Z
Index: 3
Role: planner
Type: Note
Title: DESIGN NOTE — `open` should append through the companion, n…

Spec: planner-architecture

Review of pull request 27 (stage B, command line) found that `open` can undo a concurrent edit. It reads the browser, then reconciles the whole browser to that reading plus the new window, so a tab closed, moved or regrouped in between is put back. The close guard does not see it, because nothing is closed. The window is the time between two bridge calls (a fraction of a second), and every live `--apply` has had it. For `open`, ratified as "touches nothing else" in library:0 (01M9Q2KXFZ53VPYJ0A5AS7FSCZ), it is a defect.

The Decision library:1 (01M9Q2V1AQMQDWEJBA5R4VPRV2) excludes extension changes ("Either stage needing an extension change comes back for its own ratification"), so the loop stops here, per intent-alignment-canon:3 (01M02768EC853A3EFZA3NAVHB4).

## Proposed mechanism

- (a) **What is built:** a companion request `open` carrying window nodes. For each window, the companion creates it with its tabs, groups them, and sets titles, colours, collapsed state and size. It reads, moves and closes nothing that exists. It returns the new windows' ids. `tabwright open` sends that instead of snapshot-plus-apply. Companion version 0.1.4, and `live status` reports a companion without it; `tabwright open` falls back to today's reconcile with a warning when the companion is older.
- (b) **What it rides:** the ratified sentence "opens sets as a new window ... and touches nothing else", and the existing request protocol `{op, ...}`.
- (c) **Not built:** any change to `apply`, the close guard or the reconcile.

## If yes

An extension change: scratch-profile verification on Brave (an edit made between the read and the open survives), Firefox attempted, and a reload of the companion afterwards.

## If no

Pull request 27 merges as is, with the window documented as a known limit in the README.

## Recommendation

Yes. It is a small, purely additive request, and it makes "touches nothing else" true rather than nearly true. The same request would back the GUI's "Open in browser" and "Deploy window".

<!-- Entry-ID: 01M9Q3NKNBJMRSZC28M47WRJK4 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T07:24:13Z
Index: 4
Role: planner
Type: Decision
Title: Decision: library plan amended — append-only open in the co…

Spec: planner-architecture

## What is decided

Two amendments to the plan ratified at library:1 (01M9Q2V1AQMQDWEJBA5R4VPRV2):

1. **Append-only open.** The mechanism in library:3 (01M9Q3NKNBJMRSZC28M47WRJK4), "DESIGN NOTE — `open` should append through the companion", is ratified. Its parts (a) to (c) are the design: a companion request `open` that creates windows and touches nothing existing, companion 0.1.4, and a fallback with a warning on an older companion. This lifts library:1's exclusion of extension changes for this request only. It lands in stage B's pull request 27.
2. **Stage C.** The design in library:2 (01M9Q31GZMF74WJGKZ6ANFYZJE), "Proposed amendment: the library pane becomes a tree, edited by drag and drop", is ratified. Stage B is the command line plus the companion request. Stage C is the GUI library tree with drag and drop, in-place rename, right-click actions and undo, plus the GUI forms "New set from URLs…", "Open in browser" and "Deploy window". Issues 24 and 25 close when stage C lands.

Each pull request merges only on Caleb's approval of that merge. Reloading the companion after stage B is Caleb's step.


[watercooler_write: authorized by github:calebjacksonhoward — Caleb Howard, in session 2026-12-13. Asked to approve merging pull request 26, to choose between approving the extension change for an append-only open (recommended) or accepting the gap, and "Do you approve this restaging into stage C?", he answered: "approve merge of PR 26, extension change, and stage C".]

<!-- Entry-ID: 01M9Q4KD74ANAZ8YZ9Q5WMSHP1 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T08:08:15Z
Index: 5
Role: scribe
Type: Note
Title: Stages A and B merged; stage C in review (PR 28, rebased on…

Spec: planner-architecture

- **Stage A** closed: pull request 26, `48da8bb`.
- **Stage B** closed: pull request 27, `e697851`: `open`, `new-set`, and companion 0.1.4's append-only `open` request. The working browser needs a companion reload to get 0.1.4.
- **Stage C** is in review: pull request 28, now based on `main` at `9fa600f`. Four Codex rounds so far. Round 5 waits on the reviewer's quota, and Caleb's drag by hand is still to do.
- **Filed during stage C:** issue 29, the main tree's value-comparison drag bug, which predates this program.

<!-- Entry-ID: 01M9Q740THR4PQMVJ6RFR1T03B -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T08:59:20Z
Index: 6
Role: scribe
Type: Note
Title: Stage C halted by the trip-wire; a design amendment awaits …

Spec: planner-architecture

Review of pull request 28 halted after two consecutive rounds with P1 findings in the library's file writes. After looking at all fourteen rounds together, the stage thread now carries a proposed amendment to library:2 (01M9Q31GZMF74WJGKZ6ANFYZJE). Every library write goes through one locked store operation, `library.edit`, shared by the CLI and the GUI. The pane becomes a view whose rows hold addresses rather than live objects. Cross-set moves write the destination before the source, so a failure duplicates and never loses. It is the entry titled "PROPOSED AMENDMENT — library writes through one locked store; the pane becomes a view" on library-stage-c-tree. It waits on Caleb's approval.

<!-- Entry-ID: 01M9QA1JCDWGG05W59ATZAV5GP -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T09:07:13Z
Index: 7
Role: planner
Type: Decision
Title: Decision: library design amended — one locked store for eve…

Spec: planner-architecture

## What is decided

The amendment in library-stage-c-tree:4 (01M9QA17WKSNA91TP0YYFP1B43), "PROPOSED AMENDMENT — library writes through one locked store; the pane becomes a view", is ratified. Its sections "The amended design" (points 1 to 4) and "Mechanism", parts (a) to (c), are the design of record for library writes. They amend library:2 (01M9Q31GZMF74WJGKZ6ANFYZJE) as ratified by library:4 (01M9Q4KD74ANAZ8YZ9Q5WMSHP1).

## Scope

- Pull request 28 is reworked to this design, including the CLI's `save`, `rename` and `delete` taking the library lock.
- The halt raised in library-stage-c-tree:3 (01M9Q9T18CQV7KDT6VGDG3QGDY) is directed by this Decision; review resumes on the reworked branch.
- Merging pull request 28 still needs Caleb's approval of that merge, and stage C's closure still needs his real drag by hand.


[watercooler_write: authorized by github:calebjacksonhoward — Caleb Howard, in session 2026-12-13, shown the proposed amendment (one locked write path for all library writers, the pane as a view holding addresses, destination-first cross-set moves, undo checked under the lock) and asked "Do you approve the amendment?": "I approve the amendment".]

<!-- Entry-ID: 01M9QAFZHWWMG0HWPG3H248M1C -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T09:29:13Z
Index: 8
Role: scribe
Type: Note
Title: Library program complete: stages A, B and C merged

Spec: planner-architecture

- **Stage A:** pull request 26, `48da8bb`: sets are templates, no silent overwrite, the pane follows the folder.
- **Stage B:** pull request 27, `e697851`: `open`, `new-set`, and the companion's append-only `open` request (0.1.4, running in the working browser).
- **Stage C:** pull request 28, `070f0e1`: the library pane as a tree edited by drag and drop, on one locked store shared by every writer. Closed at library-stage-c-tree (Closure entry); Caleb's drag by hand passed.

Issues 21 to 25 are closed. Open in the repository: issue 29, a pre-existing main-tree bug found during stage C.

Caleb's request in library:0 (01M9Q2KXFZ53VPYJ0A5AS7FSCZ): "define and manage URLs, Tab Groups, and full windows ... assemble a new window ... and then deploy it as a running window". All of it is now available in the GUI and on the command line.

<!-- Entry-ID: 01M9QBR9DTC7V5Z0ERNX8T89A8 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T10:12:19Z
Index: 9
Role: scribe
Type: Note
Title: Released in tabwright 0.2.0

Spec: pm

Stages A, B and C (pull requests 26, 27 and 28) shipped in tabwright 0.2.0 on 2026-12-13, as recorded on `release-0-2-0`. PyPI: https://pypi.org/project/tabwright/0.2.0/

The companion extension in 0.2.0 has the same code as 0.1.4, which runs in the working browser; reloading it only updates the version shown.

This thread and its three stage threads are now set to CLOSED.

<!-- Entry-ID: 01M9QE768H8V4NGAVNY25S3XDS -->
