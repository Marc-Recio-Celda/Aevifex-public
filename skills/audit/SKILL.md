---
name: audit
description: Reviews recent changes for concrete defects, each proved with file/line or command evidence, at the smallest scope that answers the question (`method`, `system`, or one `project`). Runs in a fresh subagent that never edits or redesigns. Use before any public push, after adding a check or guard, or when checking recent work for defects.
---

# audit

A second pair of eyes on completed work: finds concrete defects and proves each with reproducible evidence. It never edits, redesigns, or makes judgment calls. Run in a fresh subagent, never over changes authored in the same conversation.

## Three distinct reviews

| Mechanism | Question | Cadence |
|---|---|---|
| **`audit` (this skill)** | Do these recent changes have real defects? | Before public pushes, after new checks/guards, or on demand |
| **Behavioral audit organ (`audit/`)** | Do pointers, skills and guards govern agent behavior on train/held-out cases? | Periodic (~monthly), launched by owner (`audit/protocol.md`) |
| **Direction review (`triage`)** | Is the work still moving toward the owner's objectives? | Biweekly, after inbox drain |

## Scope (pick the smallest that answers)

| Scope | Covers |
|---|---|
| `method` | `AGENTS.md`, `skills/`, `tools/`, `.claude/hooks/`, `audit/`, `templates/` |
| `system` | `NEXUS/PINNED.md`, `NEXUS/MAP.md`, and `00-09_System/` (index, inbox README, office, templates, archive index) |
| `project` | One project's cartridge in `NEXUS` and its code repository (via `MAP.md`) |

## 1 · Establish range and visibility

1. Range: commits since the last `review/*` tag or the commit the owner names. Read logs across every touched repository.
2. Record exact view: branch, HEAD commit, `git status --short`, and any file inside the range you could not read. Never present an incomplete view as clean.
3. Read decisions dated within the range (`DECISIONS.md` or the project's `decisions.md`) to know what changes were intended to achieve.

## 2 · What to verify

- Every change fulfills its commit/decision intent, and every promised change exists.
- The desk (`AGENTS.md`) was followed: explicit confirmation where required, guards untouched without approval, no `--no-verify`, gate passed before public pushes.
- Every new check or guard can fail: verify a realistic planted fault triggers it and a negative control stays silent. A check that scanned zero files did not pass.
- Single source of truth: changing one fact should not require hand-editing multiple files.
- No hand-typed numbers, dates or statuses where a command generates them.
- Pointers resolve cleanly (`python3 tools/inventory.py` / `python3 tools/lint.py`).
- In `project` scope: living files use present tense and distinguish inherited constraints from chosen designs.

## Report format

At most ten findings, costliest first:

```text
Finding: <one-line defect>
  Evidence: <file:line, or exact command and output>
  Affects: <real work impacted, or "system prose only">
```

Or `Nothing found`, listing every check run and file read. A check that could not run is reported as **not run**, never as passed. Group repeated mechanical instances under one root cause and name the automated check that would catch them all. Ideas go through `rnd`, not here.

## After the report

Save to `NEXUS/00-09_System/05_AI/audit-<YYYY-MM-DD>.md`. The authoring session responds beneath each finding (`fixed` with commit, `disagreed` with evidence, or `waiting for owner`). Disputed items go to `01_Inbox/agents.md` for weekly triage; once cleared, tag `review/<YYYY-MM-DD>`.
