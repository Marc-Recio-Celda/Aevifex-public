# Starter walkthrough plan

<!-- why: synthetic draft plan demonstrating the exact plan contract checked by `tools/office_check.py`. -->

**Project:** example-project; its cartridge, `40-49_Projects/41_Example/example-project/nexus/`
**Mode:** normal
**State:** draft
**Pointer:** `example-plan/now.md`. Every turn on this plan ends by rewriting it and adding the turn to `sessions/`.
**Memory:** `memory.md`, in its folder.
**Done when:** the owner has replaced `example-project` with a real project and completed `TUTORIAL.md`.

## Steps

| # | Step | Who | Where | Done when | State |
|---|---|---|---|---|---|
| 1 | Replace `example-project` with your first real project using `define-project` | owner and agent | `40-49_Projects/` | new cartridge passes `tools/projects_check.py` | open |
| 2 | Run `python3 tools/lint.py` and `bash tools/tests/run.sh` to verify your vault | owner | workspace root | both exit 0 | open |
| 3 | Close this starter plan into `plans/` (`planning`, Closing) | agent, with owner | `40-49_Projects/41_Example/example-project/nexus/` | memory distributed and plan moved to `plans/` | open |

## Log

| Date | What changed in the plan | Why |
|---|---|---|
| 2026-01-01 | Created synthetic starter draft | Cold-start onboarding example |
