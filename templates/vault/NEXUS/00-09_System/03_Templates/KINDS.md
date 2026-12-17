# KINDS — the six file kinds

<!-- why: defines how every file changes and which files belong to each kind, read directly by `tools/kinds_check.py` and `tools/lint.py`. -->

## The rule

1. Every hand-written file is exactly one kind, defined by how it changes.
2. Name and place determine kind (the three tables below).
3. `tools/kinds_check.py` fails any tracked file with zero kinds or two kinds.

## The six kinds

| Kind | Role | How it changes |
|---|---|---|
| **Pointer** | Current position and next action | Rewritten whole at the end of every turn that moved its work |
| **Plan** | Goal, steps (`Who`, `Where`, `Done when`, `State`), log | Step states update in place; new steps append; dropped steps keep their reason |
| **Record** | Immutable history (decisions, lessons, sessions, reports, cards) | Append-only — never edit or remove committed lines |
| **Queue** | One-line unreviewed captures and parked ideas | Append one line with UTC ID and author; leaves only on confirmed drain |
| **Standing** | Living reference truth (rules, definitions, notes, templates, skills) | Rewritten in place to stay true |
| **Generated** | Machine-compiled views (`Compiled/`) | Rebuilt by script; never edited by hand |

## Where each kind lives

<!-- not paths: patterns read by tools/kinds_check.py -->

### Where the place decides first

| Kind | Places |
|---|---|
| Record | NEXUS `00-09_System/09_Archive/`: whatever is boxed is read as a record · `40-49_Projects/**/plans/`: finished plans moved whole from the office |
| Standing | NEXUS `00-09_System/03_Templates/`: templates stay standing · `00-09_System/01_Inbox/drafts/`: waiting drafts · `00-09_System/09_Archive/INDEX.md`: the archive door |

### By name, anywhere

| Kind | Names |
|---|---|
| Pointer | `PINNED.md` · `now.md` |
| Plan | `plan.md` |
| Record | `DECISIONS.md` · `decisions.md` · `lessons.md` · `observations.md` · `debate-*.md` · `sessions/` · `reports/` · `worker-log.md` · `manual-notes-kept.md` |
| Standing | `AGENTS.md` · `CLAUDE.md` · `README.md` · `TUTORIAL.md` · `MAP.md` · `FOCUS.md` · `PHILOSOPHY.md` · `SKILL.md` · `drafts/` · `plain.md` |
| Generated | `Compiled/` |

### By place, for any other name

| Kind | Places |
|---|---|
| Queue | NEXUS `00-09_System/01_Inbox/` |
| Plan | NEXUS `00-09_System/02_Office/*.md` |
| Record | NEXUS `00-09_System/02_Office/*/` · `00-09_System/01_Inbox/gathered/` · `00-09_System/01_Inbox/drains/` · `00-09_System/04_Sources/` · `00-09_System/05_AI/` · `00-09_System/07_Agenda/` · Aevifex `audit/cases/` |
| Standing | NEXUS `00-09_System/00_Index/` · `00-09_System/06_Security/` · `10-19_*/` · `20-29_*/` · `30-39_*/` · `40-49_*/` · Aevifex `audit/` · `skills/` · `tools/` · `scripts/` · `docs/` · `templates/` · `.github/` · `.claude/agents/` |

## The lines for the desk

These lines mirror the `## Kinds` section of `AGENTS.md` verbatim (`tools/lint.py` verifies they stay in sync).

- **Pointer** (`PINNED.md`, `now.md`): read it first, whole. At the end of a turn that moved its work, rewrite it whole.
- **Plan** (the files at the office's top; a project's `plan.md`): open it at the step its pointer names. Change a step's state in place, and drop a step only with the reason.
- **Record** (`DECISIONS.md`, a project's `decisions.md` and `lessons.md`, `sessions/`, `debate-*`, `reports/`, `observations.md`, a plan's other papers, a finished plan in `plans/`, source cards, audit cases, the agents' space `05_AI/`, and archive boxes): never change or remove a line; add at the end. Read from the end, or search.
- **Queue** (every sheet in the inbox): one line per entry, with who and when. An entry leaves only for a destination, and the owner confirms the drain.
- **Standing** (entry files, `README`, `MAP`, indexes, knowledge notes, skills, templates, `drafts/`, and a project's other living files): rewrite to keep it true. What happened, and what was rejected, go to a record.
- **Generated** (`Compiled/`): never edit it; run its script.
- **Which decides:** in the archive, a project's `plans/` and the templates, the place; everywhere else, the name first, then the place.
