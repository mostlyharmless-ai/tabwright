# agent-usage-stage-2-reads

Topic: agent-usage-stage-2-reads
Status: OPEN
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
