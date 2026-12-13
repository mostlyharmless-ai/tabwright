# library-stage-c-tree

Topic: library-stage-c-tree
Status: CLOSED
Ball: Claude Code (calebjacksonhoward)

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T07:32:08Z
Index: 0
Role: planner
Type: Note
Title: CHARTER — library stage C: the library pane as a tree, edit…

Spec: planner-architecture

## Ratified text this stage implements (verbatim)

From library:2 (01M9Q31GZMF74WJGKZ6ANFYZJE), "Proposed amendment: the library pane becomes a tree, edited by drag and drop", ratified by library:4 (01M9Q4KD74ANAZ8YZ9Q5WMSHP1), section "Proposed design":

> **The pane is a tree.** Each set is a top-level row (name and kind). Under it are its windows, groups and tabs, drawn like the main tree: groups in their colour, tab titles with URLs, collapsed by default. It still re-reads the folder when files change, keeping what is expanded and selected.
>
> **Editing happens in place, and every edit writes the affected set files at once:**
> - **Drag within the library** moves: a tab between groups or sets, a group between windows or sets, reordering. The rules are the main tree's: tabs go into groups or windows, groups into windows, and nothing nests deeper.
> - **Drag from the main tree onto empty library space** makes a new set from what was dragged. It asks for a name, offering the group's title. Dropped onto a set, it copies into that set.
> - **Drag from the library into the main tree** inserts a copy at the drop point. This replaces "Load into selected".
> - **Rename in place** (double-click or F2): set names and group titles.
> - **Right-click:** Colour, Delete (a set, or a node inside one), Duplicate, New set from URLs…, Open in browser.
> - **Undo** (Ctrl+Z in the pane) reverts the last library edit, restoring the files it wrote. Without it, a mis-drop silently edits saved sets.
> - Copies are templates, as in stage A.

And from library:4: "Stage C is the GUI library tree with drag and drop, in-place rename, right-click actions and undo, plus the GUI forms 'New set from URLs…', 'Open in browser' and 'Deploy window'. Issues 24 and 25 close when stage C lands." The "Deploy window" form, from library:0 (01M9Q2KXFZ53VPYJ0A5AS7FSCZ): "'Deploy window' on a window in the tree, which applies that window alone and additively, not the whole tree."

Verification, from library:2: "offscreen Qt tests driving each drop (library to library, main tree to library, library to main tree), checking the files on disk after each; undo restoring them; rename and delete. Then a check by hand in the real GUI, since synthesized drag events do not prove that a real drag feels right."

## Provenance

Plan library:0; amendments library:2 and library:3, ratified by library:4; issues 24 and 25. Predecessor: stage B, pull request 27, on which this branch is stacked because "Open in browser" and "Deploy window" use its `open` request. Spine: `library`.

## Closure criteria

1. One pull request closing issues 24 and 25, with tests green in CI, covering the verification sentence above.
2. The check by hand in the real GUI, done by Caleb, since only he can drag in his session. It is recorded here.
3. Merged on Caleb's approval of that merge, after stage B.

<!-- Entry-ID: 01M9Q51WMJ54AKMB3FNJP3K687 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T07:43:23Z
Index: 1
Role: implementer
Type: Note
Title: DEVIATIONS — library tree: buttons removed in favour of in-…

Spec: implementer-code

Charter: library-stage-c-tree:0 (01M9Q51WMJ54AKMB3FNJP3K687).

1. **Buttons removed.**
   - "Load into selected" is gone, as ratified: dragging into the main tree replaces it.
   - The "Rename" and "Delete" buttons are also gone, since F2 or double-click renames and right-click or the Delete key deletes.
   - Kept or added below the pane: Save selected as…, New set from URLs…, Undo, Refresh.
2. **Addition:** the Delete key removes the selection, after a confirmation, as right-click Delete does.
3. **A set row cannot be dragged.** Moving a whole set inside another set is not in the design, and dropping onto a set copies into it.
4. **Several nodes dragged onto empty library space make one set:** windows make a session, and tabs and groups make a window. The design spoke of one node.
5. **No fallback in the GUI for an older companion.** "Open in browser" and "Deploy window" show "reload the extension" instead of falling back to a reconcile as the CLI does. A GUI user can act on the message at once, and the fallback's race is what the companion request exists to remove.
6. **Reading of the verification sentence:** the offscreen tests call the drop handlers with the target the drop resolves to, not synthesized Qt drag events, which do not work reliably offscreen. The real drag is covered by the check by hand in the closure criteria.

