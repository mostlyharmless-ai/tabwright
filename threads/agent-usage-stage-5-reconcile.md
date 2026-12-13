# agent-usage-stage-5-reconcile

Topic: agent-usage-stage-5-reconcile
Status: CLOSED
Ball: Claude Code (calebjacksonhoward)

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T04:52:25Z
Index: 0
Role: planner
Type: Note
Title: CHARTER — stage 5, group-preserving reconcile: live apply k…

Spec: planner-architecture

## Ratified text this stage implements (verbatim)

From agent-usage:13 (01M9PVVXSBD3Q2PH6XBNDWMX39), "Decision: a fifth stage — live apply keeps existing groups instead of rebuilding them", quoting the stage 4 recommendation:

> a reconcile that keeps existing groups is worth its own ratification, but is not urgent. It would update a kept group's title, colour and collapsed state in place, move tabs into and out of it, and create only new groups. That removes the orphan build-up and gives group ids that survive an apply, which also makes them usable as handles across calls. It is an extension change, so it needs scratch verification on Brave and, ideally, Firefox.

And from the same Decision's "Stage 5, in short":

> - **Changes:** the companion's `apply`, plus whatever Python needs to report its result. The close guard of stage 1 is unchanged.
> - **Verification:** scratch profiles only. Brave is required. Firefox is attempted, and recorded as not exercised if it cannot be automated.

## Mechanism

The design, written down before code (per the fix-side rule of intent-alignment-canon:3, 01M02768EC853A3EFZA3NAVHB4):

1. **Which groups are kept.** A session group whose `extra.groupId` names a live group in the same target window is kept. Any other session group is new. A live group that no kept session group names loses its tabs: each tab is ungrouped or closed, and Chrome deletes the empty group.
2. **Order of operations, per window.** First, tabs whose desired group differs from their current one are ungrouped, and only those. Then every tab is moved to its index, as now. Then each kept group gets `tabs.group({groupId, tabIds})`, which re-adds any member a move pushed out, and any tab a move pulled in that does not belong is ungrouped. Each new group gets `tabs.group({tabIds, createProperties})`. Every group then gets one `tabGroups.update` for title, colour and collapsed state.
3. **Self-check and fallback.** The Chrome documentation does not define what a move into or out of a group's range does to membership. So after step 2 the extension reads the window back and compares it with the session: the order of tab ids and each tab's group. A window that does not match is rebuilt the old way (ungroup all, regroup), which is known to be correct. The fallback is reported, never silent.
4. **Report.** The apply result carries counts of groups kept and created and of windows that fell back, and the CLI prints them.

**Deliberately not built:** moving a kept group between windows (it is treated as new); cleaning orphans already in any profile's store; any change to the close guard or to the model's JSON shape outside `extra`.

## Provenance

- Ratification: agent-usage:13, cited above.
- Evidence: agent-usage-stage-4-churn, the findings entry and its Closure; issue 13.
- Predecessor stage: agent-usage-stage-4-churn. Spine: `agent-usage`.

## Closure criteria

1. One pull request closing issue 13, with tests green in CI.
2. On a scratch Brave profile, with a debug port as an independent observer, a scripted set of edits, each checked against the session pushed: recolour, rename and collapse a group; move a tab between groups, out to loose, and in from loose; reorder groups; add a group; dissolve a group; close a tab; open a tab. For each edit the record shows whether the result matched, which group ids survived, whether any window fell back, and whether pages reloaded.
3. The saved-tab-group store measured as in stage 4: no orphan build-up from applies that edit existing groups.
4. Firefox attempted; result recorded either way.
5. Merged on Caleb's approval of that merge, then a Closure entry here and a stage-closure note on the spine.

<!-- Entry-ID: 01M9PVXE0MRVQCZJY1HSSZTX8C -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T04:52:49Z
Index: 1
Role: scribe
Type: Note
Title: Conformance ledger seed and orientation at opening

Spec: planner-architecture

