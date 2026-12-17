# System decision log (`DECISIONS.md`)

<!-- why: append-only decision log for the vault itself and `43_Nexus`, following `tools/decisions_check.py`. -->

## From 2026-01-01, one block per decision

### Starter vault initialized

- **Date:** 2026-01-01
- **Origin:** owner
- **Supersedes:** —
- **Theory:** [[Planted Faults and Controls]]

**Decision.** Initialize this vault from Aevifex's starter kit with synthetic example content (`example-project` and `example-plan`) so every deterministic check runs green from day one.

**Why.** Starting from an executable, verified skeleton ensures checks, pointers and templates work before real work enters the vault.

**Discarded.** Starting from empty folders without example files, which left half the structural checks running over zero files.

**Dissent.** —