No narrowing.

<!-- Entry-ID: 01M9Q5PFK57DHPW46N4YBZE2X0 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T08:03:19Z
Index: 2
Role: implementer
Type: Note
Title: CONFORMANCE — PR #28 after four review rounds: a mechanism …

Spec: implementer-code

Pull request: https://github.com/mostlyharmless-ai/tabwright/pull/28, branch `library-tree`, head `bd442c8`, stacked on `library-deploy` (pull request 27).

**Implements** the design quoted in library-stage-c-tree:0 (01M9Q51WMJ54AKMB3FNJP3K687): the tree, the drags, rename in place, the right-click actions, undo, New set from URLs…, Open in browser, Deploy window. Deviations: library-stage-c-tree:1 (01M9Q5PFK57DHPW46N4YBZE2X0). Deviation 3 is revised by round 1: a set row now drags out as a copy, though it is still never moved within the library.

**Review rounds (Codex):**
1. Two P2: whole sets could not be dragged out; a group selected with its own tab broke edits. Fixed.
2. Three P2: undo could overwrite outside changes; removal compared by value; main-tree drags duplicated tabs. Fixed. The same value comparison in the main tree's own drag code predates this stage and is filed as issue 29.
3. One P1 and two P2: a stale GUI copy could overwrite a CLI or agent change; a refresh during a dialog deleted rows in use; a non-UTF-8 set could not be deleted. After three rounds of findings in the same subsystem (the GUI and other writers sharing the library), this was answered with one mechanism, stated per intent-alignment-canon:3 (01M02768EC853A3EFZA3NAVHB4):
   - (a) An edit writes only files whose bytes are exactly what the pane last read; otherwise it refuses, re-reads and names the set. Undo works in bytes. No re-read happens during the pane's own dialogs, in-place renames or drags.
   - (b) It rides stage A's ratified "Saving over an existing name is refused unless asked": nothing is silently overwritten.
   - (c) Not built: merging, file locks, or folder watching beyond the existing poll.
4. Two P2: the context menu was not held; multi-selections kept click order. Fixed in `bd442c8`.

The P1 streak stood at one; the trip-wire did not fire.

**State:** 75 tests; CI green on `bd442c8`. Round 5 could not run because the reviewer (Codex) hit its usage limit, resetting at 02:17 local time. Closure criterion 2, Caleb's real drag by hand, is still to do.

<!-- Entry-ID: 01M9Q6TZZM172FVKJB20GSXZVY -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T08:55:13Z
Index: 3
Role: planner
Type: Note
Title: DESIGN NOTE — trip-wire halt after review round 14: how far…

Spec: planner-architecture

**The halt.** Review rounds 13 and 14 of pull request 28 each produced a new P1 in the same subsystem, the library's file writes. Per intent-alignment-canon:3 (01M02768EC853A3EFZA3NAVHB4), the review-fix loop stops here until the missing design is written down (this entry) and Caleb directs. The branch head is `252dd85`. No code has changed since round 14.

## How we got here

The ratified design, library:2 (01M9Q31GZMF74WJGKZ6ANFYZJE), says "every edit writes the affected set files at once" and that undo restores "the files it wrote". Fourteen rounds have pushed what "safe" means for those writes, one finding at a time:

- **Round 3:** the pane writes a file only if it is byte-identical to what it last read.
- **Rounds 6 and 7:** multi-file edits and undo are all-or-nothing.
- **Round 13:** never write in place; stage the new contents, then rename atomically.

Round 14 asks for the remaining two steps:

1. **Commit-phase failure (P1).** A multi-file change stages every file, then renames each over its target. If a later rename (or a deletion) fails, the earlier renames stay, so a move between two sets is left half done while the GUI reports "not changed". A rename on the same filesystem fails only for unusual causes, such as the folder's permissions changing at that instant or a target replaced by a directory. Disk space cannot cause it.
2. **Check-to-commit race (P2).** Between the pane's byte check and its rename, a CLI or agent save of the same set can land and be overwritten. The window is the time to stage and rename, milliseconds. Closing it needs a lock that both the CLI and the GUI take.

