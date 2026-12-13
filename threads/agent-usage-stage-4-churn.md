# agent-usage-stage-4-churn

Topic: agent-usage-stage-4-churn
Status: OPEN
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
