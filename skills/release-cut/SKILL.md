---
name: release-cut
description: Cuts a verified public release of the method repository — auditing the tracked allowlist, proving `tools/gate.sh` fires on a planted leak before trusting it, running `tools/secret_scan.py`, executing `tools/tests/run.sh` and a clean cold-start check on `templates/vault/NEXUS/`, and running a fresh-agent cold review before tagging. Use before publishing or tagging a public release.
---

# release-cut

The executable release gate. **No public cut ships on inspection alone: every security and functional invariant must be proved live in order, and any failure stops the cut.**

## Occasion

Before publishing, updating, or tagging any public release of the method repository.

## 1 · Verify the tracked set matches the allowlist

```bash
git ls-files
```

Confirm every tracked file is explicitly allowed by `.gitignore`'s default-deny `!` rules, every `!` rule has real tracked files behind it (including relative skill symlinks `.claude/skills` and `.agents/skills`), and no untracked or private artifacts slipped across the boundary. **Always inspect `git ls-files`, never the working tree.**

## 2 · Prove leak and secret checks fire, then run them

**Always plant before trusting.** A broken regex returns clean output indistinguishable from a clean repository.

1. Run `python3 tools/secret_scan.py --selftest` (proves all credential patterns fire on synthetic plants and stay silent on negative controls), then `python3 tools/secret_scan.py --repo .` and `python3 tools/binary_check.py --repo .` -> both must exit `0`.
2. Plant a synthetic denylist term in a scratch copy outside the repo and confirm `tools/gate.sh` catches it; verify `bash tools/tests/test_gate.sh` passes.
3. Run `bash tools/gate.sh --denylist <owner-denylist>` against the real release tree -> must exit `0`.

## 3 · Run full test suite and cold-start starter-kit verification

In an isolated `/tmp` copy of the release tree:
1. Run `bash scripts/quickstart.sh` (copies `templates/vault/NEXUS` -> `NEXUS`, initializes git, builds catalogue, sets up sample denylist).
2. Run every structural verifier and require **exit `0`**:
   - `bash tools/tests/run.sh` (all planted-fault tests, `.claude/hooks/test_guard.py`, `audit/harness/tests`, and the rule *"every check has its test"*)
   - `python3 tools/lint.py`
   - `python3 tools/office_check.py --nexus NEXUS`
   - `python3 tools/projects_check.py --nexus NEXUS`
   - `python3 tools/inbox_check.py --inbox NEXUS/00-09_System/01_Inbox`
   - `python3 tools/kinds_check.py NEXUS/00-09_System/03_Templates/KINDS.md --nexus NEXUS --aevifex .`
   - `python3 tools/decisions_check.py NEXUS/40-49_Projects/41_Example/example-project/nexus/decisions.md`
   - `python3 tools/budget_check.py NEXUS/00-09_System/00_Index/POINTING.md --workspace .`
   - `python3 tools/inventory.py`

## 4 · Fresh-agent cold review

Hand a fresh agent **only the exported release directory** (zero vault context) and ask it to:
1. Explain the architecture and find the active starter plan from files alone;
2. Verify that every documented command works and no dead links, mutilated prose, or private/sensitive traces remain.

Fix every finding or declare explicit limitations in release notes before tagging.

## 5 · Tag and record (owner's act)

Only after steps 1–4 pass completely, present the exact diff, verification summary, and tagging/push commands for the owner to approve and execute. Record the source commit SHA and check outputs in the release ledger.

## What it does not do

It fixes nothing silently, never bypasses a failing gate, and never pushes or publishes without the owner's explicit confirmation.
