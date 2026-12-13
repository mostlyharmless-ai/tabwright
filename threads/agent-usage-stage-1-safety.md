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

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T01:45:05Z
Index: 3
Role: implementer
Type: Note
Title: DEVIATIONS — three additions beyond the charter text, and o…

Spec: implementer-code

Recorded as they stand in the work about to be opened as a pull request. Charter: agent-usage-stage-1-safety:0 (01M9PH4WP1M01XJ4NZY3CNYG50).

1. **The GUI can override the guard after asking.** The charter says apply refuses unless an explicit `--replace` is given. The guard lives in `live.apply`, which the GUI's "Apply (bridge)" also calls, and the GUI has no flags. On a refusal the GUI now shows the refusal text and asks "Close them and apply anyway?"; yes retries with replace. Without this, a tree loaded from a file or a named set could never be applied from the GUI, which worked before. The question is the GUI's form of the explicit `--replace`.

2. **The guard also covers the MCP `push` tool, which gains no override.** A consequence of placing the guard in `live.apply`. The MCP server is untouched in this stage, so an MCP live push of a session that was not read live is now refused with no way to force it. That is the safe direction, and the MCP surface is stage 3's subject.

3. **`/.local/` added to `.gitignore`.** Not in the charter. It keeps the local conformance drafts the branch gate reads out of the repository.

4. **Sequence.** The code and its scratch-profile verification were done before the ratification was recorded and before this charter was posted, in an uncommitted clone, while the Decision write was awaiting Caleb's approval. No branch, commit or pull request preceded the charter.

Narrowing, none: every sentence of the charter's quoted text is implemented. The refusal message words the reason differently from the charter's example sentence and gives the count of tabs, as the charter asks.

<!-- Entry-ID: 01M9PH6DHFVV6QVX8PFKX8FRSP -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T01:46:15Z
Index: 4
Role: implementer
Type: Note
Title: CONFORMANCE — PR #14: close guard, truthful live dry-run, -…

Spec: implementer-code

Pull request: https://github.com/mostlyharmless-ai/tabwright/pull/14, branch `agent-safety`, commit `7f6b088`, against `main` at `2092e87`.

**Implements:** the whole of the text quoted in agent-usage-stage-1-safety:0 (01M9PH4WP1M01XJ4NZY3CNYG50), "CHARTER — stage 1, safety", ratified by agent-usage:6 (01M9PH430VS6CWQF7RSJ0HC0HG).

**Items covered, by charter sentence:**
- "`--version`": `cli.py`, parser. Issue 3.
- "a four-field issue template": `.github/ISSUE_TEMPLATE/agent-friction.md`. Issue 4. The label was created when the issues were filed.
- "The live snapshot records the tab ids it saw in the session's `extra`": `live.snapshot`, key `seen`.
- "take a fresh snapshot and compute the change by id": `live.change`, called from `live.apply` and from the dry-run branch of `cli.emit`.
- "`--dry-run --live` prints that change (counts on stderr, the full list with `--json`)": `cli.emit`. Issue 5. The close and open lists are also printed on stderr, which is more than the sentence asks.
- "Apply refuses (exit 1, reason on stderr) ... unless an explicit `--replace`": `live.apply`, `--replace` in the sink flags. Issue 6.
- Verification sentences: three unit tests added; the three scratch-profile cases observed and recorded in the pull request body and at agent-usage:5 (01M9PFK3DXDT0KR0SYCEDF05RT).

**Deviations:** agent-usage-stage-1-safety:3 (01M9PH6DHFVV6QVX8PFKX8FRSP), "DEVIATIONS — three additions beyond the charter text, and one of sequence": the GUI override after asking; the guard reaching the MCP `push` tool with no override; `/.local/` in `.gitignore`; code written before the charter was posted. No narrowing.

**Not verified:** the Firefox live bridge; the GUI override dialog by hand.

**Merge:** waits on review and on Caleb's approval of this merge.

<!-- Entry-ID: 01M9PH8HW2M4XRC0H6VXQC98YX -->
