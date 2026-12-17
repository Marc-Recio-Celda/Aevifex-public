# POINTING — what loads, when, and from where

<!-- why: defines entry-file context budgets checked automatically by `tools/budget_check.py` and `tools/lint.py`. -->

## The budgets

| Piece | Files | Lines | Bytes | What it holds |
|---|---|---|---|---|
| The entry cards | `tools/entry/*.md` | 3 | 600 | Minimal workspace pointer loaded globally by the runtime |
| The desk | `AGENTS.md` | 200 | 10,000 | Core working agreement, Never rules, Kinds summary, Capture and Editing |
| The vault's `AGENTS.md` | `NEXUS/AGENTS.md` | 10 | 1,000 | Sends any session started in the vault to `../AGENTS.md` and `PINNED.md` |
| A place's `AGENTS.md` | `**/AGENTS.md` | 50 | 4,000 | Local rules for one area, tool directory or project |
| Every `CLAUDE.md` | `CLAUDE.md` · `**/CLAUDE.md` | 5 | 700 | Imports the adjacent `AGENTS.md` with an unexpanded-import fallback |
| The router | `NEXUS/PINNED.md` | — | 2,500 | One row per open plan plus project names |
| A pointer | `NEXUS/**/now.md` | — | 2,500 | Current state, next step and open blockers for one plan |
| The skills' list | `skills/*/SKILL.md` | — | 8,000 | Combined length of every skill's name and description (each ≤ 1,024 chars) |

## Reading order

1. `AGENTS.md` (the desk)
2. `NEXUS/PINNED.md` (open plans and project names)
3. The active plan's `now.md` (current position)
4. Only the specific step, rules or catalogue branch needed for the current task
