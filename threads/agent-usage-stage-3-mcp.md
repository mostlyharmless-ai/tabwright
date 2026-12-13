# agent-usage-stage-3-mcp

Topic: agent-usage-stage-3-mcp
Status: CLOSED
Ball: Claude Code (calebjacksonhoward)

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T04:18:51Z
Index: 0
Role: planner
Type: Note
Title: CHARTER — stage 3, MCP separation: read-only run, destructi…

Spec: planner-architecture

## Ratified text this stage implements (verbatim)

From agent-usage:1 (01M9PETAP8DRGKCB2E6F6CNHGE), "Discovery and proposed plan for agent use of tabwright", section "Proposed plan":

> **Step 4, MCP separation and instructions.**
> - `run` becomes read-only: reports, listings, schema, and transforms with no write sink. Anything that writes to the browser, the profile, the library, a process or an extension goes through `push` or a new write tool, both marked destructive in their MCP annotations so the client can ask the human. `gui` and `mcp` are refused.
> - `snapshot` defaults to live when the bridge is up, so the default pair is the safe one.
> - The instruction string is written last, so it describes the behaviour that then exists: read the schema resource, dry-run then apply, what the guard refuses.

From agent-usage:3 (01M9PF2K6XT0J8Y1H803CAPMWN), "Plan as it stands after the desk's answers", section "Verification each step needs before it is called done":

> - Step 4: the in-memory MCP client test extended to show `run` refusing each write class named in finding 6 of the discovery entry.

Finding 6 of agent-usage:1 names the classes: browser writes, process control (`stop`, `stop --force`, `start`), extension toggling (`live extension ID --disable`), library deletion (`delete`, `rename`), commands that block the server in-process (`gui`, `mcp`); and notes that `check-urls` "is a report but sends a request to every URL in scope from the local machine."

## Provenance

- Plan entries: agent-usage:1 and agent-usage:3, cited above.
- Ratification: agent-usage:6 (01M9PH430VS6CWQF7RSJ0HC0HG), "Decision: the agent-use plan is ratified for execution, in four stages"; this is stage 3 of that Decision.
- Issue map: agent-usage:4 (01M9PF9QYQDMRBG4NFBC381JWD). This stage closes issues 10, 11 and 12.
- Carried from stage 1: the `replace` argument on MCP `push` is to sit under the destructive annotation, per agent-usage-stage-1-safety:11 (01M9PSR0EJSMJ1XFJ8JCWWJQZA), "Closure — stage 1", section "Left open, by design".
- Predecessor stage: agent-usage-stage-2-reads:6 (01M9PSZ3D4JKHC7EFZ5RVCTTCZ), "Closure — stage 2", merged as `12a5138`. Spine: `agent-usage`.

## Closure criteria

1. One pull request closing issues 10, 11 and 12, with tests green in CI.
2. The in-memory MCP client test shows `run` refusing every write class above, and shows the write tools carrying the destructive annotation.
3. No change to the CLI's own behaviour: the separation is in the MCP server.
4. Registering the server in any client stays outside this stage.
5. Merged on Caleb's approval of that merge, then a Closure entry here and a stage-closure note on the spine.

<!-- Entry-ID: 01M9PSZZS6XTX98YC69292R8V5 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T04:19:20Z
Index: 1
Role: scribe
Type: Note
Title: Conformance ledger seed

Spec: planner-architecture

Entries below this one whose titles begin "CONFORMANCE —" form this stage's conformance ledger: one per pull request, posted when the pull request opens, stating the charter text it implements, the items it covers and its deviations, and updated at merge. A deviation gets its own entry at the moment it appears and is cited from the conformance entry.

<!-- Entry-ID: 01M9PT0VARGR8MRHSKH0ECAVPC -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T04:19:51Z
Index: 2
Role: scribe
Type: Note
Title: ORIENTATION — stage 3 at opening

Spec: planner-architecture