## Options

**A. Complete the protocol.**
- A library-wide lock file (an advisory `flock`) taken by every writer, CLI and GUI alike, from the check through the commit.
- Commit-phase rollback: before the renames, hard-link each original to a backup, which costs no disk space; on failure, rename the backups back; on success, remove them.
- Mechanism: (a) the above; (b) rides the ratified "every edit writes the affected set files at once" and stage A's rule against silent overwrite; (c) builds no journal and no crash recovery beyond removing leftover staged and backup files at the next start.
- Cost: a cross-process protocol in the CLI as well as the GUI, more tests, and probably more review rounds. It goes well beyond what library:2 described.

**B. Stop at the current mechanism and document the two residual windows.**
- The README states that the pane's protection against outside changes covers changes made before an edit starts, not a save landing in the same few milliseconds.
- It also states that a multi-file edit is atomic against a full disk, but not against a filesystem error at the instant of renaming.
- An issue is filed for option A, to do later as its own stage if wanted.

## Recommendation

**B, with A filed as an issue.** The library is written by one person's GUI and an occasional CLI or agent save. The race needs two writers within milliseconds on the same set, and the commit failure needs a filesystem fault at the moment of rename. Neither can be caused by the disk filling up, which round 13 did fix. Option A adds a locking protocol to every writer for risks of that size. If the library ever gains concurrent automated writers (several agents saving sets), A becomes worth it, and the issue keeps it ready.

Independently of this, closure criterion 2 is still open: Caleb's real drag by hand.

<!-- Entry-ID: 01M9Q9T18CQV7KDT6VGDG3QGDY -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T08:59:10Z
Index: 4
Role: planner
Type: Note
Title: PROPOSED AMENDMENT — library writes through one locked stor…

Spec: planner-architecture

For Caleb's approval. Supersedes the two options in the design note before this entry ("DESIGN NOTE — trip-wire halt after review round 14"), written after looking at all fourteen review rounds together, at Caleb's prompt.

## Why: what the fourteen rounds have in common

The findings on pull request 28 fall into four families:

1. **The GUI's copy goes stale against files other programs write**, about 7 findings: undo overwriting a CLI change; a stale copy saved over an agent's change (P1); rows deleted under an open dialog or menu; the rename check; the check-to-write race.
2. **Multi-file edits are not atomic**, 4 findings: a half-written move; a half-applied undo; truncation on a full disk (P1); a failed rename mid-commit (P1).
3. **Malformed or unreadable files**, 5 findings. This class is already fixed at the root: the model checks field types, and a fuzz test guards it.
4. **Ordinary interaction bugs**, about 6 findings, each already fixed.

Families 1 and 2 share one cause. The ratified design, library:2 (01M9Q31GZMF74WJGKZ6ANFYZJE), says "every edit writes the affected set files at once", which makes the files the model. The implementation does not honour that:

- **The pane edits a cache.** It holds an in-memory copy of every set, edits the copy and writes it back, and its rows point into the copy, so every refresh invalidates them. That is family 1.
- **A move between sets is two file writes,** with nothing making them one action. That is family 2.

Review has been rediscovering, one round at a time, the transaction layer this needs. The patches built so far are byte snapshots, holds during dialogs, rollback and staging, and the next would be a lock. The amendment replaces them with one design.

## The amended design

**1. One write path, locked.** `library.py` owns every write to the library, for the CLI, the GUI and agents alike, through one operation:

> `library.edit(names, change)`: take an exclusive lock on the library folder (an advisory `flock` on `.lock` inside it), read the named sets fresh from disk, call `change(sets)`, write each changed set by staging it beside its target and renaming it over the target, then release the lock.

- `save`, `rename` and `delete` in the CLI take the same lock.
- Readers (`load`, `names`) take no lock: a rename is atomic, so a reader sees a set's old bytes or its new bytes, never a mixture.
- Because the check and the write happen under one lock, "unchanged since read" holds by construction. The pane's byte snapshots and stale checks go.

