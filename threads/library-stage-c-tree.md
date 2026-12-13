# library-stage-c-tree

Topic: library-stage-c-tree
Status: OPEN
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