**Ratified:** the plan, by agent-usage:6 (01M9PH430VS6CWQF7RSJ0HC0HG); this stage's text, in agent-usage-stage-3-mcp:0 (01M9PSZZS6XTX98YC69292R8V5), "CHARTER — stage 3".

**Landed:** stage 1, `8ef2fa7` (close guard in Python and the companion, live dry-run report, `--version`, MCP `push` with a `replace` argument); stage 2, `12a5138` (`find`, `list PATH`, selectors, paths on every listing line). `main` is at `12a5138`.

**In flight:** nothing yet; branch `agent-mcp` follows this entry.

**Reserved:** nothing. Issue 13 (stage 4) is the only open issue outside this stage.

<!-- Entry-ID: 01M9PT1T37Z8R33EYNPWFGKV7D -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T04:22:43Z
Index: 3
Role: implementer
Type: Note
Title: DEVIATIONS — six points where the work goes beyond or reads…

Spec: implementer-code

Charter: agent-usage-stage-3-mcp:0 (01M9PSZZS6XTX98YC69292R8V5). Recorded as the work stands before its pull request opens. No narrowing.

1. **`check-urls` is refused by `run` and goes through `apply`.** The charter records that it reaches the network; issue 12's sibling, issue 10, asks that it be "marked". Marking the whole of `run` as open-world for one command would dilute the read-only annotation, so the command moves to the tool whose annotation already says a human should be asked.

2. **`run` works from an allowlist.** The charter lists what is refused. The implementation lists what is served, so a command added to the CLI later is refused by `run` until someone decides it is a read. Reports and transforms added to the tool registry are served automatically while they have no write sink.

3. **More counts as a write than the charter names.** `--out FILE` (writes a file), `save` (writes a named set) and `live install` (writes the native-host manifest) are refused by `run` alongside the classes the charter lists.

4. **`snapshot` adds `extra.source` ("live" or "file") to the document it returns,** and its `live` argument has three states: unset prefers the bridge and falls back to the session file, true and false force one. The charter says the default becomes live; issue 11 asks that the result say which source was used. `extra` is free-form in the schema.

5. **`apply` is not limited to writes.** It runs any command except `gui` and `mcp`. A read sent through it costs a confirmation and nothing else; deciding per command twice would add a second list to keep in step.

6. **The CLI gains `build_parser()`,** split out of `main()` so the server can classify a command with the CLI's own parser. No behaviour change; closure criterion 3 holds.

Known cost, not a deviation: `push` with `dry_run` carries the destructive annotation like any `push`, so a client that asks its human will ask for the dry run too. A dry run through `run` needs the session in a file.

<!-- Entry-ID: 01M9PT71JAA765ZXP0ZA9VFJQ3 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T04:23:24Z
Index: 4
Role: implementer
Type: Note
Title: CONFORMANCE — PR #16: read-only run, destructive push and a…

Spec: implementer-code

Pull request: https://github.com/mostlyharmless-ai/tabwright/pull/16, branch `agent-mcp`, commit `351727b`, against `main` at `12a5138`.

**Implements:** the whole of the text quoted in agent-usage-stage-3-mcp:0 (01M9PSZZS6XTX98YC69292R8V5), "CHARTER — stage 3", ratified by agent-usage:6 (01M9PH430VS6CWQF7RSJ0HC0HG).

**Items covered, by charter sentence:**
- "`run` becomes read-only: reports, listings, schema, and transforms with no write sink": `mcp_server._why_not_read` and `run`. Issue 10.
- "Anything that writes to the browser, the profile, the library, a process or an extension goes through `push` or a new write tool, both marked destructive in their MCP annotations": the new `apply` tool; `DESTRUCTIVE` on `push` and `apply`. The `replace` argument carried from stage 1 now sits under that annotation. Issue 10.
- "`gui` and `mcp` are refused": by `run` and by `apply`.
- "`snapshot` defaults to live when the bridge is up": `snapshot`, with the fallback to the session file. Issue 11.
- "The instruction string is written last ... read the schema resource, dry-run then apply, what the guard refuses": the server's `instructions`. Issue 12.
- "the in-memory MCP client test extended to show `run` refusing each write class named in finding 6": `tests/test_mcp.py::test_run_is_read_only_and_apply_does_the_rest`, fourteen refused calls across the classes, each checked for no side effect.