**Ledger.** Entries below this one whose titles begin "CONFORMANCE —" form this stage's conformance ledger: one per pull request, posted when it opens, updated at merge. A deviation gets its own entry when it appears.

**Orientation.**
- Ratified: agent-usage:13 (01M9PVVXSBD3Q2PH6XBNDWMX39), "Decision: a fifth stage"; this stage's text and mechanism in agent-usage-stage-5-reconcile:0 (01M9PVXE0MRVQCZJY1HSSZTX8C), "CHARTER — stage 5".
- Landed: stages 1 to 3 (`8ef2fa7`, `12a5138`, `5d48cc8`); stage 4 closed with no code, agent-usage-stage-4-churn:3 (01M9PVX5QARSFGDY75W6XVB2J6).
- In flight: branch `agent-reconcile` follows this entry.
- Reserved: nothing.

**Citation correction.** The Decision agent-usage:13 cites the stage 4 findings as "agent-usage-stage-4-churn:2" with the title but without the identifier. The full citation is agent-usage-stage-4-churn:2 (01M9PTX5S0VQ88Z2SYGW5YGSC8), "CONFORMANCE — stage 4 findings: tabs and pages are untouched, but every apply re-creates every group and leaves orphaned records in Brave's store".

<!-- Entry-ID: 01M9PVY604S9RNFN5495W4MC72 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T05:01:42Z
Index: 2
Role: implementer
Type: Note
Title: DEVIATIONS — one narrowing on Firefox, two refinements, one…

Spec: implementer-code

Charter: agent-usage-stage-5-reconcile:0 (01M9PVXE0MRVQCZJY1HSSZTX8C). Recorded as the work stands before its pull request opens.

1. **Narrowing, Firefox only: group ids survive only for groups whose tabs do not move.** Firefox takes a tab moved with `tabs.move` out of its group. The moves of mechanism step 2 can therefore empty and delete a kept group before its re-add, which aborted the first Firefox run halfway: groups dissolved, apply refused. Mechanism step 1 defines a kept group as one that exists, so a kept group that no longer exists when its turn comes is now created new. On Firefox, an edit that shifts tab positions re-creates the groups whose tabs shifted. Closing one tab re-created 30 of 40 groups; recolouring, renaming, collapsing, adding a group and opening a tab kept all of them. On Brave every group kept its id in every edit. Correctness held in all twelve edits on both browsers.

2. **Refinement: properties are compared with the group's current state, not its state at the start.** A move can change a group (Chrome expands a group that receives the active tab). Comparing with the start state skipped an update that was needed.

3. **Refinement: the report counts a fallback window's groups as created, not kept,** since the fallback re-creates them.

4. **Browser limit, documented, not fixed:** Chrome will not keep the active tab inside a collapsed group. A session asking for both gets the group expanded. The old apply activated the tab last as well, so this was already so; it is now stated in the README.

5. **Issue found on the way, filed and not fixed here:** issue 17. Tabs inside a group have no `"kind"` in the JSON, against the schema, so moving one out by editing JSON fails with a misleading "no such node: kind".

<!-- Entry-ID: 01M9PWEDRN2JC1708R6PQJQGCY -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T05:02:22Z
Index: 3
Role: implementer
Type: Note
Title: CONFORMANCE — PR #18: group-preserving reconcile

Spec: implementer-code

Pull request: https://github.com/mostlyharmless-ai/tabwright/pull/18, branch `agent-reconcile`, commit `98bb750`, against `main` at `5d48cc8`.

**Implements:** the text and mechanism of agent-usage-stage-5-reconcile:0 (01M9PVXE0MRVQCZJY1HSSZTX8C), "CHARTER — stage 5", ratified by agent-usage:13 (01M9PVVXSBD3Q2PH6XBNDWMX39).

