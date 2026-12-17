# example-project: decisions

<!-- why: append-only project decision log following `tools/decisions_check.py`. -->

## From 2026-01-01, one block per decision

### D1 — Synthetic starter project created

- **Date:** 2026-01-01
- **Origin:** owner
- **Supersedes:** —
- **Theory:** [[Planted Faults and Controls]]

**Decision.** Seed the starter vault with one complete synthetic project cartridge (`example-project`) in the current project-method format.

**Why.** Newcomers and CI pipelines need a real, valid cartridge to verify `projects_check.py`, `decisions_check.py` and `office_check.py` immediately after cloning.

**Discarded.** Leaving `40-49_Projects/` empty, which leaves half the structural checks running over zero files.

**Dissent.** —
