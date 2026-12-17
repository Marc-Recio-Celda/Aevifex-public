# Starter kit (`templates/vault/NEXUS/`)

A minimal, 100% synthetic vault that passes every Aevifex structural check out of the box (`lint.py`, `office_check.py`, `projects_check.py`, `inbox_check.py`, `kinds_check.py`, `decisions_check.py`, `budget_check.py`, `catalogue.py`, `inventory.py`, and `tools/tests/run.sh`).

## Quick start (one command)

From the root of the Aevifex repository:

```bash
bash scripts/quickstart.sh
```

## Manual setup

1. Copy `templates/vault/NEXUS/` to `NEXUS/` at the root of this repository.
2. Initialize `NEXUS/` as its own private git repository (`cd NEXUS && git init && git add -A && git commit -m "Initial vault"`).
3. Copy `NEXUS/00-09_System/06_Security/denylist.example.txt` to `denylist.txt` and add your own private terms under `## HARD`.
4. Generate the compiled knowledge catalogue:
   ```bash
   python3 tools/catalogue.py --nexus NEXUS --settings 00-09_System/00_Index/catalogue.toml --write
   ```
5. Run the verification suite:
   ```bash
   python3 tools/lint.py
   bash tools/tests/run.sh
   ```
6. Customize `NEXUS/AGENTS.md` (including how you prefer agents to address you) and replace `example-project` with your own first project using `define-project` and `TUTORIAL.md`.