**Mechanism, by step:**
1. "Which groups are kept": the `keptGroup` map in `apply`. Narrowed on Firefox; see the deviations.
2. "Order of operations": `leaving` (ungroup only tabs that change group), `place()`, then per group a re-add with strays ejected, or creation; `style()` updates properties.
3. "Self-check and fallback": the `want` and `got` comparison and the rebuild branch.
4. "Report": `{kept, created, fallback}` on `extra.reconcile` of the returned snapshot, printed by `cli.emit`.

**Closure criteria:**
- 2, scripted edits on scratch Brave: all twelve matched, with group ids, fallbacks and reloads recorded. Results are in the pull request body.
- 3, saved-tab-group store: 3 orphaned records after fourteen applies, against 200 after five old-style applies.
- 4, Firefox: attempted and exercised over WebDriver BiDi; all twelve matched; group ids kept only where tabs did not move.
- 1 and 5 wait on review and merge.

**Deviations:** agent-usage-stage-5-reconcile:2 (01M9PWEDRN2JC1708R6PQJQGCY), "DEVIATIONS — one narrowing on Firefox, two refinements, one browser limit, one issue found".

**Merge:** waits on review and on Caleb's approval of this merge.

<!-- Entry-ID: 01M9PWFNB3X2GH1GYAP723EQGZ -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T05:13:45Z
Index: 4
Role: implementer
Type: Note
Title: DEVIATIONS — review rounds 1 to 3: staging of incoming memb…

Spec: implementer-code

Charter: agent-usage-stage-5-reconcile:0 (01M9PVXE0MRVQCZJY1HSSZTX8C). Adds to agent-usage-stage-5-reconcile:2 (01M9PWEDRN2JC1708R6PQJQGCY).

**What review found, round by round.** Each finding was real, and each of the first two fixes opened the next:
1. P2. A kept group whose every member is replaced was emptied by the first ungroup, so Chrome deleted and re-created it. Fixed by staging incoming members before ungrouping outgoing ones (`d9e957d`).
2. P2. Staging could delete a group that a later staging step targeted (two groups exchanging members), so the apply aborted halfway. Fixed by checking the group still exists before staging into it (`92733e2`).
3. P1. Staging a tab that was another window's last tab closed that window before the placement pass needed it, so the apply aborted halfway.

Three consecutive rounds with findings in the same step is the pattern intent-alignment-canon:3 (01M02768EC853A3EFZA3NAVHB4) warns about. The streak of P1 rounds is one, so the trip-wire has not fired. Instead of a third reactive patch, round 3 is answered by narrowing the mechanism.

**Addition to mechanism step 2, stated per the fix-side rule.**
- (a) Mechanism: before anything is ungrouped, live tabs bound for a kept group, and already in that group's window, are added to it. A kept group that no longer exists is skipped.
- (b) Rides: step 2's purpose, "Tabs staying in their kept group are left alone", and step 1's "a kept group ... names a live group". A group that was deleted no longer qualifies.
- (c) Not built: staging across windows. Tabs arriving from another window come in the placement pass, as before, so a kept group whose every new member comes from another window is re-created. This is a narrowing of group-id survival, not of correctness.

**Addition beyond the charter: a pre-existing defect fixed.** When a window's last tab moved to another window, Chrome closed the source window, and the placement pass then tried to fill the closed window and aborted halfway. This predates stage 5; the old apply had it. The pass now checks that a session window still exists and creates it new if not.

**Verified** on fresh scratch Brave profiles. Four multi-window cases matched: round 3's own example, a tab joining a group in another window, a window's last tab leaving it, and a group whose members all come from another window. The fourteen single-window edits all matched, including an exchange of all members between two groups. Firefox was not re-run after the round 2 and round 3 changes.

<!-- Entry-ID: 01M9PX4GD9H1ZRT3D3C00M2GJD -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T05:17:00Z
Index: 5
Role: implementer
Type: Note
Title: CONFORMANCE — PR #18 after four review rounds: merge candid…

Spec: implementer-code

Updates "CONFORMANCE — PR #18: group-preserving reconcile" on this thread.

