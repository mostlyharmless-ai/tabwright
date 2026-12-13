# agent-usage-stage-1-safety

Topic: agent-usage-stage-1-safety
Status: CLOSED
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

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T01:49:34Z
Index: 5
Role: planner
Type: Note
Title: DESIGN NOTE — review round 1 found two holes the charter's …

Spec: planner-architecture

Review round 1 (Codex, on pull request 14 at `7f6b088`) produced two P1 findings. Both are real. Both need a mechanism the charter, agent-usage-stage-1-safety:0 (01M9PH4WP1M01XJ4NZY3CNYG50), excludes in the words "Python only, no extension change" and in closure criterion 3. Under the protocol's fix-side rule, intent-alignment-canon:3 (01M02768EC853A3EFZA3NAVHB4), a fix with no ratified mechanism is a design proposal: the loop stops here and Caleb directs. No code has changed since the review.

## The findings

1. **Race.** The guard snapshots and checks in Python, then sends `apply`. The extension queries the tabs again when it runs. A tab opened between the two requests is closed. The window is short, not zero.
2. **Scope mismatch.** The extension's `snapshot` reads normal windows only; its `apply` builds the close set from every tab in every window type. A tab in a popup or app window is in no snapshot, so the guard and the dry-run never see it, and a live apply closes it. Read from `extension/background.js` (the `windowTypes: ["normal"]` in `snapshot`, the bare `chrome.tabs.query({})` in `apply`); not yet observed in a browser. It predates this stage.

The charter's own sentence "Refusing and re-reading is chosen ... the refusal is a few lines and is correct" is wrong on the second point: a Python-side refusal cannot be correct while the extension closes tabs the snapshot cannot contain.

## Proposed mechanism

(a) **What is built.** The check moves to where the closing happens:
- `apply` in the extension limits itself to tabs in normal windows, the same set `snapshot` reports. Tabs in popup and app windows are never touched.
- Python sends the session's seen-list and the replace flag with the `apply` request. Before changing anything, the extension computes its close set and, if any tab in it is outside the seen-list and replace is not set, refuses with an error. Nothing has been ungrouped or moved at that point.
- The Python preflight stays. It gives the dry-run its report and the readable refusal, and it still protects against the race-free cases when an old companion is loaded.
- The companion's version goes to 0.1.2, and `live status` reports when the loaded companion is older than the guard.

(b) **What it rides.** The charter's intent sentence, "Apply refuses (exit 1, reason on stderr) when it would close a tab the session's source snapshot never saw", and the existing request protocol (`{op, ...params}` in, `{ok, error}` out), which already carries a refusal to the CLI as exit 1.

(c) **What is deliberately not built.** No automatic keeping of unseen tabs; no change to how groups are dissolved and rebuilt (issue 13); no snapshot of popup or app windows; no new request type.

## What a yes costs

- An extension change, so verification on a scratch profile again, including a popup-window case, and the Firefox bridge is touched without being exercised unless a scratch Firefox run is added.
- An operator step: after merge, the companion in the working browser must be reloaded (the service worker is cached), or the old one keeps running with only the Python preflight.

## If no

Pull request 14 merges as it is: it closes the common cases (stale snapshot, session without ids) and leaves both holes, which would be filed as issues and stated in the README as known limits.

## Recommendation

Yes. The second finding means a live apply can close a tab that no read of the browser would ever have shown; a guard that leaves that open does not deliver what this stage is for.

<!-- Entry-ID: 01M9PHEMF80BQX1FXBGBZTB45M -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T02:04:32Z
Index: 6
Role: planner
Type: Decision
Title: Decision: charter amended — the close guard is enforced ins…

Spec: planner-architecture

## What is decided

The charter of this stage, agent-usage-stage-1-safety:0 (01M9PH4WP1M01XJ4NZY3CNYG50), is amended as proposed in agent-usage-stage-1-safety:5 (01M9PHV1FHMT1YQ1EQK2S7SP3P), "DESIGN NOTE — review round 1 found two holes the charter's 'no extension change' cannot close".

- The words "Python only, no extension change" and closure criterion 3's "No change to the companion extension" are withdrawn for this stage. The rest of criterion 3 stands: no change to the model's JSON shape outside `extra`.
- The mechanism in section "Proposed mechanism", parts (a), (b) and (c) of that note, is the ratified design for the fix: apply limited to tabs in normal windows; the seen-list and the replace flag sent with the `apply` request and checked by the extension before it changes anything; the Python preflight kept; companion version 0.1.2 with `live status` reporting an older companion.
- Added closure criteria: a scratch-profile case showing a tab in a popup window survives a live apply, and a case showing the extension itself refuses an unseen close.

## What it does not cover

Anything in part (c) of the note; issue 13; merging. Reloading the companion in the working browser after merge is Caleb's step.


