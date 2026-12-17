---
name: planning
description: Plans work that outlives one conversation once the owner says yes. Locates or defines its project, runs a light re-entry, interviews as a funnel, surveys existing files, writes the plan, pointer, memory, plain summary and router row, and handles pausing and closing into the project's `plans/`. Use when opening, replanning, pausing or closing a plan.
---

# planning

Plans work; does not execute it. A plan exists so that any fresh agent session resumes the work from files alone without a conversation recap.

## When

- Work will outlive this chat, `NEXUS/PINNED.md` has no plan for it, and the owner confirms opening one. Quick questions or single-turn fixes never get a plan.
- The owner asks to replan, pause, or close an existing plan whose "done when" holds.

## 0 · Project first and light re-entry

Every plan serves a project in `PINNED.md` and `MAP.md`. If none holds it, propose `define-project` first. Before scoping a new plan on an existing project:

- Inspect the project's inbox folder (`00-09_System/01_Inbox/<project>/`) and propose draining it with `triage`.
- Re-read the project's `definition.md` against current goals (redefine first if drifted).
- Check `tools/projects_check.py` for legacy cartridge debt to fix as Step 1.

Report what re-entry found before drafting any steps or dates.

## 1 · Scope with the owner

- Interview as a funnel (open questions first, gaps one at a time, then restatement).
- Record the goal and observable "done when" in the owner's own words.
- Mode is `normal` unless the owner explicitly declares `hiperfocus` or `autonomous` (with scope, space, allowance and stop conditions).

## 2 · Survey

Search both repositories before proposing steps: decision logs, open plans, project cartridge, related projects' lessons/decisions, the compiled catalogue (`00-09_System/00_Index/Compiled/catalogue/`), and `09_Archive/INDEX.md` (check waiting boxes before building a tool from scratch). Hand broad external surveys to `gather`. Research runs per phase when questions arise, never speculatively up front.

## 3 · Debate and draft

Present what exists, contradictions, options with costs, and your recommendation. Once decided, write the draft:

- **Plan:** `NEXUS/00-09_System/02_Office/<name>.md` from `03_Templates/plan.md`, with `**State:** draft` (nobody executes a draft). Short lowercase hyphenated name.
- **Plan folder:** `NEXUS/00-09_System/02_Office/<name>/` containing:
  - `now.md` — pointer (≤ 2,500 bytes), rewritten whole after every turn that moves the plan;
  - `sessions/<YYYY-MM-DD>-<surface>.md` — append-only daily conversation record (`tools/session_record.py`);
  - `memory.md` — append-only plan memory kept by `.claude/agents/note-taker.md`;
  - `plain.md` — concise human-readable summary of each step.
- **Steps table:** every step states `Who`, `Where`, an observable `Done when`, and `State`. The final step is always `Closing`.
- **Router row:** append one row to `NEXUS/PINNED.md` with `, a draft` in the mode cell until approved. Re-read `PINNED.md` right before editing and touch only that row.

## 4 · Before going live

Have a fresh agent read only the plan and `now.md` cold; it must identify the next step, owner, location and verification check without guessing. Fix any ambiguity first. On the owner's yes: change State to `live since <date>`, drop `, a draft` from `PINNED.md`, and link the action plan in the project's `plan.md`.

## 5 · While running

- Update step states in place; add new steps with a log row; keep dropped steps with their reason. Rewriting, renumbering or changing the goal/"done when" requires the owner's word.
- End every turn by rewriting `now.md`, appending to `sessions/`, and updating `plain.md` for changed steps.
- Run the note-taker (`.claude/agents/note-taker.md`) after compactions, on pause, and before close. Read `memory.md` before acting.
- Verify structure anytime with `python3 tools/office_check.py --nexus NEXUS`.

## Pausing

Update the session record, run the note-taker to its end, set `State` to `paused on <date>` with the owner's reason, append `, paused since <date>` to the router mode cell, and rewrite `now.md` with what resumes it. Nothing is distributed until close.

## Closing

1. **Recap:** verify every step against its `Done when` with real evidence. Any unmet step goes back to the owner.
2. **Distribute memory:** update `sessions/`, run the note-taker to the latest timestamp, then distribute `memory.md` in one batch table via `triage` (decisions → `decisions.md`, lessons → `lessons.md`, sources → bibliography/`gathered/`, undecided items → project inbox).
3. **Commit 1 (rewrite in place, before moving so git tracks history):** update `now.md`, set plan State to `finished on <date>, in <cartridge>/plans/<date>-<name>/`, append closing entry to the decision log (mapping old office paths to new `plans/` paths so `tools/lint.py` keeps resolving references), update `report.md`, `lessons.md`, and the project's `plan.md`. Commit first.
4. **Commit 2 (move whole and remove router row):**
   ```bash
   mkdir -p "<cartridge>/plans/<date>-<name>"
   git mv "00-09_System/02_Office/<name>.md" "<cartridge>/plans/<date>-<name>/"
   git mv "00-09_System/02_Office/<name>" "<cartridge>/plans/<date>-<name>/"
   # remove the plan's row from PINNED.md, then commit
   ```
   From then on, the archived plan folder is an immutable record.

## What it does not do

It does not execute steps, opens no plan without the owner's yes, and never writes project definitions inside `02_Office/`.