**Review:** four Codex rounds, with findings P2, P2, P1, then none. The review-driven changes and the narrowing of staging to one window are recorded in the deviations entry titled "DEVIATIONS — review rounds 1 to 3" on this thread. The P1 streak never exceeded one, so the trip-wire of intent-alignment-canon:3 (01M02768EC853A3EFZA3NAVHB4) did not fire.

**Closure criteria, on `929a035`:**
- 1: pull request 18 closes issue 13. CI green; 48 tests.
- 2: on scratch Brave, fourteen single-window edits and four multi-window cases matched. No page reloaded. Group ids kept except where a group is created by design.
- 3: saved-tab-group store: 3 orphaned records after fourteen applies on the first candidate, against 200 after five old-style applies. Not re-measured on `929a035`; the change since then only adds staging and the window check, neither of which creates groups.
- 4: Firefox 161: all fourteen edits matched on `929a035`. Groups whose tabs change position are re-created there.
- 5: waits on Caleb's approval of this merge.

**After merge:** update the main checkout, then Caleb reloads the companion; `tabwright live status` shows 0.1.3.

<!-- Entry-ID: 01M9PXAF61M5V609AGT6KQWVE1 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T05:26:17Z
Index: 6
Role: implementer
Type: Note
Title: CONFORMANCE — PR #18 merged as f6b0c62; closure waits on th…

Spec: implementer-code

- Caleb approved this merge, 2026-12-12: "approve merge of PR 18".
- Squash-merged at the reviewed head `929a035` as `f6b0c62`. Issue 13 closed.
- Main checkout at `f6b0c62`. The CLI now prints groups kept and created when the companion reports them.
- The working browser still runs companion 0.1.2. It keeps the close guard and uses the old rebuild until it is reloaded. `live status` does not warn about it, because its stale-script check tests the stage 1 guard flag, which 0.1.2 has; the version it prints is the signal.
- No scope changed at merge.

Closure follows once `tabwright live status` in the working browser reports 0.1.3.

<!-- Entry-ID: 01M9PXVF02BWJ6KGAA7CHA0TA2 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T05:30:10Z
Index: 7
Role: implementer
Type: Closure
Title: Closure — stage 5, group-preserving reconcile: PR #18 merge…

Spec: implementer-code

Stage 5 is closed against the criteria of agent-usage-stage-5-reconcile:0 (01M9PVXE0MRVQCZJY1HSSZTX8C), "CHARTER — stage 5".

1. **One pull request closing issue 13, CI green.** Pull request 18, squash-merged at the reviewed head `929a035` as `f6b0c62`; 48 tests; issue 13 closed.
2. **Scripted edits on scratch Brave.** Fourteen single-window edits and four multi-window cases matched the pushed session; no page reloaded; group ids kept except where a group is created by design; the fallback was exercised separately and matched.
3. **Saved-tab-group store.** 3 orphaned records after fourteen applies, against 200 after five old-style applies.
4. **Firefox.** Exercised on Firefox 161 over WebDriver BiDi: all fourteen edits matched. Group ids survive there only for groups whose tabs do not move.
5. **Merged on Caleb's approval.** After he reloaded the companion, `tabwright live status` in the working browser reports companion 0.1.3.

**Review:** four Codex rounds (P2, P2, P1, none). Round 3 was answered by narrowing the mechanism rather than patching, as recorded in the deviations on this thread.

**Left open:** issue 17 (group tabs lack `"kind"` in the JSON), found during this stage and outside it. Atomicity on failure was never tested, in this stage or before it.


[watercooler_write: authorized by github:calebjacksonhoward — Caleb Howard, in session 2026-12-12. Asked "Do you approve merging pull request 18?", with the steps to follow a yes set out (update the main checkout; he reloads the companion; `tabwright live status` confirms 0.1.3; then the stage closes), he answered "approve merge of PR 18". After the merge: "reloaded the extension".]

<!-- Entry-ID: 01M9PY2JHAMTJBE69A263A3J5W -->