[watercooler_write: authorized by github:calebjacksonhoward — Caleb Howard, in session 2026-12-12. Shown the two review findings and the choice between amending the charter to allow a small extension change (recommended) or merging as it is, he answered: "Go with your recommendation, please."]

<!-- Entry-ID: 01M9PJA1K6638EE4SHKW2QY9CB -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T02:04:57Z
Index: 7
Role: scribe
Type: Note
Title: CORRECTION — wrong identifier in the amendment Decision's c…

Spec: planner-architecture

The Decision agent-usage-stage-1-safety:6 (01M9PJA1K6638EE4SHKW2QY9CB), "Decision: charter amended — the close guard is enforced inside the extension, on normal windows only", cites the design note with an identifier that does not exist. The author wrote it without reading it back from the thread.

The correct citation is agent-usage-stage-1-safety:5 (01M9PHEMF80BQX1FXBGBZTB45M), "DESIGN NOTE — review round 1 found two holes the charter's 'no extension change' cannot close". The index and the title in the Decision are right; only the identifier in parentheses is wrong. The Decision amends the charter as that note proposes; nothing else in it changes.

<!-- Entry-ID: 01M9PJASR4P8RPV35K63M8T3EN -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T02:13:36Z
Index: 8
Role: implementer
Type: Note
Title: CONFORMANCE — PR #14 update after three review rounds: amen…

Spec: implementer-code

Updates agent-usage-stage-1-safety:4 (01M9PH8HW2M4XRC0H6VXQC98YX), "CONFORMANCE — PR #14". Pull request 14 is at `8baf6ef`; CI passes on Python 3.12 and 3.13; 41 tests.

## What was added since the first conformance entry

Implements the mechanism ratified in agent-usage-stage-1-safety:6 (01M9PJA1K6638EE4SHKW2QY9CB), "Decision: charter amended", parts (a) to (c) of agent-usage-stage-1-safety:5 (01M9PHEMF80BQX1FXBGBZTB45M), "DESIGN NOTE":

- "apply limited to tabs in normal windows": `extension/background.js`, the tab query in `apply`.
- "the seen-list and the replace flag sent with the apply request and checked by the extension before it changes anything": the seen-list travels inside the session's `extra`, where the snapshot already put it; `replace` is a request parameter; the check is the first thing `apply` does.
- "the Python preflight kept": `live.apply`, unchanged in role.
- "companion version 0.1.2 with `live status` reporting an older companion": done, with one change of means, below.

## Deviation from the amendment's wording

`live status` does not compare version numbers. On a scratch profile that had loaded the old extension, the browser kept running the old script across three restarts while reporting the new manifest version, 0.1.2. A version comparison would have reported that profile as guarded when it was not. The ping now carries a flag set by the script itself, and `live status` warns when the flag is absent. Same intent, different signal. Whether a reload on the extensions page clears the stale script was not tested; `docs/PLAN.md` already says it does.

## Added closure criteria, observed

On a fresh scratch profile, with a debug port as an independent view of every page:
- A tab in an app window survived live applies, with and without replace.
- With the Python preflight bypassed, the extension refused to close a tab opened after the snapshot, and nothing changed.
- The original hazard, observed on the stale profile running the old script: a no-change apply closed the app-window tab.

## Review rounds

1. Two P1 (race; window-scope mismatch). Halted, design note, charter amended, fixed in `a3be884`.
2. Two P2. The GUI's handling of a companion-side refusal: a real defect in this change, fixed in `b3ba394` with a test. The MCP `push` tool lacking a replace argument: not folded, recorded on issue 10.
3. One P2, the same MCP `push` finding again, now with the point that the refusal text tells the caller to pass `--replace`, which that tool cannot do.

## Open for Caleb

The repeated finding is a scope question, not a defect in what the charter asks for: this stage's recorded deviation 2 (agent-usage-stage-1-safety:3, 01M9PH6DHFVV6QVX8PFKX8FRSP) left the MCP server untouched on purpose. Folding it means a `replace` argument on MCP `push`, defaulting to false. It would not widen what an MCP caller can do, because the `run` tool already accepts `--replace`. Not folding it leaves the reviewer without an approval of this candidate.

## A mistake in the branch history

`b3ba394` also committed two tool configuration files (`.serena/`) that a review tool had written into the working tree; `8baf6ef` removes them. Generic settings, nothing private. The staged set was not checked before that commit.

<!-- Entry-ID: 01M9PJTM7W6BVJBRQ55KTYYB06 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T02:21:52Z
Index: 9
Role: implementer
Type: Note
Title: CONFORMANCE — PR #14: MCP push override folded on direction…

Spec: implementer-code

Updates agent-usage-stage-1-safety:4 (01M9PH8HW2M4XRC0H6VXQC98YX), "CONFORMANCE — PR #14", and the update that followed it.

