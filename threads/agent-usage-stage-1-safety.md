# agent-usage-stage-1-safety

Topic: agent-usage-stage-1-safety
Status: OPEN
Ball: Claude Code (calebjacksonhoward)

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T01:44:15Z
Index: 0
Role: planner
Type: Note
Title: CHARTER — stage 1, safety: housekeeping, truthful live dry-…

Spec: planner-architecture

## Ratified text this stage implements (verbatim)

From agent-usage:1 (01M9PETAP8DRGKCB2E6F6CNHGE), "Discovery and proposed plan for agent use of tabwright", section "Proposed plan":

> **Step 1, housekeeping.** `--version`. The `agent-friction` label and a four-field issue template (command, expected, happened, version).
>
> **Step 2, truthful dry-run and the close guard (Python only, no extension change).**
> - The live snapshot records the tab ids it saw in the session's `extra`.
> - Before any live apply or live dry-run, take a fresh snapshot and compute the change by id: tabs to close, to open, to move.
> - `--dry-run --live` prints that change (counts on stderr, the full list with `--json`).
> - Apply refuses (exit 1, reason on stderr) when it would close a tab the session's source snapshot never saw: "browser changed since the snapshot, N new tabs, read again". A session with no seen-list (file, named set, compose) is refused for the same reason unless an explicit `--replace` says closing everything else is intended.
> - Refusing and re-reading is chosen over silently keeping the new tabs because keeping them needs a placement rule and an extension change; the refusal is a few lines and is correct.

From agent-usage:3 (01M9PF2K6XT0J8Y1H803CAPMWN), "Plan as it stands after the desk's answers", section "Verification each step needs before it is called done":

> - Steps 1 and 3: unit tests; no browser involved.
> - Step 2: unit tests for the change computation, then a scratch Brave profile (per `CONTRIBUTING.md`, never the working profile) showing three cases: a tab opened after the snapshot makes the push refuse; a session without ids refuses without `--replace`; the dry-run's close and open lists match what the apply then does.

## Provenance

- Plan entries: agent-usage:1 and agent-usage:3, cited above.
- Ratification: agent-usage:6 (01M9PH430VS6CWQF7RSJ0HC0HG), "Decision: the agent-use plan is ratified for execution, in four stages"; this is stage 1 of that Decision.
- Issue map: agent-usage:4 (01M9PF9QYQDMRBG4NFBC381JWD). This stage closes issues 3, 4, 5 and 6.
- Binding constraint: `docs/PLAN.md` lines 33 to 35, the `list --file FILE --json` compatibility surface. Nothing outside `extra` may change shape.
- Predecessor stage: none. Spine: `agent-usage`.

## Closure criteria

1. One pull request closing issues 3, 4, 5 and 6, with tests green in CI.
2. The three scratch-profile cases recorded with their observed results.
3. No change to the companion extension and none to the model's JSON shape outside `extra`.
4. Merged on Caleb's approval of that merge, then a Closure entry here and a stage-closure note on the spine.

<!-- Entry-ID: 01M9PH4WP1M01XJ4NZY3CNYG50 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T01:44:30Z
Index: 1
Role: scribe
Type: Note
Title: Conformance ledger seed

Spec: planner-architecture

Entries below this one whose titles begin "CONFORMANCE —" form this stage's conformance ledger: one per pull request, posted when the pull request opens, stating the charter text it implements, the items it covers and its deviations, and updated at merge. A deviation gets its own entry at the moment it appears and is cited from the conformance entry.

<!-- Entry-ID: 01M9PH5B4PC8MZ80QYPM9C3JM8 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T01:44:56Z
Index: 2
Role: scribe
Type: Note
Title: ORIENTATION — stage 1 at opening

Spec: planner-architecture

**Ratified:** the plan, by agent-usage:6 (01M9PH430VS6CWQF7RSJ0HC0HG); this stage's text, in agent-usage-stage-1-safety:0 (01M9PH4WP1M01XJ4NZY3CNYG50), "CHARTER — stage 1, safety".

**Landed:** nothing merged. The `agent-friction` label exists on the repository. Issues 3 to 13 are filed, per agent-usage:4 (01M9PF9QYQDMRBG4NFBC381JWD).

**In flight:** the stage's code and tests, written and verified before this thread existed and reported at agent-usage:5 (01M9PFK3DXDT0KR0SYCEDF05RT), "Safety work written and verified on a scratch profile". Uncommitted in a separate clone; branch and pull request follow this entry.

**Reserved:** nothing. Stages 2 to 4 are not open.

<!-- Entry-ID: 01M9PH658WYNPMW8KZ2E7XBZN0 -->
