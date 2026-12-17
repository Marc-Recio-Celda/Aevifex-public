<!-- not paths: NEXUS/PINNED.md, NEXUS/00-09_System/00_Index/Compiled/catalogue/, NEXUS/00-09_System/06_Security/denylist.txt, interface/, interface/tests/fixture.py, run/<plan>, .runs/<plan>/, skills/<name>/SKILL.md -->

# Aevifex

**A compounding second brain (`NEXUS`) paired with an experimental-controls harness for AI agents.**

[![CI](https://github.com/Marc-Recio-Celda/Aevifex-public/actions/workflows/ci.yml/badge.svg)](https://github.com/Marc-Recio-Celda/Aevifex-public/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-2E7D5B.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB.svg)](https://www.python.org/)
[![Harness Sequence](https://img.shields.io/badge/Sequence_1-Harness_Lifecycle-1C758A.svg)](https://marc-recio-celda.github.io/Aevifex-public/)
[![Plan Workflow Sequence](https://img.shields.io/badge/Sequence_2-Plan_Workflow-2E7D5B.svg)](https://marc-recio-celda.github.io/Aevifex-public/workflow/)
[![Companion App Tour](https://img.shields.io/badge/Sequence_3-Companion_App-6D4A7C.svg)](https://marc-recio-celda.github.io/Aevifex-public/app/)

Most agent setups fail in two predictable ways: every new project starts back at zero because prior lessons evaporate with closed chats, and safety relies on prose instructions nobody ever tests.

**Aevifex** solves both by separating a long-lived **knowledge foundation** from a **verifiable execution harness**:

1. **Compounding Second Brain (`NEXUS`)** — Notes, primary-source cards, project cartridges, and append-only decision logs accumulate in a structured vault. Every new project starts from a higher verified baseline instead of a blank slate, while byte budgets keep the context loaded into each session under **15 KB**.
2. **Experimental Controls Applied to Agent Tooling (`Aevifex`)** — Rules that matter live in deterministic hooks and scripts, never prose alone. Like wet-lab assays, every automated verifier is trusted only after a **positive control** (planted fault) fires it, a **negative control** (clean input) stays silent, and missing prerequisites return **`exit 2` (`could not run != pass`)**.

<p align="center">
  <img src="docs/assets/harness-map.svg" alt="The Aevifex harness architecture: an agent enters through AGENTS.md and PINNED.md, opens or creates a plan in 02_Office, executes in a guarded and tested work loop awaiting human approval, routes loose ends through 01_Inbox and triage, and compounds verified knowledge back into NEXUS." width="920">
</p>

---

## Interactive Visual Showcases & Live Sandboxes

Three zero-dependency, single-sequence visual showcases ship in [`docs/`](docs/index.html) (served via GitHub Pages or opened straight from disk after cloning), alongside two clickable live sandboxes built on 100% synthetic data:

<table>
  <tr>
    <td width="33%" valign="top">
      <a href="https://marc-recio-celda.github.io/Aevifex-public/">
        <img src="docs/assets/walkthrough-preview.png" alt="Single-sequence interactive animation tracing the Aevifex harness from NEXUS foundation through define-project, 02_Office, the guarded work loop, and triage compounding" width="100%">
      </a>
      <p><strong><a href="https://marc-recio-celda.github.io/Aevifex-public/">1. The Harness Lifecycle</a></strong><br>
      42-second pure-canvas sequence animating the architecture map end to end — from <code>NEXUS</code> foundation through <code>define-project</code>, live <code>02_Office</code> papers, the guarded <code>WORK LOOP</code>, and <code>triage</code> compounding lessons back. Local: <a href="docs/index.html"><code>docs/index.html</code></a>.</p>
    </td>
    <td width="33%" valign="top">
      <a href="https://marc-recio-celda.github.io/Aevifex-public/workflow/">
        <img src="docs/assets/workflow-showcase-preview.png" alt="Single-sequence visual workflow of an invented bioimage research plan (cellseg-bench) moving from project cartridge through library grounding, hall of plans, live plan tracker, commit log, and review gate" width="100%">
      </a>
      <p><strong><a href="https://marc-recio-celda.github.io/Aevifex-public/workflow/">2. Workflow of a Real Plan</a></strong><br>
      44-second visual walkthrough of a concrete bioimage research plan (<code>cellseg-bench</code>): cartridge, verified library, hall of plans, smooth scroll over the live plan page, risk caveats, commit hashes, and human gate. Local: <a href="docs/workflow/index.html"><code>docs/workflow/</code></a>.</p>
    </td>
    <td width="33%" valign="top">
      <a href="https://marc-recio-celda.github.io/Aevifex-public/app/">
        <img src="docs/assets/app-showcase-preview.png" alt="Single-sequence visual tour of the Aevifex companion app showing a live Light/Dark theme wipe on Home plus Agenda, Calendar, Vault treemap, Notebooks, Workshop skills sync, and responsive mobile chrome" width="100%">
      </a>
      <p><strong><a href="https://marc-recio-celda.github.io/Aevifex-public/app/">3. The Companion App</a></strong><br>
      45-second visual tour across 13 synthetic UI designs: live Light↔Dark Home wipe, two-day Agenda &amp; agent-proposed Calendar blocks, spatial Vault treemap, spiral Notebooks, Workshop skill-drift monitor, and mobile chrome. Local: <a href="docs/app/index.html"><code>docs/app/</code></a>.</p>
    </td>
  </tr>
</table>

> **Try the live clickable sandboxes directly:** [Live Plan-Tracking Page (Spanish UI)](https://marc-recio-celda.github.io/Aevifex-public/demo/plan-tracker/) ([`docs/demo/plan-tracker/`](docs/demo/plan-tracker/index.html)) · [Yes / No / Discuss Review Gate + 15-View Gallery](https://marc-recio-celda.github.io/Aevifex-public/demo/design-review/) ([`docs/demo/design-review/`](docs/demo/design-review/index.html)).

---

## Measured Verification (Reproducible Locally in 60 Seconds)

A broken regular expression prints nothing and exits `0` — visually indistinguishable from a clean repository. Every verification tool in Aevifex therefore ships with an executable `--selftest` or shell test suite that plants realistic faults first, and `tools/tests/test_suite_rule.sh` fails CI if any check lacks its planted-fault test.

<p align="center">
  <img src="docs/assets/verification-proof.svg" alt="Terminal verification proof: quickstart.sh passing all 10 vault checks, gate.sh firing on a planted leak then passing clean, and tools/tests/run.sh passing 3,989 automated checks across 32 suites with 0 failures" width="880">
</p>

| Subsystem | What is verified | Measured result | Source |
|---|---|---|---|
| **PreToolUse deterministic guard** | Shell commands, file writes, web/MCP calls, destructive git ops, isolated worktree bounds | **3,052** labeled checks, **0** failed, **15** known gaps tracked openly | [`.claude/hooks/test_guard.py`](.claude/hooks/test_guard.py) |
| **Planted-fault Python verifiers** | Vault linter, byte budgets, 6-kind ontology, immutable records, catalogue builder, secret scanner, masked credential editor, archive & decision checks | **629** planted-fault & control cases across **19** `--selftest` tools, **0** failed | [`tools/tests/run.sh`](tools/tests/run.sh) |
| **Shell integration suites** | Leak-prevention release gate (`gate.sh`), worktree runner (`run.sh`), git hooks, inbox union merge, plan artifact protocol, test-coverage meta-rule | **240** checks across **11** suites, **0** failed | [`tools/tests/`](tools/tests/run.sh) |
| **Behavioral audit harness** | End-to-end eval runner, blind human grader calibration, prompt-section ablation | **68** unit tests OK (`67` passed, `1` legacy-vault test skipped; `2` skipped if optional `pyyaml` is absent) over **95** YAML scenarios (**69** `train` · **26** `validation` held-out) | [`audit/AGENTS.md`](audit/AGENTS.md) |
| **Skill context budget** | Frontmatter trigger surface loaded into every session | **15** public skills · **5,281** / **8,000** char budget | [`tools/budget_check.py`](tools/budget_check.py) |

### Run the proof yourself

Requires only **Python 3.11+**, **git**, and **bash** (plus optional `pyyaml` for the YAML cross-parser unit test) — no API keys, paid accounts, or external services.

```bash
git clone https://github.com/Marc-Recio-Celda/Aevifex-public.git
cd Aevifex-public

# 1. Scaffold a working starter NEXUS vault, compile its catalogue, and run all 10 vault checks
bash scripts/quickstart.sh

# 2. Prove the release gate fires on 19 planted-leak controls, then verify the clean repository
bash tools/tests/test_gate.sh
bash tools/gate.sh --denylist NEXUS/00-09_System/06_Security/denylist.txt
python3 tools/secret_scan.py --repo . && python3 tools/binary_check.py --repo .

# 3. Run all 32 automated test suites + the meta-check ("every check has its test")
bash tools/tests/run.sh
```

Every push and pull request runs this exact pipeline in [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

---

## Five Files to Read First (5-Minute Architecture Tour)

If you want to evaluate how the system thinks and enforces invariants without reading the entire repository, open these five files in order:

1. **[`AGENTS.md`](AGENTS.md)** & **[`PHILOSOPHY.md`](PHILOSOPHY.md)** — The 9.7 KB behavioral operating contract read on every session start, grounded in two opposing principles: **Keep** (preserve decisions, lessons, and source provenance whole) vs. **Attention** (load only what changes the next decision, bounded under 15 KB).
2. **[`KINDS.md`](templates/vault/NEXUS/00-09_System/03_Templates/KINDS.md)** — The six-kind file ontology (**Pointer**, **Plan**, **Record**, **Queue**, **Standing**, **Generated**). Every file is defined by how it mutates; [`tools/kinds_check.py`](tools/kinds_check.py) fails any file matching zero or two kinds, and [`tools/records_check.py`](tools/records_check.py) blocks silent rewrites of committed records.
3. **[`.claude/hooks/guard.py`](.claude/hooks/guard.py)** & **[`test_guard.py`](.claude/hooks/test_guard.py)** — Deterministic enforcement of irreversible boundaries (`PreToolUse`), including 15 explicitly coded `GAP` tests that fail loudly the day a blind spot is closed.
4. **[`tools/gate.sh`](tools/gate.sh)**, **[`tools/secret_scan.py`](tools/secret_scan.py)**, & **[`tools/veil.py`](tools/veil.py)** — Defense-in-depth against private or credential leaks: release gate proven on a planted token before trusting clean output, staged-file secret scanning across 11 credential classes, and a masked `.env` editor so raw secret values never enter agent context.
5. **[`audit/AGENTS.md`](audit/AGENTS.md)** & **[`audit/harness/run_audit.py`](audit/harness/run_audit.py)** — Scientific behavioral evaluation of the prompt itself: 95 YAML cases split into `train` (69) and held-out `validation` (26), blind human grader calibration, and **prompt ablation** ($\Delta P = P(\text{full}) - P(\text{without rule})$) to cut rules that change no observed behavior.

---

## Visual Tour — The Companion Operations Center (100% Synthetic Fixture)

In daily use, Aevifex pairs with a local web companion (`interface/`) that reads the exact markdown files in `NEXUS` and `skills/`. Its source code stays private by design, while the screenshots below render it live against an all-synthetic test fixture (`interface/tests/fixture.py` — invented projects, notes, and the 15 public skills only; zero private data):

<details open>
<summary><strong>1. Project Cartridge View</strong> — live action plan strip separated from durable project papers (<code>plan.md</code>, <code>decisions.md</code>, <code>definition.md</code>)</summary>
<p align="center">
  <img src="docs/assets/interface-projects.png" alt="Operations center project cartridge view on synthetic project pipeline-eval" width="880">
</p>
</details>

<details>
<summary><strong>2. Compounding Knowledge Library</strong> — ruled notebook surface reading the compiled catalogue with verified provenance badge and cross-note links</summary>
<p align="center">
  <img src="docs/assets/interface-library.png" alt="Operations center knowledge library rendering a verified reference note on planted faults and experimental controls" width="880">
</p>
</details>

<details>
<summary><strong>3. Auto-Generated Skill Workshop</strong> — trigger table parsed directly from <code>skills/*/SKILL.md</code> YAML frontmatter (zero hand-maintained drift)</summary>
<p align="center">
  <img src="docs/assets/interface-workshop.png" alt="Operations center workshop auto-generating the trigger guide from public skill frontmatter" width="880">
</p>
</details>

---

## The 15 Public Skills

Every skill is a modular procedure under [`skills/`](skills/) (symlinked at `.claude/skills` and `.agents/skills` for multi-runtime discovery) with explicit activation boundaries and handoff artifacts. Personal and academic coursework skills are intentionally excluded from this public release.

| Stage | Skills | Role |
|---|---|---|
| **Knowledge & Synthesis** | [`gather`](skills/gather/SKILL.md) · [`librarian`](skills/librarian/SKILL.md) · [`create-note`](skills/create-note/SKILL.md) | Collect cited primary-source facts into the inbox; review batches on human approval; write verified cross-linked vault notes and rebuild the catalogue. |
| **Planning & Architecture** | [`define-project`](skills/define-project/SKILL.md) · [`planning`](skills/planning/SKILL.md) · [`triage`](skills/triage/SKILL.md) · [`rnd`](skills/rnd/SKILL.md) | Funnel-interview before drafting; write resumable plan pointers and memory; drain queues and distribute closing lessons back into `NEXUS`; generate lateral options. |
| **Execution & Isolation** | [`dispatch`](skills/dispatch/SKILL.md) · [`autonomous-run`](skills/autonomous-run/SKILL.md) | Hand falsifiable briefs to subagents or shell runners; execute explicitly declared plans inside isolated git worktrees (`tools/run.sh`) logging every solo choice under *Decided alone*. |
| **Visual Review & Diagrams** | [`full-design`](skills/full-design/SKILL.md) · [`full-audit`](skills/full-audit/SKILL.md) · [`figure`](skills/figure/SKILL.md) | Compile clickable Yes / No / Discuss HTML review pages before building or iterating; generate editable, print-verified `.drawio` architecture schematics. |
| **Verification & Release** | [`audit`](skills/audit/SKILL.md) · [`release-cut`](skills/release-cut/SKILL.md) | Evidence-backed defect review at minimal scope; allowlist + planted-leak + cold-start release checklist before tagging or publishing. |
| **Anti-Atrophy Learning** | [`hiperfocus`](skills/hiperfocus/SKILL.md) | Temporary coaching mode where the human executes a repeating technical skill hands-on while the agent quizzes and tracks mastery until a defined exit criterion holds. |

---

## Repository Layout & Adopting Aevifex

```text
.
├── AGENTS.md                 # Behavioral operating contract (<= 10 KB)
├── PHILOSOPHY.md             # Keep vs. Attention design foundation
├── TUTORIAL.md               # Step-by-step guide to creating your own NEXUS vault
├── skills/                   # 15 clean reusable skills (.claude/skills & .agents/skills symlinks)
├── .claude/hooks/            # PreToolUse guard (guard.py), 3,052-case test suite, compaction & session hooks
├── tools/                    # 19 planted-fault verifiers, gate.sh, secret_scan.py, veil.py, run.sh, catalogue.py
├── audit/                    # Behavioral eval harness (95 YAML cases: 69 train · 26 held-out) + ablation runner
├── templates/vault/NEXUS/    # Complete 100%-passing starter vault instantiated by scripts/quickstart.sh
├── scripts/quickstart.sh     # One-command cold-start setup + 10-check verification
└── docs/                     # 3 offline visual showcases (harness, plan workflow, companion app) + 2 live sandboxes
```

To adopt Aevifex for your own research or engineering workflow, run `bash scripts/quickstart.sh` and follow [`TUTORIAL.md`](TUTORIAL.md) to configure your own owner name, project groups, and private `NEXUS` repository.

---

## Honest Scope & Known Limitations

- **Guard boundary:** `.claude/hooks/guard.py` executes only in runtimes that invoke Claude Code `PreToolUse` hooks; it does not run in browser/Cowork sessions and does not intercept plain file reads. **15 known bypass/visibility gaps** are codified directly in [`test_guard.py`](.claude/hooks/test_guard.py) rather than hidden. Optional defense-in-depth hooks for private secrets-keeper CLIs (`tools/keeper.py` / `/keeper-*`) stay dormant in `guard.py` unless deployed.
- **Offline vs. live evals:** All **3,989** deterministic checks (`tools/tests/run.sh`) run completely offline in under 30 seconds. Running full end-to-end agent trajectories in [`audit/harness/run_audit.py`](audit/harness/run_audit.py) requires an authenticated Claude CLI session.
- **Generalization status:** Built and refined daily on a single researcher's workflow across bioinformatics pipelines, machine learning experiments, and software projects. Released publicly under **Apache 2.0** ([`LICENSE`](LICENSE), [`NOTICE`](NOTICE)) so other researchers and engineers can inspect, reproduce, fork, and stress-test it.
