# agent-usage-stage-2-reads

Topic: agent-usage-stage-2-reads
Status: CLOSED
Ball: Claude Code (calebjacksonhoward)

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T02:27:53Z
Index: 0
Role: planner
Type: Note
Title: CHARTER — stage 2, narrow reads and selection by name: find…

Spec: planner-architecture

## Ratified text this stage implements (verbatim)

From agent-usage:1 (01M9PETAP8DRGKCB2E6F6CNHGE), "Discovery and proposed plan for agent use of tabwright", section "Proposed plan":

> **Step 3, narrow reads and selection by name.**
> - `list [PATH]`, and tab paths printed in the tree.
> - A selector accepted wherever a path is: a group by title, a tab by URL or title substring. Exactly one match resolves; zero or several is exit 1 with the matching paths and titles listed, so the agent can disambiguate by path once and say the name in conversation.

From agent-usage:3 (01M9PF2K6XT0J8Y1H803CAPMWN), "Plan as it stands after the desk's answers", sections "Settled by the answers" and "Changed by the answers":

> - **Selectors:** `group:TITLE` is a case-insensitive exact match; `tab:TEXT` is a substring match on URL or title; a window prefix (`w1/group:TITLE`) narrows the search. Zero or several matches exit 1 and list the matching paths and titles. Never first-match.

> - **A `find TEXT` report command is added.** A selector must resolve to exactly one node, so it cannot answer a question whose normal answer is several tabs. `find` returns every matching tab with its path, window, and group title, as text or `--json`. It is read-only and belongs in the tool registry beside `find-duplicates`.
> - **`list PATH --json` prints the node at the path** (a group, a window or a tab) in the existing model shape for that kind. The session-level output of `list --json` is unchanged, so the archivers' compatibility surface (`docs/PLAN.md:33-35`) is untouched.
> - **Selectors work in every command that takes a path**, because they resolve in `model.find`; `export group:TITLE --format urls` follows with no further work.
> - Within step 3 the order is: `find`, `list PATH`, tab paths in the tree, then selectors.

And its verification sentence: "Steps 1 and 3: unit tests; no browser involved."

## Provenance

- Plan entries: agent-usage:1 and agent-usage:3, cited above.
- Ratification: agent-usage:6 (01M9PH430VS6CWQF7RSJ0HC0HG), "Decision: the agent-use plan is ratified for execution, in four stages"; this is stage 2 of that Decision.
- Issue map: agent-usage:4 (01M9PF9QYQDMRBG4NFBC381JWD). This stage closes issues 7, 8 and 9.
- Binding constraint: `docs/PLAN.md`, the `list --file FILE --json` compatibility surface.
- Predecessor stage: agent-usage-stage-1-safety:0 (01M9PH4WP1M01XJ4NZY3CNYG50), merged as `8ef2fa7`. Spine: `agent-usage`.

## Closure criteria

1. One pull request closing issues 7, 8 and 9, with tests green in CI.
2. `list --json` with no path produces byte-for-byte the output it produced before, shown by a test.
3. Read-only against the working browser at most; no live write is needed to verify this stage.
4. Merged on Caleb's approval of that merge, then a Closure entry here and a stage-closure note on the spine.

<!-- Entry-ID: 01M9PKMSV0A9EXMQQKYW4EMQTJ -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T02:28:12Z
Index: 1
Role: scribe
Type: Note
Title: Conformance ledger seed

Spec: planner-architecture

Entries below this one whose titles begin "CONFORMANCE —" form this stage's conformance ledger: one per pull request, posted when the pull request opens, stating the charter text it implements, the items it covers and its deviations, and updated at merge. A deviation gets its own entry at the moment it appears and is cited from the conformance entry.

<!-- Entry-ID: 01M9PKNBTARF0W1KKYD1T7P3J3 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T02:29:05Z
Index: 2
Role: scribe
Type: Note
Title: ORIENTATION — stage 2 at opening

Spec: planner-architecture

**Ratified:** the plan, by agent-usage:6 (01M9PH430VS6CWQF7RSJ0HC0HG); this stage's text, in agent-usage-stage-2-reads:0 (01M9PKMSV0A9EXMQQKYW4EMQTJ), "CHARTER — stage 2".

**Landed:** stage 1, pull request 14, `8ef2fa7` on `main`: close guard in Python and in the companion, live dry-run report, `--version`, issue template. Its closure waits on the companion reload in the working browser, per agent-usage:8 (01M9PKNK7GDNTJ7Z5KX5Q69CXF).

**In flight:** nothing yet; branch `agent-reads` follows this entry.

**Reserved:** nothing. Open issues outside this stage: 10, 11, 12 (stage 3), 13 (stage 4).

<!-- Entry-ID: 01M9PKPZEEJT79RXTFSKCR5BKF -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T02:32:34Z
Index: 3
Role: implementer
Type: Note
Title: DEVIATIONS — five additions beyond the charter text

Spec: implementer-code

Charter: agent-usage-stage-2-reads:0 (01M9PKMSV0A9EXMQQKYW4EMQTJ). Recorded as the work stands before its pull request opens. No narrowing: every sentence of the quoted text is implemented.

1. **Every line of the text listing starts with a full path, groups included.** The charter says "tab paths printed in the tree". Group lines used to carry a bare `g3`; they now carry `w0/g3`, and tab lines `w0/g3/t1` or `w0/t5`, so any line's first word can be handed back as a path. The text listing is commentary, not the JSON compatibility surface; it grows about a tenth (68 KB to 75 KB on the live session).

2. **`list PATH` shows the node's tabs without `--tabs`.** A narrow read of a group that omitted its tabs would be useless.

