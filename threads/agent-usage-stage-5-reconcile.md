# agent-usage-stage-5-reconcile

Topic: agent-usage-stage-5-reconcile
Status: OPEN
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