**2. The pane is a view.**
- Each row holds an address, the set name plus the index path inside the set, and never a live object.
- An edit is a description against addresses ("move the item at A to position i under B", "set the title at A"), applied by `library.edit` to a fresh read.
- If an address no longer resolves, because the set changed elsewhere, the edit is refused with a message and the pane re-reads.
- A refresh may happen at any moment. The holds around dialogs and the context menu go; the only hold kept is during an in-place rename, while Qt's editor is open.

**3. Cross-set moves never lose data.** A move between two sets is two steps, in this order, each inside the same lock and each an atomic single-file write:
- write the destination with the item added;
- then write the source with it removed.

If the second step fails, the item exists in both sets and the pane says so. It is never in neither. Multi-file rollback goes.

**4. Undo.**
- Each step keeps the bytes of the files it touched, before and after.
- Undo runs as a `library.edit` and restores only if every file still has the step's "after" bytes, checked under the lock; otherwise it refuses with a message and keeps the step.
- Restores are written in the order that duplicates rather than loses, as in 3.

## Mechanism, per the fix-side rule (intent-alignment-canon:3, 01M02768EC853A3EFZA3NAVHB4)

- **(a) Built:** the lock and `library.edit`; addresses in the view; destination-first ordering; undo under the lock.
- **(b) Rides:** library:2's "every edit writes the affected set files at once" and "Undo ... restoring the files it wrote", and stage A's ratified rule that a set is never silently overwritten (library:0, 01M9Q2KXFZ53VPYJ0A5AS7FSCZ).
- **(c) Not built:** a journal or crash recovery beyond removing leftover staged files when the lock is next taken; merging of concurrent edits (a conflicting edit is refused, not merged); locking for readers; any change to the companion extension or to the JSON shape.

## What changes in pull request 28

- **Removed:** the pane's set cache used for editing, the byte-snapshot stale checks, the dialog and menu holds, and multi-file rollback.
- **Added:** the lock and `library.edit` in `library.py`; address-based edits in `gui_library.py`; the CLI's `save`, `rename` and `delete` taking the lock.
- **Kept unchanged:** the user-facing behaviour of every interaction in library:2, the field-type validation, and the fuzz test.

## Verification

