# issue-29-identity

Topic: issue-29-identity
Status: CLOSED
Ball: Claude Code (calebjacksonhoward)

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T09:43:52Z
Index: 0
Role: planner
Type: Note
Title: CHARTER — issue 29: find, index and remove model nodes by i…

Spec: planner-architecture

## Direction

Caleb, 2026-12-13: "fix issue 29". A single fix, so this thread is its charter and conformance record.

## Text this implements (verbatim, from issue 29, section "Expected")

> the main tree finds, indexes and removes by identity, as the library pane now does.

## Scope, wider than the issue's wording

Model nodes are dataclasses, so two tabs with the same URL, title and flags compare equal. The same value-based lookups the issue names in the GUI main tree (`gui.container_of`, `gui.move_node`, and the GUI's drop, ungroup and group-tabs) also appear in the CLI's `drop` and in the `move` and `color` tools (`tools.move`, `tools.color`). With duplicate tabs, any of them can act on the twin instead of the node it was given. The intent of the issue is "act on the node named", so all of them are fixed. Recorded as a deviation from the issue's wording.

## Mechanism

Three helpers in `model.py`, `index_of`, `contains` and `remove`, match by identity (`is`). Every site above uses them instead of `in`, `.index` and `.remove` on lists of nodes. The library pane already does this and is unchanged.

## Closure criteria

1. One pull request closing issue 29, with tests showing, for a session holding identical tabs in two places, that the GUI drop, ungroup, group-tabs and drag (`move_node`), and the CLI `drop`, `move` (with `--before`) and `color`, each act on the node named and not its twin.
2. Merged on Caleb's approval of that merge, then a Closure entry here.

<!-- Entry-ID: 01M9QCK3CP1RBE9FX6TPNJNEP7 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T09:47:28Z
Index: 1
Role: implementer
Type: Note
Title: CONFORMANCE — PR #30: identity matching everywhere; merge c…

Spec: implementer-code

Pull request: https://github.com/mostlyharmless-ai/tabwright/pull/30, branch `issue-29-identity`, head `08ce3b4`, against `main` at `070f0e1`.

**Implements** issue-29-identity:0 (01M9QCK3CP1RBE9FX6TPNJNEP7): `model.index_of`, `model.contains` and `model.remove`, used at every value-based site.
- **GUI:** `container_of`, `move_node`, drop, ungroup, group-tabs, `path_of`.
- **CLI and tools:** `drop`, `tools.move` (with `--before`) and `tools.color`.

**Deviation:** the scope is wider than the issue's wording (the main tree), as stated in the charter. Nothing else.

**Verification:**
- 90 tests, 2 new, covering every site with identical tabs in two places.
- Both new tests fail against the code before this change, checked by setting the source changes aside.
- CI green on Python 3.12 and 3.13.

**Review:** one Codex round, with no findings.

**Merge:** waits on Caleb's approval of this merge.

<!-- Entry-ID: 01M9QCSP7FXZ3RMN0RA2XKK6D8 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T09:51:04Z
Index: 2
Role: implementer
Type: Closure
Title: Closure — issue 29: PR #30 merged as 0e55fc6

Spec: implementer-code

Closed against issue-29-identity:0 (01M9QCK3CP1RBE9FX6TPNJNEP7).

1. **One pull request closing issue 29, every named site tested with identical tabs.** Pull request 30, squash-merged at the reviewed head `08ce3b4` as `0e55fc6`; 90 tests; the two new tests fail on the old code; CI green. Issue 29 is closed.
2. **Merged on Caleb's approval.** The workstation's main checkout is at `0e55fc6`, so the installed CLI and GUI have the fix.

**Review:** one Codex round, with no findings. The tabwright repository has no open issues.


[watercooler_write: authorized by github:calebjacksonhoward — Caleb Howard, in session 2026-12-13: "fix issue 29", and, asked "Do you approve merging pull request 30?": "approve merge of PR 30".]

<!-- Entry-ID: 01M9QD099NJW8J3KHJDB51MDWN -->
