# agent-usage

Topic: agent-usage
Status: OPEN
Ball: Claude Code (calebjacksonhoward)

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T00:58:12Z
Index: 0
Role: pm
Type: Note
Title: Agent usage review 2026-12-12: how tabwright works for agents, the guidance to adopt, and the improvement loop (instructions for the system session)

Spec: pm

Review by the desk session on Caleb's request, 2026-12-12, from a read of README, docs/PLAN.md, `src/tabwright/mcp_server.py`, `tabwright schema`, and live calls against Brave on Caleb's workstation (companion 0.1.1 connected on `brave.sock`; a live JSON snapshot of 443 tabs in 38 groups returned in ~0.11 s). Nothing was changed. Caleb's instruction: pass this to the system session as a full report with instructions. The instructions are at the end.

## A. How it works for agents today

Sound and live. The CLI is non-interactive with a fixed contract: stdout is data, stderr is commentary, exit 0 ok, 1 refused with the reason on stderr, 2 usage. Every command takes `--json`, `--dry-run`, and the same source and sink flags. `tabwright schema` prints the model's JSON Schema and the full command contract (browsers, sources, sinks, tools with scopes, exit codes, notes), so an agent can learn the tool without reading code.

The MCP server (`tabwright mcp`, extra `agent`) exposes `run` (any CLI argv; returns code/stdout/stderr), `snapshot` (model JSON, live or from file) and `push` (model JSON back, `dry_run` available), plus the `tabwright://schema` resource. It is NOT registered in Claude Code on the workstation (`claude mcp list` shows no tabwright), so agents today reach the tool through the shell.

Friction found or visible in the design:
1. **Index-only addressing.** Nodes are addressed by path (`w0/g4`) and never by group title. An agent must snapshot, find the index, then act; indexes shift after any transform. Caleb's communication rule forbids letter-and-digit designations as handles in conversation: a group is "comms", with its path given once in parentheses.
2. **No read/write separation in MCP `run`.** It accepts every command, including `stop --force` and any `--live --apply`. A live push closes every tab absent from the pushed session, so an agent holding a stale snapshot can close tabs it never saw. Nothing in the server marks a call as destructive.
3. **Thin MCP instructions.** The server's instruction string is one sentence. It does not point at the schema resource or at the dry-run-then-apply habit.
4. **No `--version`.** `tabwright --version` prints the usage line.
5. **No issue tracker use.** The repo has zero issues; findings like these have no place to accumulate.

## B. The guidance to adopt (Caleb's user-level, workstation domain)

Linux-only and bound to this box's Brave profile, so it belongs in the workstation domain of Caleb's ratified guidance, not the universal rules. Proposed derived block, for Caleb to ratify in his own canon before it is copied into his global guidance file:

```
### tabwright (browser windows, groups and tabs) — workstation domain
- The browser is a working environment; tabwright is the only sanctioned way to
  read or change it. Never edit session files or drive the browser UI by hand.
- Read first: `tabwright list -b brave --live --tabs` (or `--json`). Name groups
  by their title in conversation; give the node path once in parentheses.
- Every change: `--dry-run` first, show Caleb the diff, then `--apply` only on
  his word. A live apply closes tabs absent from the pushed session: never push
  a session older than the last read.
- `stop --force` and `drop` are destructive-class: fresh explicit go-ahead each time.
- After each use, note what worked, what was slow or awkward, and what the
  tool could not express. File each friction point as an issue in
  mostlyharmless-ai/tabwright under the `agent-friction` label.
```

## C. The improvement loop

1. **Register the MCP server** in Claude Code at user scope (`claude mcp add tabwright --scope user -- tabwright mcp`) so every session has `snapshot` and `push` and can discover the schema resource. (Caleb's word needed: it changes his user-level MCP config.)
2. **Observation habit in the guidance** (last bullet of B). Measurable signals: snapshot-then-act round trips per task; whether the dry-run matched the apply; exit-1 refusals and their reasons; anything the agent had to express by index because no selector existed.
3. **A place for it in the repo:** an `agent-friction` label and a short issue template asking for the command run, what was expected, what happened, and `tabwright` version. Agents file there directly; findings reach the maintainers without a relay.

## D. Issues ready to file (on Caleb's word)

1. Select nodes by group title (and tab URL/title match), not only by index path.
2. MCP `run`: separate read from write (an allowlist, or `run` read-only plus an explicit `apply` tool), and mark destructive commands.
3. Live push: a guard against closing tabs the pushed session never contained (e.g. require the snapshot's revision, or a `--no-close` mode).
4. MCP instruction string: point at `tabwright://schema` and the dry-run-then-apply habit; say that live apply closes absent tabs.
5. Add `--version`.
6. Add the `agent-friction` label and issue template.

## E. Instructions for the system session

As the session that built tabwright, on Caleb's word only:
- Confirm or correct the friction findings in A against the code (in particular the live reconcile close rule, and whether any title selector exists that the README omits).
- File the issues in D (each one small, each with reproduction and version), and add the label and template of D.6.
- Implement in this order if directed: D.5 (trivial), D.4 (docs only), D.1, D.2, D.3 (design note first; D.2 and D.3 change what an agent can do unsupervised).
- Do NOT register the MCP server or edit Caleb's guidance file: both are Caleb's own config and wait on his word to the session he gives it to.
- Reply to the desk with what was confirmed, what was filed (issue numbers), and what was corrected in this report.

<!-- Entry-ID: 01M9PEGJRNWVQW18V9DRZ2D9EC -->