- Unit tests:
  - Two writers contending for the lock (a second process blocks, then sees the first's result).
  - An edit whose address no longer resolves is refused.
  - A cross-set move whose second write fails leaves a duplicate, not a loss.
  - Undo refused after an outside change, and undo applied otherwise.
  - Every existing pane test, rewritten against addresses.
- A CLI-plus-GUI concurrency test: a CLI `save` racing a pane edit on the same set never loses either change; one is applied and the other refused.
- Then review rounds as before. The review ledger gets a `Directed:` line citing Caleb's approval of this amendment.

## What a yes covers

Reworking pull request 28 to this design, including the CLI writers' use of the lock. Merging still needs a separate approval.

## If no

Option B of the previous note: merge pull request 28 as it is, with the two residual windows from round 14 documented in the README, and this design filed as an issue.

<!-- Entry-ID: 01M9QA17WKSNA91TP0YYFP1B43 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T09:14:01Z
Index: 5
Role: implementer
Type: Note
Title: REWORK — pull request 28 rebuilt to the ratified amendment;…

Spec: implementer-code

Implements library-stage-c-tree:4 (01M9QA17WKSNA91TP0YYFP1B43), ratified by library:7 (01M9QAFZHWWMG0HWPG3H248M1C).

**By point of the amended design:**
1. **One write path, locked:** `library.locked()` (`flock` on `.lock`, clearing leftover staged files on entry) and `library.edit(names, change)`. `save`, `rename` and `delete` take the lock and return undo steps. Each file is written by staging and then renaming.
2. **The pane is a view:** rows hold an address (set name and child indexes) and the node shown there. Every edit is a `change` against a fresh read, with `resolve` refusing an address that no longer leads to what was shown. Removed: the edit cache, byte snapshots, stale checks, dialog and menu holds, and multi-file rollback.
3. **Destination-first:** `move_within` returns the target set first. A failure on the second write raises `library.Partial` carrying the step, which the pane records for undo while telling the user the item may be in two sets.
4. **Undo:** `library.restore(step)` under the lock checks every file's "after" bytes, then writes in reverse order.

**Readings, recorded as deviations:**
- **Refresh during a drag.** The pane still skips refreshing while a drag from it is in progress, besides during an in-place rename, which the amendment names. A refresh mid-drag would empty the selection the drop reads. It is now a convenience, not a safety measure, since the drop resolves addresses against a fresh read anyway.
- **Unreadable sets in `edit`** are passed to the change as `library.UNREADABLE`: deletable and replaceable, never editable.
- **An address resolving to something different from what was shown is refused,** compared by value. The amendment says "If an address no longer resolves"; an index that now points at another item is treated as not resolving.

**Verification:** 85 tests. The stage C GUI tests were rewritten against addresses, and these were added:
- an edit merging with an outside change elsewhere in the same set;
- an address now pointing elsewhere, refused;
- a failed two-set move leaving a duplicate, with the destination written first;
- a failed undo duplicating and keeping its step;
- two writers on one set, serialized, with both changes surviving;
- a save of a new name under contention, refused.

The CLI's `save`, `rename` and `delete` were also exercised on a scratch copy of the library.

<!-- Entry-ID: 01M9QAWEAEDF7NTNX92V5ZTVXN -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T09:22:15Z
Index: 6
Role: implementer
Type: Note
Title: CONFORMANCE — PR #28 on the amended design: rounds 15 and 1…

Spec: implementer-code

Pull request 28, head `02097dc`, based on `main`. It implements library-stage-c-tree:0 (01M9Q51WMJ54AKMB3FNJP3K687) as amended by library:7 (01M9QAFZHWWMG0HWPG3H248M1C). The rework is recorded in the "REWORK" entry on this thread.

**Review on the amended design:**
- **Round 15:** one P1 and two P2, all implementation slips inside the design: a target captured after a dialog rather than before; a menu row reused after a re-read; a part-way undo blocking its retry. Each was fixed locally with a test. The P1 streak since the `Directed:` line is one.
- **Round 16:** no findings.

**Closure criteria:**
1. **One pull request closing issues 24 and 25, tests green:** 88 tests; CI green on Python 3.12 and 3.13.
2. **The real drag by hand:** still to do, by Caleb.
3. **Merged on Caleb's approval of that merge:** waits on criterion 2.

<!-- Entry-ID: 01M9QBBH4E3BVQVNG94VA7W9SN -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T09:29:04Z
Index: 7
Role: implementer
Type: Closure
Title: Closure — library stage C: PR #28 merged as 070f0e1; the dr…

Spec: implementer-code

Closed against library-stage-c-tree:0 (01M9Q51WMJ54AKMB3FNJP3K687), as amended by library:7 (01M9QAFZHWWMG0HWPG3H248M1C).

1. **One pull request closing issues 24 and 25, tests green.** Pull request 28, squash-merged at the reviewed head `02097dc` as `070f0e1`; 88 tests; CI green; issues 24 and 25 closed.
2. **The real drag by hand:** done by Caleb in the branch's GUI on a copy of his library. His words: "the drags work well".
3. **Merged on Caleb's approval.** The workstation's main checkout is at `070f0e1`; the installed GUI has the library tree on its next start.

**Review:** sixteen Codex rounds.
- Rounds 13 and 14 tripped the halt in intent-alignment-canon:3 (01M02768EC853A3EFZA3NAVHB4).
- Looking at all fourteen rounds together, at Caleb's prompt, showed one design weakness: an edit cache over a multi-file store with no transactions. That led to the amendment in library:7.
- The two rounds on the amended design found three local slips (round 15), then nothing (round 16).

**Left open, outside this stage:** issue 29, the main tree's own drag code comparing by value.


[watercooler_write: authorized by github:calebjacksonhoward — Caleb Howard, in session 2026-12-13, after the drag-by-hand check of the branch's GUI on a copy of his library: "the drags work well; approve merge of PR 28".]

<!-- Entry-ID: 01M9QBR0P6J2AQKA6ZN198JSEQ -->
