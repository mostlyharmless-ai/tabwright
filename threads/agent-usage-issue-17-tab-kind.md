# agent-usage-issue-17-tab-kind

Topic: agent-usage-issue-17-tab-kind
Status: OPEN
Ball: Claude Code (calebjacksonhoward)

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T05:32:59Z
Index: 0
Role: planner
Type: Note
Title: CHARTER — issue 17: tabs inside a group carry "kind" in the…

Spec: planner-architecture

## Direction

Caleb, 2026-12-12, after the agent-use plan closed at agent-usage:15 (01M9PY33P2EJ6A3AGCJ89N8DZY): "go ahead and fix issue 17". This is outside the five ratified stages; it is a single fix, so this thread is its charter and conformance record, not a new stage of the plan.

## Text this implements (verbatim, from issue 17, section "Fix")

> Write `"kind": "tab"` for group tabs too. Readers that ignore unknown keys are unaffected; the archivers' compatibility surface (`list --file FILE --json`) gains a key it should always have had. Separately, a `KeyError` from loading should not be reported as "no such node".

## Mechanism

- `model.to_dict` writes each group tab through `to_dict`, so it carries `"kind": "tab"`, as the schema already requires.
- `model.from_dict` keeps reading files written before this change: a group's tabs, and a window item that has a `url` and no `kind`, are read as tabs. Any other node without a `kind`, or missing a required field, raises `ValueError` naming what is wrong.
- The CLI reports a session file that fails to load as "not a valid session", exit 1, never as a missing node path.

**Not built:** a schema version field. `docs/PLAN.md` asks for "a schema version bump" before the JSON shape changes, but the schema has no version to bump. The change is additive and makes the output match the published schema; it is noted in `docs/PLAN.md`, and whether to introduce a version field is left to Caleb.

## Closure criteria

1. One pull request closing issue 17, with tests green in CI. The tests show group tabs carrying `kind`; a group tab moved out by editing JSON loading as a loose tab; old files without `kind` on tabs still loading; and a malformed session reported as such.
2. Merged on Caleb's approval of that merge, then a Closure entry here.

<!-- Entry-ID: 01M9PY7QP47PDXPAM4NA89K4J9 -->
