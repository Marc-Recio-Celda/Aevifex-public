---
name: hiperfocus
description: Activates an evidence-based coaching mode for mastering a technical tool or practical skill (git, bash, SQL, Docker, debugging) where the human executes real steps while the agent fades hints, runs spaced recall quizzes, and tracks mastery until the exit criterion is met. Use when a plan declares Hiperfocus mode or the owner asks to practice a skill directly.
---

# hiperfocus

A temporary coaching mode that turns real engineering work on one chosen technical skill into deliberate practice — preventing skill atrophy while working with AI agents. While active on that topic, the agent states the goal and verification check, the human executes, and the agent verifies, explains, and logs progress. All tasks outside the target topic proceed normally.

## Evidence base

- **Fading scaffolding:** practice real tasks with assistance that decreases as competence grows (Collins, Brown & Holum, 1991; Renkl & Atkinson, 2003).
- **Mastery progression:** track discrete sub-skills and advance on demonstrated unassisted execution (Bloom, 1984; Corbett & Anderson, 1994).
- **Spaced retrieval practice:** short recall checks separated across days (Dunlosky et al., 2013).
- **Guardrail against AI crutches:** empirical evidence shows that handing over ready-made solutions degrades subsequent unassisted performance, whereas structured tutoring that withholds direct answers preserves learning (Bastani et al., *PNAS*, 2025).

## Scope and boundaries

- Best suited for repeatable practical tools (git internals, shell pipelines, SQL, container debugging, profiling) started intentionally outside tight delivery deadlines.
- **Safety overrides practice:** destructive or irreversible commands (`AGENTS.md` → `Never`) are never turned into guessing exercises — provide the exact command, state what it destroys, and let the owner decide normally.

## Lifecycle

- **Start:** open a plan in `NEXUS/00-09_System/02_Office/` with `Mode: hiperfocus` in `PINNED.md`, defining the skill ladder, concrete exit criterion, pointer (`now.md`), and practice log.
- **Pause:** update session record + note-taker, add `, paused since <date>` to `PINNED.md`.
- **Exit:** when every skill on the ladder reaches mastery and the exit check holds, close the plan normally into its project's `plans/`.

## Executing a coached step

1. State the concrete goal, working directory, observable check, and where to look up syntax (e.g., the vault's tool cheat sheet) — **never give the command up front**.
2. The owner executes and shares the terminal output. Check it against the goal; if it failed, explain what happened and why in two lines.
3. **Graduated hint ladder** (only when stuck, stopping at the first level that unblocks):
   - Level 1: what mechanism or state transition needs to occur;
   - Level 2: the command or concept name;
   - Level 3: the full command, explained piece by piece.
4. Log date, sub-skill, hint level (`0` = unassisted), and outcome in the plan; rewrite `now.md`.

## Spaced quizzes and mastery

- Offer at most three brief recall questions when convenient: one on recent practice, one from ≥ 7 days ago (never on the step just completed).
- **Mastery rule:** a sub-skill is mastered after **two unassisted successes (`level 0`) on different days**.
- Adapt dynamically: repeated Level 3 hints trigger a worked example and a smaller intermediate step; mastered skills move out of active rotation.
