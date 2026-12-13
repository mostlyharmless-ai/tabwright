# library-stage-b-deploy

Topic: library-stage-b-deploy
Status: OPEN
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