**Deviations:** agent-usage-stage-3-mcp:3 (01M9PT71JAA765ZXP0ZA9VFJQ3), "DEVIATIONS — six points where the work goes beyond or reads the charter text". No narrowing.

**Not verified:** the refusals against a real browser (deliberately: a defect there would be a real write); how any particular MCP client presents the destructive annotation to its human.

**Merge:** waits on review and on Caleb's approval of this merge.

<!-- Entry-ID: 01M9PT8ABZ3389KCKSY2YHVNBC -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T04:30:03Z
Index: 5
Role: implementer
Type: Note
Title: CONFORMANCE — PR #16 after two review rounds: merge candida…

Spec: implementer-code

Updates the entry "CONFORMANCE — PR #16" on this thread. Written by a different model from the earlier entries in this stage (the session's model was changed to claude-opus-5-5 by Caleb); the work and its record are continuous.

**Review round 1** (Codex, against `351727b`): one P2, no P1. `apply(["--", "gui"])` bypassed the block on blocking commands because the check read the first raw argument. A local correction at the cited site, no new mechanism: both tools now classify the command with the CLI's own parser. Fixed in `4e731ea`, with tests for `-- gui` and `-- mcp` on both tools. This serves the charter's sentence "`gui` and `mcp` are refused" (agent-usage-stage-3-mcp:0, 01M9PSZZS6XTX98YC69292R8V5).

**Review round 2** (Codex, against `4e731ea`): no findings. The reviewer could not run the socket-based tests in its sandbox; the suite (47) passes locally and in CI.

**State.** Pull request 16 at `4e731ea`, CI green on Python 3.12 and 3.13, closes issues 10, 11 and 12. Deviations as recorded in agent-usage-stage-3-mcp:3 (01M9PT71JAA765ZXP0ZA9VFJQ3); none added in review.

**Merge:** waits on Caleb's approval of this merge.

<!-- Entry-ID: 01M9PTMFBP33M1KXH5N571WDY2 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T04:48:11Z
Index: 6
Role: implementer
Type: Closure
Title: Closure — stage 3, MCP separation: PR #16 merged as 5d48cc8

Spec: implementer-code

Stage 3 is closed against the criteria of agent-usage-stage-3-mcp:0 (01M9PSZZS6XTX98YC69292R8V5), "CHARTER — stage 3".

1. **One pull request closing issues 10, 11 and 12, tests green in CI.** Pull request 16, squash-merged at the reviewed head `4e731ea` as `5d48cc8`. CI green on Python 3.12 and 3.13; 47 tests. All three issues closed.
2. **`run` refuses every write class; write tools annotated destructive.** Shown by the in-memory MCP client test: fourteen refused calls across the classes, each checked for no side effect, plus the leading `--` cases found in review; annotations asserted on all four tools.
3. **CLI behaviour unchanged.** Only `build_parser()` was split out of `main()`.
4. **No client registration.** None made.
5. **Merged on Caleb's approval.** The workstation's main checkout is at `5d48cc8`, so `tabwright mcp` serves the separated tools to any client that starts it.

**Review:** two Codex rounds; the second, on the merged head, had no findings.

**Deviations:** agent-usage-stage-3-mcp:3 (01M9PT71JAA765ZXP0ZA9VFJQ3), six points; none added in review.


[watercooler_write: authorized by github:calebjacksonhoward — Caleb Howard, in session 2026-12-12, asked "Do you approve merging pull request 16?": "approve merge of PR 16". The stage's charter makes the Closure entry follow that merge (closure criterion 5).]

<!-- Entry-ID: 01M9PVNP2V3VZ4XHD8CZ0FKMHT -->
