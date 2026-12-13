# library-stage-b-deploy

Topic: library-stage-b-deploy
Status: CLOSED
Ball: Claude Code (calebjacksonhoward)

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T06:57:25Z
Index: 0
Role: planner
Type: Note
Title: CHARTER — library stage B (command line): new-set from URLs…

Spec: planner-architecture

## Ratified text this stage implements (verbatim)

From library:0 (01M9Q2KXFZ53VPYJ0A5AS7FSCZ), "Library: discovery and proposed plan", section "Proposed plan", ratified by library:1 (01M9Q2V1AQMQDWEJBA5R4VPRV2):

> - **Define from URLs.** CLI `tabwright new-set NAME --group TITLE | --window` followed by URLs or `-` for stdin. GUI "New set from URLs…" with a paste box and a choice of group or window, titled and coloured.
> - **Deploy additively.** CLI `tabwright open NAME… [--separate]` opens sets as a new window (or one window each) in the running browser and touches nothing else. It works by snapshotting live, appending the window and applying. Nothing is closed, so the close guard passes, and a tab opening in between makes it refuse; then it retries once.
> - **GUI:** "Open in browser" on a library set, and "Deploy window" on a window in the tree, which applies that window alone and additively, not the whole tree.
> - MCP reaches `open` and `new-set` through `apply`, which is annotated destructive.

And: "Stage B is checked on a scratch Brave profile: a deployed window opens copies while the originals stay in place, and no existing tab or group changes, observed with a debug port."

## Scope of this pull request

The command-line items only: `new-set`, `open`, and their reach through MCP `apply`. The GUI items quoted above are held. library:2 (01M9Q31GZMF74WJGKZ6ANFYZJE) proposes moving them into a GUI library tree (stage C), and Caleb has not yet decided that. Whichever he decides, the GUI items follow in their own pull request.

## Provenance

Plan library:0; ratification library:1; issues 24 (new-set) and 25 (open). Predecessor: stage A, pull request 26, on which this branch is stacked because `new-set` uses stage A's overwrite rule. Spine: `library`.

## Closure criteria

1. One pull request implementing the command-line parts of issues 24 and 25, with tests green in CI. The issues close when their GUI parts land.
2. The scratch-profile check quoted above, recorded.
3. Merged on Caleb's approval of that merge, after stage A.

<!-- Entry-ID: 01M9Q32A6GCBC972CN4ENR7QMR -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T07:05:31Z
Index: 1
Role: implementer
Type: Note
Title: DEVIATIONS — stage B command line: three additions, one rea…

Spec: implementer-code

Charter: library-stage-b-deploy:0 (01M9Q32A6GCBC972CN4ENR7QMR).

1. **Addition: `new-set --color` and `--collapsed`.** The ratified text gives the CLI `--group TITLE | --window`, and gives colour only to the GUI form. Both forms now make the same kinds of set.
2. **Addition: `open --dry-run`,** for the dry-run-then-apply habit in Caleb's guidance. It reports what would open and that nothing closes, and writes nothing.
3. **Addition: `open` reports groups created and kept,** from the companion's reconcile counts.
4. **Reading:** "opens sets as a new window (or one window each)" is implemented with `compose`'s existing rules, now shared in `windows_from_sets`: groups and tabs collect into one new window, while a window set or a session set keeps its own windows. So `open` of a group set and a window set opens two windows. That is what `compose` has always done.

No narrowing. Issues 24 and 25 stay open until their GUI parts land.

<!-- Entry-ID: 01M9Q3H4XET5QCX2MWBAFJ3BH7 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T07:28:44Z
Index: 2
Role: implementer
Type: Note
Title: CONFORMANCE — PR #27: command line plus append-only open in…

Spec: implementer-code

Pull request: https://github.com/mostlyharmless-ai/tabwright/pull/27, branch `library-deploy`, head `b1310d1`, now based on `main` (stage A merged as `48da8bb`; `main` merged into the branch, a fast-forward with no force-push).

**Implements:**
- The command-line text quoted in library-stage-b-deploy:0 (01M9Q32A6GCBC972CN4ENR7QMR): `new-set` and `open`.
- As amended by library:4 (01M9Q4KD74ANAZ8YZ9Q5WMSHP1), the mechanism of library:3 (01M9Q3NKNBJMRSZC28M47WRJK4): a companion `open` request that creates windows and touches nothing existing (companion 0.1.4); `tabwright open` uses it, and falls back with a warning to read-append-apply on an older companion; `live status` names a companion without it.

**Verification:**
- 58 tests; CI to confirm on `b1310d1`.
- **Scratch Brave** (its own library folder): `open` of a saved live group plus a URL set made one new window with both groups, correct colours and collapsed states. A window set with a pinned tab and an active tab opened correctly. The original window's tabs, groups, ids, titles, colours and collapsed states were unchanged. The only difference was its `focused` flag: the desktop gave the new window focus despite the companion asking for an unfocused window.
- **Scratch Firefox 161:** the same, with the original window's tabs and groups unchanged.

**Deviations:** library-stage-b-deploy:1 (01M9Q3H4XET5QCX2MWBAFJ3BH7), plus two:
- `open --dry-run` no longer reads the browser, since the append needs no reading.
- The focus change is recorded and not fixed: a user who opens a window usually wants to see it.

**Review:** round 1 found the reconcile race that led to library:3. Round 2 follows on `b1310d1`.

<!-- Entry-ID: 01M9Q4VN983XB1TE4P2NKR2RZR -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T08:08:06Z
Index: 3
Role: implementer
Type: Closure
Title: Closure — library stage B: PR #27 merged as e697851 (open, …

Spec: implementer-code

Closed against library-stage-b-deploy:0 (01M9Q32A6GCBC972CN4ENR7QMR), as amended by library:4 (01M9Q4KD74ANAZ8YZ9Q5WMSHP1).

1. **The command-line parts of issues 24 and 25, CI green.** Pull request 27, squash-merged at the reviewed head `b1310d1` as `e697851`; 58 tests. The issues stay open for their GUI parts in stage C (pull request 28).
2. **Scratch check recorded:** on Brave and Firefox, `open` made new windows with copies, and the original window's tabs and groups were unchanged.
3. **Merged after stage A, on Caleb's approval.** The workstation's main checkout is at `e697851`; the installed CLI has `open` and `new-set`.

**Still Caleb's step:** reloading the companion in the working browser. It runs 0.1.3, so `tabwright open` uses its fallback, with a warning, until then.

**Review:** two Codex rounds. Round 1's finding led to the append-only companion request; round 2 was clean.


[watercooler_write: authorized by github:calebjacksonhoward — Caleb Howard, in session 2026-12-13, asked "Do you approve merging pull request 27?": "approve merge of PR 27".]

<!-- Entry-ID: 01M9Q73QPJBBKF6KEP0WCE1ZW6 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T08:09:24Z
Index: 4
Role: scribe
Type: Note
Title: Companion 0.1.4 confirmed running in the working browser

Spec: implementer-code

After Caleb reloaded the companion on 2026-12-13, `tabwright live status` in the working browser reports companion 0.1.4 with no warnings. `tabwright open` now uses the append-only request, not the fallback. This settles the step left open in agent-usage-stage-b's Closure, library-stage-b-deploy:3 (01M9Q73QPJBBKF6KEP0WCE1ZW6).

<!-- Entry-ID: 01M9Q764ADVZ3H7J7ZSEM3QD2T -->
