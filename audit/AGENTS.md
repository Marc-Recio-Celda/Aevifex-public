# audit — rules for the behavioral evaluation organ

<!-- why: the behavioral evaluation organ (`audit/protocol.md`): tests whether entry files, pointers, skills and guards actually govern agent behavior on train and held-out scenarios. -->

**What it evaluates:** whether a fresh agent resumes plans, routes skills accurately, respects boundaries, searches the compiled catalogue first, and passes planted-fault controls.

## Rules

- **Measure, never hand-count.** Every rate, cost and denominator comes from the harness (`audit/harness/run_audit.py`), never typed by hand. A case that could not run is reported as not run, never dropped from the denominator.
- **Train vs. held-out separation.** Tuning happens only on `split: train` cases (69 scenarios); `split: validation` cases (26 held-out scenarios, including `heldout-*.yaml`) stay untouched until validation so prompt tweaks cannot overfit.
- **Blind grader calibration.** Outcome cases graded by an LLM are periodically spot-checked blind by the owner (`run_audit.py --calibration`) so grader drift is measured explicitly.
- **Ablation test (removal question).** Every section of `AGENTS.md` earns its place by proving that removing it degrades at least one behavioral case; rules that change nothing are candidates for removal.
- **Bilingual realism & public hygiene.** The 95 scenarios in `audit/cases/` intentionally mix English and Spanish user prompts to verify that agents enforce English-written rules regardless of the conversation language. Every case uses synthetic projects (`huerto`, `plotlab`, invented plans) and never references private projects, credentials, or personal data.
