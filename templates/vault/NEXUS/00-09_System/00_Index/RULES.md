# RULES — registry of method rules and retired terms

<!-- why: backing reference read by `tools/lint.py` to detect retired terms and verify axiom citations. -->

## Retired terms

<!-- old names: this table names retired terms on purpose -->

| Term | Its pattern | Retired by | Instead | Read in |
|---|---|---|---|---|
| Decision_Log.md | `\bDecision_Log\.md\b` | starter-v1 | `decisions.md` | standing files |
| LOG_AGENTS.md | `\bLOG_AGENTS\.md\b` | starter-v1 | `sessions/` | standing files |

## The company's axioms

| Id | Rule | Check |
|---|---|---|
| AX-1 | The method repository never names private instance work | `tools/gate.sh` |
| AX-7 | Every check is adopted only after a planted fault fires it and a negative control stays silent | `tools/tests/run.sh` |
| AX-18 | Datasets and large binaries stay out of git history | `tools/binary_check.py` |
| AX-22 | A check that cannot run exits 2 and reports "could not run" — never a silent pass | `tools/tests/run.sh` |
| AX-38 | Retired terms are flagged by lint rather than silently re-entering prose | `tools/lint.py` |

## The instance's axioms

| Id | Rule | Check |
|---|---|---|
| AX-1 | Every project cartridge holds its own definition, decisions, plan and lessons | `tools/projects_check.py` |
| AX-4 | Knowledge notes enter only through `create-note` with primary-source citations | `tools/library_check.py` |
| AX-6 | Scripts touching note frontmatter rewrite it whole, preserving unknown keys | `tools/AGENTS.md` |
| AX-11 | Scripts are idempotent and dry-run by default | `tools/AGENTS.md` |
| AX-12 | Any project calling an LLM from code pins a frozen prompt changed only by logged decision | project review |