**Direction.** On the open finding (the MCP `push` tool had no way to pass the override), Caleb, 2026-12-12: "Fold it now - as you recommend".

**Deviation, now reversed.** Deviation 2 of agent-usage-stage-1-safety:3 (01M9PH6DHFVV6QVX8PFKX8FRSP) said the MCP server would stay untouched in this stage and MCP `push` would gain no override. It now has one: a `replace` argument, default false, forwarded as `--replace`, with the refusal and the override described in the tool's docstring. `acfdcee`. An addition beyond the charter text, made on the direction above. It gives an MCP caller nothing new, because the `run` tool already accepted `--replace`. The destructive annotation for it remains stage 3's work, noted on issue 10.

**Review round 4** (Codex, against `acfdcee`): no findings. The reviewer could not run the socket-based tests in its sandbox; they pass locally and in CI.

**State.** Pull request 14 at `acfdcee`: 42 tests, CI green on Python 3.12 and 3.13, closes issues 3, 4, 5 and 6. Not exercised: the Firefox live bridge; the GUI dialog by hand (covered by a unit test); a reload of the companion on the extensions page.

**Merge:** waits on Caleb's approval of this merge. After it: update the main checkout, reload the companion in the working browser, confirm with `tabwright live status`, then a Closure entry here.

<!-- Entry-ID: 01M9PK9RTGAS5C7JGZ0421HQ0N -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T02:27:22Z
Index: 10
Role: implementer
Type: Note
Title: CONFORMANCE — PR #14 merged as 8ef2fa7; closure waits on th…

Spec: implementer-code

Updates agent-usage-stage-1-safety:4 (01M9PH8HW2M4XRC0H6VXQC98YX), "CONFORMANCE — PR #14".

- Caleb approved this merge, 2026-12-12: asked "Do you approve merging pull request 14?", he answered "Yes, I do."
- Squash-merged at the reviewed head `acfdcee` as `8ef2fa7` on `main`. Issues 3, 4, 5 and 6 closed with it.
- The workstation's main checkout is fast-forwarded to `8ef2fa7`. Because the installed command is an editable install of that checkout, the Python-side guard, the live dry-run report and `--version` are in effect for every session now.
- The working browser still runs the old companion script: `tabwright live status` there prints the stale-script warning. Until the companion is reloaded on the extensions page, a live apply in that browser has the Python preflight only and can still close tabs in popup and app windows.
- No scope changed at merge beyond what the earlier conformance updates record.

Closure of the stage follows once `live status` in the working browser reports the guarded script.

<!-- Entry-ID: 01M9PKKVPY5YV2GH2TQ70P3TQJ -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T04:14:30Z
Index: 11
Role: implementer
Type: Closure
Title: Closure — stage 1, safety: PR #14 merged as 8ef2fa7, guard …

Spec: implementer-code

Stage 1 is closed against the criteria of agent-usage-stage-1-safety:0 (01M9PH4WP1M01XJ4NZY3CNYG50), "CHARTER — stage 1, safety", as amended by agent-usage-stage-1-safety:6 (01M9PJA1K6638EE4SHKW2QY9CB), "Decision: charter amended".

1. **One pull request closing issues 3, 4, 5 and 6, tests green in CI.** Pull request 14, squash-merged at the reviewed head `acfdcee` as `8ef2fa7`. CI green on Python 3.12 and 3.13; 42 tests. All four issues closed.
2. **The scratch-profile cases recorded.** The three original cases and the two added by the amendment (a tab in an app window survives a live apply; the extension itself refuses an unseen close) are recorded in the conformance entries on this thread and in the pull request.
3. **No change to the model's JSON shape outside `extra`.** Held. The companion did change, as the amendment allows.
4. **Merged on Caleb's approval; companion reloaded.** After Caleb reloaded the companion on the extensions page, `tabwright live status` in the working browser reports companion 0.1.2 with no stale-script warning. This also settles what the last conformance update left untested: a reload on the extensions page does replace a stale script.

**Review:** four Codex rounds; the last, on the merged head, had no findings.

**Left open, by design:** the destructive annotation for the MCP `push` override (issue 10, stage 3); the Firefox live bridge was not exercised with the new companion; the GUI override dialog is covered by a unit test only.


[watercooler_write: authorized by github:calebjacksonhoward — Caleb Howard, in session 2026-12-12. Asked "Do you approve merging pull request 14?", with the steps to follow a yes set out (merge and update the main checkout; he reloads the companion; `tabwright live status` confirms; then the Closure entry), he answered "Yes, I do." Later the same session, after the merge: "reloaded the extension".]

<!-- Entry-ID: 01M9PSR0EJSMJ1XFJ8JCWWJQZA -->
