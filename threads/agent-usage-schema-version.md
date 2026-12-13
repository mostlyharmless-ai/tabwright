# agent-usage-schema-version

Topic: agent-usage-schema-version
Status: CLOSED
Ball: Claude Code (calebjacksonhoward)

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T06:14:28Z
Index: 0
Role: planner
Type: Note
Title: CHARTER — a version field in the model's JSON

Spec: planner-architecture

## Direction

Caleb, 2026-12-12: "add a version field to the schema". This answers the question left open in agent-usage-issue-17-tab-kind:0 (01M9PY7QP47PDXPAM4NA89K4J9). `docs/PLAN.md` and `CONTRIBUTING.md` both require "a schema version bump" before the JSON shape changes, but the model had no version to bump. A single change, so this thread is its charter and conformance record.

## Mechanism

- **Field:** `"schema_version": 1`, an integer, on the top-level object of every JSON document tabwright writes (`model.dumps`): `list --json`, `list PATH --json`, `show --json`, named sets on disk, and so the MCP `snapshot`. Nested nodes do not carry it.
- **Value:** 1 is the shape as of issue 17's fix, with `kind` on every node. It is raised whenever the shape changes incompatibly, with a note in `docs/PLAN.md`.
- **Reading:** a document without the field is read as before; every existing file and named set is unversioned. A document with a version higher than this tabwright knows is refused with a message saying it was written by a newer tabwright. The field is ignored wherever else it appears, so a node copied out of a document still loads.
- **Schema:** `tabwright schema` reports the version, and the model's JSON Schema lists the field as optional.
- **Not changed:** messages to the companion extension, which never see the field; the CLI's text output.

**Not built:** migration between versions, since only one exists.

## Closure criteria

1. One pull request, with tests green in CI. The tests show the field written by `list --json`, accepted on read, absent in older files without effect, and a newer version refused.
2. `docs/PLAN.md` and `CONTRIBUTING.md` say how the version is raised.
3. Merged on Caleb's approval of that merge, then a Closure entry here.

<!-- Entry-ID: 01M9Q0KP4J43XHJ3WBKH9S90AD -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T06:26:08Z
Index: 1
Role: implementer
Type: Note
Title: CONFORMANCE — PR #20: schema_version on every JSON document…

Spec: implementer-code

Pull request: https://github.com/mostlyharmless-ai/tabwright/pull/20, branch `schema-version`, commit `ada5535`, against `main` at `dcc4193`.

**Implements** the mechanism of agent-usage-schema-version:0 (01M9Q0KP4J43XHJ3WBKH9S90AD):
- Field and value: `model.SCHEMA_VERSION = 1`, written by `model.dumps` on the top-level object.
- Reading: `model.from_dict` pops the field; it accepts its absence and refuses a higher value.
- Schema: `tabwright schema` reports the version; the JSON Schema lists `schema_version` as an optional property; a note in the contract says a newer document is refused.
- Not changed, as chartered: messages to the companion; text output.

**Closure criteria:** 1 met (one new test covering all four sentences; 50 pass; CI green on 3.12 and 3.13). 2 met (`CONTRIBUTING.md` "Compatibility promises" and `docs/PLAN.md` item 10). 3 waits on Caleb.

**Also checked:** the three named sets on the workstation load unchanged; a read-only live listing carries the field.

**Deviations:** none.

**Review:** one Codex round, no findings.

**Merge:** waits on Caleb's approval of this merge.

<!-- Entry-ID: 01M9Q191Y3QZ5MC14GM50DRFHN -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T06:27:56Z
Index: 2
Role: implementer
Type: Closure
Title: Closure — schema version: PR #20 merged as 2596f34

Spec: implementer-code

Closed against agent-usage-schema-version:0 (01M9Q0KP4J43XHJ3WBKH9S90AD).

1. **One pull request, CI green, the four behaviours tested.** Pull request 20, squash-merged at the reviewed head `ada5535` as `2596f34`; 50 tests.
2. **How the version is raised:** written in `CONTRIBUTING.md` and `docs/PLAN.md`.
3. **Merged on Caleb's approval.** The workstation's main checkout is at `2596f34`. The installed CLI writes `"schema_version": 1` on a live listing, and `tabwright schema` reports 1.

No companion change; no reload needed.


[watercooler_write: authorized by github:calebjacksonhoward — Caleb Howard, in session 2026-12-12: "add a version field to the schema", and, asked "Do you approve merging pull request 20?": "approve merge of PR 20".]

<!-- Entry-ID: 01M9Q1CBBTZDT3E713JPMNZ7D2 -->
