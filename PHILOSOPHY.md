# PHILOSOPHY — what the system is for

## What it is for

So that its owner builds a compounding body of knowledge and works with AI agents rigorously, reproducibly, and at increasing leverage over time. By default, understanding and ownership win; when the owner explicitly declares it on a plan, a bounded phase runs in autonomous mode inside isolated worktrees.

The vault (`NEXUS`) is the foundation: a curated, provenance-tracked second brain where verified notes, primary-source readings, project architectures, logged decisions and lessons accumulate in one structured graph. Because every new project searches that graph first and returns its own verified findings back to it, each project starts from a higher baseline than the last instead of repeating past mistakes or rebuilding context from scratch.

**Who it is for.** One practitioner and their agents. The vault stays private, and only what the owner chooses leaves it. The method repository (`Aevifex`) is public by design, so peers, collaborators and researchers can inspect how it works, run its verification suite, adopt the pieces that fit their own workflow, and report what breaks.

## Two principles, never broken

1. **Keep.** Everything produced is kept whole, with its origin and provenance. A lost datum, discarded option or untraceable result cannot be recovered.
2. **Attention.** What is kept enters an agent's context only when its presence makes a difference. Each task loads only the minimum relevant slice, and the system asks the human only for decisions and judgment only a human can give. A rule that cannot be followed reliably is worth nothing: it is cut, or it becomes tested code.

**Ties.** The active objective breaks ties in general. Between the two principles, keeping wins: nothing produced is deleted to save context; attention is protected by indexing and selective loading rather than deletion. Keeping covers what is produced and verified; noise merely encountered stays out under the first refusal.

## Where it improves

In pointing and verification: getting continuously better at loading the right file at the right moment, and converting recurring human corrections into deterministic checks.

## Three qualities, and how to tell each

- **Resumable.** A fresh agent continues any live plan from its files alone, without a recap. Where a phase is declared autonomous, it runs on its own git worktree branch and stops at its "done when", after two failed attempts at a step, when its allowance runs out, or on any irreversible action.
- **Self-improving.** A correction needed twice, an audit finding, or a failing evaluation case becomes one small, logged change to a pointer, rule, check or skill — never an unmeasured rewrite. Better means the outcome first, then less context read and less human friction. *How to tell:* behavioral evaluation cases (`audit/cases/`) run before and after every change to an entry file, pointer, rule, check or skill, and the change lands only if the target failure disappears without regressions elsewhere.
- **Sustainable.** Entry files stay within strict byte and line budgets. The system asks the owner only for decisions, diff reviews, deliberate skill practice, and the weekly triage; nothing depends on memory, and minor fixes ride along with real work. *How to tell:* `tools/budget_check.py` passes on every entry file, and the weekly friction question — *"did anything surprise you or go unexplained, and did anything take time you did not want to give?"* — returns no; every yes turns into a concrete simplification.

## Three refusals

1. Keeping unverified noise merely encountered in passing.
2. Agreeing with the owner instead of arguing from evidence.
3. Building machinery for the system itself rather than for real work.

## The engine

Every check is trusted only once a **planted fault** fires it and a **negative control** leaves it silent — the same experimental-control discipline used in empirical science. Periodically, an independent audit (`audit/`) evaluates the system on train and held-out cases, run and graded by someone who did not build what it judges, reducing the harness to the leanest set of rules that holds up empirically.

## How the work runs

The working agreement lives on the desk, `AGENTS.md`. Work that outlives a single conversation gets a plan in the vault's office and a row on `NEXUS/PINNED.md`, once the owner says yes to planning it.