3. **Two selector forms the charter does not name:** a tab index after a group title (`group:TITLE/t2`), and a selector after any index prefix (`w0/g2/tab:TEXT`), not only a window prefix. `tab:TEXT` runs to the end of the path so that TEXT can be a URL fragment containing slashes.

4. **Registry plumbing.** A tool function now receives the session as well as its scope node (so `find` can report session paths), and a tool option may be positional (`find TEXT`). The GUI passes the session the same way. With `--json`, a report that carries both text and data prints the data.

5. **`find` with no match exits 0 with empty output.** The charter does not say. A report that found nothing is not a refusal; the JSON form carries `count: 0`.

<!-- Entry-ID: 01M9PKXC7R22V08J5G2NYTMWWW -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T02:33:14Z
Index: 4
Role: implementer
Type: Note
Title: CONFORMANCE — PR #15: find, list PATH, tab paths, selectors

Spec: implementer-code

Pull request: https://github.com/mostlyharmless-ai/tabwright/pull/15, branch `agent-reads`, commit `8d2ba17`, against `main` at `8ef2fa7`.

**Implements:** the whole of the text quoted in agent-usage-stage-2-reads:0 (01M9PKMSV0A9EXMQQKYW4EMQTJ), "CHARTER — stage 2", ratified by agent-usage:6 (01M9PH430VS6CWQF7RSJ0HC0HG).

**Items covered, by charter sentence:**
- "A `find TEXT` report command ... every matching tab with its path, window, and group title, as text or `--json` ... in the tool registry beside `find-duplicates`": `tools.find_tabs`, registered as `find`. Issue 8.
- "`list [PATH]`" and "`list PATH --json` prints the node at the path ... The session-level output of `list --json` is unchanged": `cli.cmd_list`; the unchanged output is asserted byte-for-byte in `tests/test_cli.py`. Issue 7.
- "tab paths printed in the tree": `cli.tree`, built on the new `model.walk`. Issue 7.
- "`group:TITLE` is a case-insensitive exact match; `tab:TEXT` is a substring match on URL or title; a window prefix narrows the search. Zero or several matches exit 1 and list the matching paths and titles. Never first-match": `model.find` and `model._one`. Issue 9.
- "Selectors work in every command that takes a path, because they resolve in `model.find`; `export group:TITLE --format urls` follows": tested with `export`.
- "unit tests; no browser involved": three tests added, 45 pass. Beyond the charter's ask, the commands were also run read-only against the working browser; results are in the pull request body.

**Deviations:** agent-usage-stage-2-reads:3 (01M9PKXC7R22V08J5G2NYTMWWW), "DEVIATIONS — five additions beyond the charter text". No narrowing.

**Merge:** waits on review and on Caleb's approval of this merge.

<!-- Entry-ID: 01M9PKYK9BFVYKH1P8BCS8AJVE -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T02:38:04Z
Index: 5
Role: implementer
Type: Note
Title: CONFORMANCE — PR #15 after two review rounds: merge candida…

Spec: implementer-code

Updates the entry "CONFORMANCE — PR #15: find, list PATH, tab paths, selectors" on this thread.

**Review round 1** (Codex, against `8d2ba17`): two P2, no P1. Both were local corrections at the cited site, no new mechanism.
1. The tab-index fallback of `group:TITLE/t2` also fired when the full title matched several groups, resolving to an unrelated tab. This contradicted the charter's "Never first-match" (agent-usage-stage-2-reads:0, 01M9PKMSV0A9EXMQQKYW4EMQTJ). The fallback is the third deviation recorded in agent-usage-stage-2-reads:3 (01M9PKXC7R22V08J5G2NYTMWWW); it now applies only when no group has the full title. Fixed in `2809693`, with a test.
2. `find` crashed when the GUI passed an empty text field. Fixed in `2809693`, with a test.

**Review round 2** (Codex, against `2809693`): no findings. The reviewer could not run the socket-based tests in its sandbox; the suite (45) passes locally and in CI.

**State.** Pull request 15 at `2809693`, CI green on Python 3.12 and 3.13, closes issues 7, 8 and 9. Closure criterion 2 (unchanged `list --json`) is asserted by a test. No live write was made.

**Merge:** waits on Caleb's approval of this merge.

<!-- Entry-ID: 01M9PM7EJQRCEDNJC9V5E9GTD3 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T04:18:22Z
Index: 6
Role: implementer
Type: Closure
Title: Closure — stage 2, narrow reads and selection by name: PR #…

Spec: implementer-code

Stage 2 is closed against the criteria of agent-usage-stage-2-reads:0 (01M9PKMSV0A9EXMQQKYW4EMQTJ), "CHARTER — stage 2".

1. **One pull request closing issues 7, 8 and 9, tests green in CI.** Pull request 15, squash-merged at the reviewed head `2809693` as `12a5138`. CI green on Python 3.12 and 3.13; 45 tests. All three issues closed.
2. **`list --json` with no path unchanged.** Asserted byte-for-byte in `tests/test_cli.py`.
3. **No live write.** None was made; the commands were run read-only against the working browser.
4. **Merged on Caleb's approval.** The workstation's main checkout is at `12a5138`, so `find`, `list PATH` and the selectors are in the installed command for every session.

**Review:** two Codex rounds; the second, on the merged head, had no findings.

**Deviations:** agent-usage-stage-2-reads:3 (01M9PKXC7R22V08J5G2NYTMWWW), five additions, one of them corrected in review (the tab-index fallback after a group title).


[watercooler_write: authorized by github:calebjacksonhoward — Caleb Howard, in session 2026-12-12, asked "do you approve merging pull request 15 (stage 2: find, list PATH, selectors)?": "approve merge of PR 15". The stage's charter makes the Closure entry follow that merge (closure criterion 4).]

<!-- Entry-ID: 01M9PSZ3D4JKHC7EFZ5RVCTTCZ -->
