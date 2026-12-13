# issue-29-identity

Topic: issue-29-identity
Status: OPEN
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
