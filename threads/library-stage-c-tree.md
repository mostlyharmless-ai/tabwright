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
