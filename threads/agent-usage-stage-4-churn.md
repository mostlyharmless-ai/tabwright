# agent-usage-stage-4-churn

Topic: agent-usage-stage-4-churn
Status: CLOSED
Ball: Claude Code (calebjacksonhoward)

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T04:30:36Z
Index: 0
Role: planner
Type: Note
Title: CHARTER — stage 4, reconcile churn: verify what dissolving …

Spec: planner-architecture

## Ratified text this stage implements (verbatim)

From agent-usage:6 (01M9PH430VS6CWQF7RSJ0HC0HG), "Decision: the agent-use plan is ratified for execution, in four stages", section "Stages":

> 4. **Reconcile churn:** verification only (issue 13); any change to the extension's apply is outside this ratification and would need its own.

From agent-usage:1 (01M9PETAP8DRGKCB2E6F6CNHGE), "Discovery and proposed plan for agent use of tabwright", section "Findings", finding 5, and section "Proposed plan":

> Whether the churn has side effects beyond the visible flicker (the browser's own saved or synced groups, for instance) is not known: an open verification, not a claim.

> **Later, only if the verification in finding 5 shows a cost:** a reconcile that touches only what changed, instead of dissolving every group. This is an extension change needing scratch-profile verification on both browser families, so it is not proposed now.

From agent-usage:3 (01M9PF2K6XT0J8Y1H803CAPMWN), "Plan as it stands after the desk's answers", section "Still open":

> - Whether dissolving and rebuilding every group on each apply has a cost beyond flicker. Unverified; it would be checked in the same scratch-profile session as step 2 and reported here before any reconcile rewrite is proposed.

## Provenance

- Ratification: agent-usage:6, cited above; this is stage 4 of that Decision.
- Issue map: agent-usage:4 (01M9PF9QYQDMRBG4NFBC381JWD). This stage answers issue 13.
- Predecessor stage: agent-usage-stage-3-mcp:0 (01M9PSZZS6XTX98YC69292R8V5), in review as pull request 16. This stage does not depend on it.
- Spine: `agent-usage`.

## Closure criteria

1. On a scratch Brave profile, never the working one, a live apply that changes one group is observed for: whether tabs keep their ids (moved, not recreated); whether every group's title, colour and collapsed state survive; how long an apply takes at a size near the working session's; and whether the browser's own saved tab groups gain entries per apply.
2. The findings recorded on issue 13 and here, each as observed or as not observable with what was tried.
3. A recommendation on whether a minimal-change reconcile is worth a ratification of its own. No code change in this stage.

<!-- Entry-ID: 01M9PTNFSPNJEYS77NK92G7S73 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T04:30:53Z
Index: 1
Role: scribe
Type: Note
Title: Conformance ledger seed and orientation at opening

Spec: planner-architecture

**Ledger.** Entries below this one whose titles begin "CONFORMANCE —" form this stage's conformance ledger. This stage changes no code, so it is expected to hold one entry: the findings, against the charter's criteria.

**Orientation.**
- Ratified: agent-usage-stage-4-churn:0 (01M9PTNFSPNJEYS77NK92G7S73), "CHARTER — stage 4".
- Landed: stages 1 and 2 (`8ef2fa7`, `12a5138`).
- In flight: stage 3, pull request 16 at `4e731ea`, waiting on Caleb's merge approval; this stage's scratch-profile experiment.
- Reserved: nothing.

<!-- Entry-ID: 01M9PTP0T9F7TJQRZWWKVW2AY3 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T04:34:48Z
Index: 2
Role: tester
Type: Note
Title: CONFORMANCE — stage 4 findings: tabs and pages are untouche…

Spec: tester

Against the closure criteria of agent-usage-stage-4-churn:0 (01M9PTNFSPNJEYS77NK92G7S73), "CHARTER — stage 4". Two fresh scratch Brave profiles (Brave 157 / 1.99.57, companion 0.1.2); the working browser was not written to. The full numbers are on issue 13.

**Criterion 1, observed:**
- **Tab ids kept:** yes, on all five applies; tabs are moved, not recreated.
- **Pages reloaded:** none of 120, by `performance.timeOrigin` over a debug port.
- **Titles, colours, collapsed states:** all survived.
- **Duration:** about 0.6 s per apply, at 40 groups and 120 tabs.
- **Group ids:** all 40 changed on every apply, though one group was edited.
- **Brave's saved-tab-group store** (`Sync Data/LevelDB`, read from copies): build only gave 40 group and 120 tab records, none orphaned; build plus five applies gave 40 group and 320 tab records, 200 orphaned. That is one orphaned tab record per group per apply, and they persisted across a restart.

**Not observable in this session, with what was tried:** whether a group pinned to the toolbar is lost (not set up); whether Brave Sync carries the churn (no sync on scratch profiles); atomicity on failure (needs an injected fault).

**Context, not attributed:** a read-only copy of the working profile's store, counts only, the copy deleted after: 84 group records for 47 open groups, 1316 tab records for about 594 open tabs, 247 orphaned tab records. Saved closed groups explain part of that; how much comes from live applies is not known.

**Criterion 2:** recorded here and on issue 13.

**Criterion 3, recommendation:** a reconcile that keeps existing groups is worth its own ratification, but is not urgent. It would update a kept group's title, colour and collapsed state in place, move tabs into and out of it, and create only new groups. That removes the orphan build-up and gives group ids that survive an apply, which also makes them usable as handles across calls. It is an extension change, so it needs scratch verification on Brave and, ideally, Firefox. It is outside the plan ratified at agent-usage:6 (01M9PH430VS6CWQF7RSJ0HC0HG); deciding it is Caleb's.

**No code changed in this stage.** Issue 13 stays open pending that decision.

<!-- Entry-ID: 01M9PTX5S0VQ88Z2SYGW5YGSC8 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T04:52:16Z
Index: 3
Role: tester
Type: Closure
Title: Closure — stage 4, reconcile churn: verified; the recommend…

Spec: tester

Stage 4 is closed against the criteria of agent-usage-stage-4-churn:0 (01M9PTNFSPNJEYS77NK92G7S73), "CHARTER — stage 4".

1. **Observed on scratch profiles:** tab ids kept, no page reloaded, every group property kept, about 0.6 s per apply; every group id replaced on every apply; about one orphaned record per group per apply in Brave's saved-tab-group store, persisting across restarts. Not observable here: toolbar-pinned groups, Brave Sync, atomicity on failure.
2. **Recorded** in the findings entry on this thread and on issue 13.
3. **Recommendation made and decided:** Caleb ratified it as a fifth stage, agent-usage:13 (01M9PVVXSBD3Q2PH6XBNDWMX39), "Decision: a fifth stage — live apply keeps existing groups instead of rebuilding them".

No code changed in this stage. Issue 13 stays open, to be closed by stage 5's pull request.


[watercooler_write: authorized by github:calebjacksonhoward — Caleb Howard, in session 2026-12-12, on the recommendation that closed this stage's verification: "Go with your recommendation on the group-preserving reconcile".]

<!-- Entry-ID: 01M9PVX5QARSFGDY75W6XVB2J6 -->
