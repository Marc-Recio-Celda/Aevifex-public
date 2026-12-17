---
name: dispatch
description: Delegates a defined task to the right executor with a falsifiable 4-part brief (why, predicted verification, boundary, right to refuse) — deciding what stays in conversation, what runs locally with shell access, and what splits cleanly in parallel. Use when a task is ready to execute or needs splitting.
---

# dispatch

The bridge between *deciding* and *doing*. A weak handoff fails silently: **work dispatched with an ambiguous brief comes back looking finished.**

## Occasion

- A defined task is ready to execute.
- Work needs to be split into independent parallel units.
- Deciding whether work stays in the current session or hands off to a shell/local executor that can run real commands and tests.

## Allocate by claim authority

Route work by **what each executor is entitled to claim**, never merely by what it can read:

| Executor class | Entitled to claim | Appropriate work |
|---|---|---|
| **Conversational / planning** | Only what was provided in context | Design, judgment, architecture, decisions |
| **Read-only repository agent** | What actually exists on disk | Code audits, tracing, cold-start reviews, literature synthesis |
| **Execution agent (shell + tests)** | Whether commands and tests pass or fail | Builds, test suites, migrations, sweeps, verification |

**Only an executor may claim that a check passes.** Asking a read-only agent to confirm that tests pass invites confident guessing.

## Model, effort and cost discipline

- **Planning, design and judgment:** strongest model and default high effort from the vault's model cards (escalate effort only when requested or when a first pass fell short).
- **Routine implementation and execution:** balanced workhorse model matching task complexity.
- **Raw command collection / log extraction:** lightest model, returning raw command output to files rather than judgments.
- Before handing off to a local terminal session, keep reference docs fresh with `python3 tools/pages_check.py` (which compares stored source snapshots against official pages without invoking an LLM, exiting 1 if a watched page changed).
- A local handoff is worthwhile for multi-file edits, test suites, or long runs — never for a two-line edit or a single command the owner can paste directly.

### Self-contained local handoff block

Give the owner one copy-pasteable block stating where to run it and what output to bring back:

```bash
cd /path/to/workspace && <agent-cli> --model <model> "$(cat <<'PROMPT'
<Self-contained English prompt with all 4 parts of the brief below,
 ending with exact output paths and what to report back.>
PROMPT
)"
```

## The 4-part brief

Every dispatch must carry all four parts:

1. **The why, not only the what.** Testing the premise against disk reality is part of the executor's job.
2. **Verification stated as a prediction.** What exact command output or invariant must hold afterward, stated *before* work begins. The gap between prediction and observation is the finding.
3. **Explicit boundary.** Exact files allowed to edit, files strictly off-limits, and any protected files (`AGENTS.md`, skills, guards) that already have the owner's approval so they are not asked twice.
4. **Explicit right to refuse.** If the premise does not hold against what is actually on disk, the executor **stops and reports the mismatch** rather than silently working around it.

## Splitting work

Split only work that is genuinely independent. Sequential phases split across separate agents burn context rebuilding state at the seam and pass lossy summaries.

**The independence test:** *Could these two tasks run simultaneously on two machines without talking to each other?* If no, keep them as one sequential dispatch.

## Closing a dispatch

Compare returned output directly against the pre-stated prediction. Log incidental unrelated findings as one-line entries on `NEXUS/00-09_System/01_Inbox/agents.md`.

## What it does not do

It executes nothing itself, never replaces a plan, and refuses any returned claim exceeding what its executor could actually observe.
