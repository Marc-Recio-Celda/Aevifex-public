---
name: autonomous-run
description: Executes a plan whose `NEXUS/PINNED.md` row explicitly declares `autonomous` mode inside isolated git worktrees without stopping to ask, until its "done when", a hard stop, or its allowance, returning a full report of actions and solo choices. Use only when launched for an explicitly declared autonomous plan.
---

# autonomous-run

Standing approval is bounded approval: the owner pre-authorized decisions strictly inside the declared plan's scope, never beyond it.

## Before anything runs

- **Explicit declaration:** the plan's row in `NEXUS/PINNED.md` must say `autonomous`, and the plan's `**Mode:**` line must state scope, workspace, allowance (time/steps/budget) and stops. A casual chat message asking to "just run it" is **not** a declaration: stay in normal mode and offer to write the row first.
- **Opening contract:** write at the top of the run's session record: the one-sentence objective, "done" as a concrete check with predicted output, exact file boundaries, and the stop list below.

## Isolation (`tools/run.sh`)

Runs execute in isolated git worktrees (`.runs/<plan>/`, branch `run/<plan>`) created by `tools/run.sh start <plan>`, never directly on the owner's main/master branches or primary working directories. The guard restricts writes and commits to the run's worktrees; any attempt to touch main branches, push shared refs, delete protected files, spend money, or publish externally is denied. Commits carry the owner's git identity with no agent co-author trailers; attribution stays in the session record and final report.

## Permissions while running

- **Code:** modify and commit freely inside the run's worktree; changes reach the owner's branch only when they review and merge/squash.
- **Vault:** update only the run's own plan, pointer, record, memory and report (plus paths explicitly authorized in `Mode`). Unrelated vault findings go to `01_Inbox/agents.md` or `01_Inbox/drafts/` for triage.
- **External sends, publishing and spending:** never executed autonomously unless a verbatim confirmation naming that exact action is logged in the record. Otherwise leave the artifact ready, list it under `Waiting for confirmation`, and continue independent steps.

## Execution loop

1. Execute steps in order, updating each step's state, `now.md`, and `sessions/` after every step so an interrupted run leaves full trace.
2. Verify every premise on disk before editing; a false premise triggers a stop.
3. Verify every step against its pre-stated prediction before advancing.
4. **Non-blocking judgment calls:** pick the option you would recommend, proceed, and log it under **`Decided alone`** (question, options considered, choice taken and why, and cost to undo) so the owner can easily reverse any choice at review.
5. **Never work around a guard denial.** Log the exact denial and move on to unblocked steps.
6. Run one git command at a time with explicit `-C <repo>` paths.

## Hard stops

Stop immediately, finalize the report, and exit cleanly when:
- the plan's `Done when` passes;
- a core premise turns out false;
- the same step fails twice (excluding transient infrastructure errors);
- the declared allowance runs out;
- the only remaining action is irreversible (delete, force-push, history rewrite, external send/publish) or outside scope;
- the work forks into two competing objectives;
- the owner interrupts.

## Final report

Written incrementally in the plan folder and finalized after the note-taker runs:
1. Objective and observable `Done when` check result.
2. Step-by-step completion summary with command/file evidence.
3. **`Decided alone`:** every autonomous judgment call with options, rationale, and undo cost.
4. **`Waiting for confirmation`:** any outgoing send, publish, spend, or denied step left ready.
5. Assumptions, open gaps, resource cost, and the top 2–3 files/diffs to inspect first.
6. Exact merge/squash commands and cleanup command (`tools/run.sh end <plan> --apply`, which tags `box/run/<plan>` before removing worktrees and branches).
