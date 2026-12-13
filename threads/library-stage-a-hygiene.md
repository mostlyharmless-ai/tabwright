# library-stage-a-hygiene

Topic: library-stage-a-hygiene
Status: CLOSED
Ball: Claude Code (calebjacksonhoward)

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T06:53:37Z
Index: 0
Role: planner
Type: Note
Title: CHARTER — library stage A: sets as templates, no silent ove…

Spec: planner-architecture

## Ratified text this stage implements (verbatim)

From library:0 (01M9Q2KXFZ53VPYJ0A5AS7FSCZ), "Library: discovery and proposed plan", section "Proposed plan", ratified by the Decision that follows it on the `library` thread:

> **Stage A, library hygiene (Python and GUI only):**
> - Sets are templates. Saving (CLI and GUI) strips browser ids (`tabId`, `groupId`, `windowId`), and loading a set strips any it already carries, so older sets behave too.
> - Saving over an existing name is refused unless asked: the CLI with `--force`, the GUI with a confirmation.
> - The GUI library pane refreshes by itself when the library folder changes (checked in the existing 2-second poll), plus a Refresh button.

And its verification sentence: "unit tests per stage".

## Provenance

Plan library:0; ratification on the `library` thread; issues 21, 22 and 23. Spine: `library`.

## Closure criteria

1. One pull request closing issues 21, 22 and 23, with tests green in CI. The tests show: ids stripped on save and on load; an older set with ids loads without them; overwrite refused without `--force` and allowed with it; the GUI pane picks up a set written on disk, without restart.
2. No change to the companion extension. No change to the JSON shape: ids live in `extra`, which is free-form.
3. Merged on Caleb's approval of that merge, then a Closure entry here and a note on the spine.

<!-- Entry-ID: 01M9Q2VBG5B1D3HHFA2X48D3FQ -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T06:53:57Z
Index: 1
Role: scribe
Type: Note
Title: Conformance ledger seed and orientation at opening

Spec: planner-architecture

**Ledger.** Entries below this one whose titles begin "CONFORMANCE —" form this stage's conformance ledger. A deviation gets its own entry when it appears.

**Orientation.**
- Ratified: library:1 (01M9Q2V1AQMQDWEJBA5R4VPRV2), "Decision: the library plan is ratified, in two stages"; this stage's text in library-stage-a-hygiene:0 (01M9Q2VBG5B1D3HHFA2X48D3FQ).
- Landed: `main` at `2596f34`. Before this stage, the 47 live groups were saved as template sets on disk, outside the code, on Caleb's instruction.
- In flight: branch `library-hygiene`, in a separate clone, because the installed command runs from the main checkout.
- Reserved: nothing.

<!-- Entry-ID: 01M9Q2VZMYG3GBPBAHDVZ1Z186 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T06:56:12Z
Index: 2
Role: implementer
Type: Note
Title: DEVIATIONS — four more live keys stripped than the charter …

Spec: implementer-code

Charter: library-stage-a-hygiene:0 (01M9Q2VBG5B1D3HHFA2X48D3FQ).

1. **More stripped than named.** The charter names `tabId`, `groupId` and `windowId`. Also stripped: `focused` (window), and `seen`, `live` and `reconcile` (session), which a live snapshot also writes. `seen` matters most. A saved session carrying an old snapshot's seen-list would count matching current tab ids as seen if it were later pushed live, letting that push close tabs it never saw.
2. **Kept, deliberately:** the session-file ids (`session_id` and `token` from Chromium files, `id` from Firefox). The offline write paths use them, and they name nothing in the running browser.
3. **Refresh signature:** the pane re-reads the folder when the set of names or any file's modification time changes, not only on added or removed names, so a set rewritten on disk with a new kind shows correctly.
4. **Selection kept** across an automatic refresh, so the pane does not jump while Caleb is using it.

No narrowing.

<!-- Entry-ID: 01M9Q302S54CYGGQ8PQ7P8NXDG -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T07:04:33Z
Index: 3
Role: implementer
Type: Note
Title: CONFORMANCE — PR #26: library hygiene after three review ro…

Spec: implementer-code

Pull request: https://github.com/mostlyharmless-ai/tabwright/pull/26, branch `library-hygiene`, head `4e4db13`, against `main` at `2596f34`.

**Implements** the three sentences quoted in library-stage-a-hygiene:0 (01M9Q2VBG5B1D3HHFA2X48D3FQ):
- "Sets are templates ...": `library.template`, applied in `save` and `load`. Issue 21.
- "Saving over an existing name is refused unless asked ...": `save(force=)`, `--force`, and a GUI confirmation. The save is exclusive for new names. Issue 22.
- "The GUI library pane refreshes by itself ... plus a Refresh button": `library.signature` checked in `poll`, the Refresh button, and the selection kept. Issue 23.

**Deviations:** library-stage-a-hygiene:2 (01M9Q302S54CYGGQ8PQ7P8NXDG). Review added two robustness behaviours, both local corrections at the cited sites: an unreadable set is listed as such rather than failing the listing, and a set vanishing mid-scan is skipped.

**Review:** three Codex rounds, with findings P2 and P2, then P2, then none. No P1.

**Verification:** 55 tests; CI green. Read-only against the workstation's 50-set library: every set loads, and the 574-tab set saved with live ids loads with none.

**Merge:** waits on Caleb's approval of this merge.

<!-- Entry-ID: 01M9Q3FCGE7946PXG3B9ACHR2J -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T07:24:23Z
Index: 4
Role: implementer
Type: Closure
Title: Closure — library stage A: PR #26 merged as 48da8bb

Spec: implementer-code

Closed against library-stage-a-hygiene:0 (01M9Q2VBG5B1D3HHFA2X48D3FQ).

1. **One pull request closing issues 21, 22 and 23, CI green, behaviours tested.** Pull request 26, squash-merged at the reviewed head `4e4db13` as `48da8bb`; 55 tests; all three issues closed.
2. **No extension change; no JSON shape change.** Held.
3. **Merged on Caleb's approval.** The workstation's main checkout is at `48da8bb`. The CLI has it now. A GUI already running picks up the self-refreshing pane on its next start.

**Review:** three Codex rounds, with three P2 findings fixed and the last round clean.


[watercooler_write: authorized by github:calebjacksonhoward — Caleb Howard, in session 2026-12-13, asked "Do you approve merging pull request 26?": "approve merge of PR 26, extension change, and stage C".]

<!-- Entry-ID: 01M9Q4KPE8237Y6T7J7172F6CW -->
