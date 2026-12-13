# agent-usage-issue-17-tab-kind

Topic: agent-usage-issue-17-tab-kind
Status: CLOSED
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

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T05:35:48Z
Index: 1
Role: implementer
Type: Note
Title: CONFORMANCE — PR #19: group tabs carry kind; malformed sess…

Spec: implementer-code

Pull request: https://github.com/mostlyharmless-ai/tabwright/pull/19, branch `issue-17-tab-kind`, commit `777aa6f`, against `main` at `f6b0c62`.

**Implements** the text and mechanism of agent-usage-issue-17-tab-kind:0 (01M9PY7QP47PDXPAM4NA89K4J9):
- "Write `"kind": "tab"` for group tabs too": `model.to_dict`.
- Older files still load: `model.from_dict` treats a node with a `url` and no `kind` as a tab.
- "a `KeyError` from loading should not be reported as 'no such node'": `from_dict` raises `ValueError` naming the problem, and `cli.load_session` reports it as "not a valid session", exit 1.

**Deviations:** none. The schema-version question is stated in the charter and in `docs/PLAN.md` as left open, not decided.

**Verification:** 49 tests (1 new, covering all four closure sentences); CI green on Python 3.12 and 3.13; a read-only live listing of the working session through the branch writes `kind` on every group tab.

**Review:** one Codex round, no findings.

**Merge:** waits on Caleb's approval of this merge.

<!-- Entry-ID: 01M9PYCW457RZ1C0YR9NBBBDQZ -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T05:38:51Z
Index: 2
Role: implementer
Type: Closure
Title: Closure — issue 17: PR #19 merged as dcc4193

Spec: implementer-code

Closed against agent-usage-issue-17-tab-kind:0 (01M9PY7QP47PDXPAM4NA89K4J9).

1. **One pull request closing issue 17, CI green, the four behaviours tested.** Pull request 19, squash-merged at the reviewed head `777aa6f` as `dcc4193`; 49 tests; issue 17 closed.
2. **Merged on Caleb's approval.** The workstation's main checkout is at `dcc4193`. The installed CLI's live listing writes `kind` on every group tab.

No companion change, so no reload is needed. Left open, as the charter said: whether the schema gets a version field.

The repository has no open issues.


[watercooler_write: authorized by github:calebjacksonhoward — Caleb Howard, in session 2026-12-12: "go ahead and fix issue 17", and, asked "Do you approve merging pull request 19?": "approve merge of PR 19".]

<!-- Entry-ID: 01M9PYJF9CGN5J46MMRN9ECFAA -->
