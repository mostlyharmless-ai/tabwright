# agent-usage-schema-version

Topic: agent-usage-schema-version
Status: OPEN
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
