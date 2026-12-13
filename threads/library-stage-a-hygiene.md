# library-stage-a-hygiene

Topic: library-stage-a-hygiene
Status: OPEN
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
