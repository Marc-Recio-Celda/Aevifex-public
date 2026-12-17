---
name: define-project
description: Defines a new project or redefines one whose work has drifted, interviewing the owner as a funnel and writing its full cartridge (`definition.md`, `decisions.md`, `plan.md`, `report.md`, `AGENTS.md`) plus family links. Use when starting multi-session work with no project cartridge yet, when `planning` finds no project, or when an existing definition no longer matches reality.
---

# define-project

Defines the project; `planning` plans its execution. A project is anything worth planning over multiple sessions. Its papers live in the vault inside its cartridge; its code lives in its own repository.

## When

- **Birth:** the owner wants to build something multi-session and no project in `PINNED.md` or `MAP.md` holds it.
- **Redefinition:** the definition no longer describes what is being built (phases drifted, objectives changed, or constraints shifted). Name the concrete drift; whether to redefine is the owner's call.
- **Reshaping:** `tools/projects_check.py` reports a cartridge still in an older layout when opening its next plan.

## Cartridge layout

```text
40-49_Projects/<group>/
├── AGENTS.md, CLAUDE.md      shared environment rules (when projects share a domain)
├── nexus/                    environment definition and shared decisions
└── <project>/
    ├── AGENTS.md, CLAUDE.md  project-specific rules (each numbered, with check and origin)
    ├── nexus/
    │   ├── definition.md     purpose, family links, maximal objective, scope, constraints, sources
    │   ├── decisions.md      append-only decision log starting at D1
    │   ├── plan.md           measurable objectives and phase roadmap
    │   ├── lessons.md        append-only log of mistakes and unforeseen situations
    │   ├── report.md         living results and synthesis report
    │   ├── plans/            closed action plans (archived whole as records)
    │   └── reports/          older report snapshots
    └── project artifacts     data, analyses, drafts
```

## 1 · Read first

- `NEXUS/MAP.md` and `NEXUS/PINNED.md` to identify the project's group and related projects.
- Related projects (parent, children, environment, shared dependencies): read their rules, lessons and `Discarded` decision fields so past mistakes are surfaced before repeating them.
- On redefinition: read the whole cartridge first, reading `decisions.md` last so prior choices do not bias your observation of drift.
- Never open shut folders (`06_Security/`, `.env`, private excluded folders).

## 2 · Interview as a funnel

1. State plain-language context from what was already said and read.
2. Ask 4–6 open questions in one message with no options: what is being built and for whom, the maximal vision, what "done" looks like, what is explicitly out of scope, constraints, and what an agent must never do in this project.
3. Resolve remaining gaps one question at a time with options and a concrete recommendation.
4. Restate what you understood for the owner to correct before writing any file.

## 3 · Write the birth (after the owner's yes)

1. Create `40-49_Projects/<group>/<project>/nexus/` from templates in `00-09_System/03_Templates/` with real initial content (never empty stubs).
2. Write `definition.md`, `decisions.md` (with `D1` capturing why it exists and discarded shapes), `plan.md` (measurable objectives + phases), `report.md` (initial context citing the catalogue first, then `gather`), and `AGENTS.md` + `CLAUDE.md` (numbered rules; any project calling an LLM from code pins a frozen prompt changed only by logged decision).
3. Update family links in parent/environment cartridges, add the row in `NEXUS/MAP.md`, and add the project name to `NEXUS/PINNED.md`.
4. If the project has a code repository, add its `AGENTS.md` pointing back to its vault rules.
5. Remind the owner to add any private project name to `00-09_System/06_Security/denylist.txt` and verify with `tools/denylist-coverage.sh`.

## 4 · Redefine

1. Cite exact drift (`file:line` contradicting current work or decisions). A drift without evidence is a preference.
2. Distinguish wrong definition (rewrite with approval), wandering execution (fix work, keep definition), or new purpose (new phase or child project).
3. Rewrite standing files (`definition.md`, `plan.md`, `report.md`) and append one decision block quoting what changed and what was discarded. Retire changed objectives rather than overwriting their IDs.

## Verification

Run `python3 tools/projects_check.py --nexus NEXUS` and `python3 tools/budget_check.py NEXUS/00-09_System/00_Index/POINTING.md --workspace .`: zero reported findings, every family link closed, and `AGENTS.md` within budget (≤ 50 lines, ≤ 4,000 bytes).

## What it does not do

It writes no action plan in the office (`planning` does once the cartridge exists), works on one project at a time, and never opens shut folders.
