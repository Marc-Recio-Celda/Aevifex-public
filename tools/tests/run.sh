#!/usr/bin/env bash
# Runs every check's planted faults, and fails on a check that has none (the tools' own rules,
# `tools/AGENTS.md`: the company's AX-7, a check is adopted only after a planted fault fires it).
#
#   bash tools/tests/run.sh
#
# A check is a tool in `tools/` (or the guard in `.claude/hooks/`) whose header says it can
# answer "could not run": every check must (AX-22). The words are looked for in its first 60
# lines with the line breaks and the comment marks taken out, so that a header that wraps
# them is still known for a check (until 2026-11-28 five verifiers went unseen that way: the
# rebuild's step 5.7c; `tests/test_suite_rule.sh` plants it). Its test is found by its name: its own
# `--selftest`, or `tools/tests/test_<name>.sh`; the guard's is `.claude/hooks/test_guard.py`.
# The audit harness's own planted faults (`audit/harness/tests/`) run here too.
# It replaces the runner that read `AXIOMS.md` as the index of its tests (R9, 2026-10-02):
# the move boxed the axioms, their per-axiom tests (`tests/ax-*.sh`) and the tools only those
# tests covered (`FATES.md`, R9 and 5.5), and each check that stays keeps its test beside it,
# as `dup-prose.sh` does with `tests/test_dup_prose.sh` (the move's final checks, 2026-10-06).
#
# Exit 0 every test passed and every check has one · 1 a test failed or a check has none ·
# 2 could not run, which is NOT a pass.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT" || exit 2
shopt -s nullglob
fail=0; ran=0

say() { printf '  %s %-28s %s\n' "$1" "$2" "$3"; }
run_one() {  # run_one <label> <command...>
  local label="$1"; shift
  local out
  if out=$("$@" 2>&1); then
    case "$out" in "guard tests:"*) say "✓" "$label" "$(printf '%s\n' "$out" | head -n 1)" ;;
      *) say "✓" "$label" "$(printf '%s\n' "$out" | tail -n 1)" ;; esac
  else
    say "✗" "$label" "FAILED"
    printf '%s\n' "$out" | tail -n 20 | sed 's/^/      /'
    fail=1
  fi
  ran=$((ran + 1))
}

echo "── the checks' tests"
for t in tools/tests/test_*.sh; do run_one "$(basename "$t")" bash "$t"; done
# budget_check.py measures against POINTING.md's own table, so its plants need the file.
POINTING=""
for p in NEXUS/00-09_System/00_Index/POINTING.md templates/vault/NEXUS/00-09_System/00_Index/POINTING.md ../POINTING.md; do
  [ -f "$p" ] && { POINTING="$p"; break; }
done
for t in tools/*.py; do
  grep -q -- '--selftest' "$t" || continue
  if [ "$(basename "$t")" = budget_check.py ]; then
    if [ -n "$POINTING" ]; then run_one "budget_check.py --selftest" python3 "$t" "$POINTING" --selftest
    else say "✗" "budget_check.py --selftest" "could not run: no POINTING.md"; fail=1; fi
    continue
  fi
  run_one "$(basename "$t") --selftest" python3 "$t" --selftest
done
[ -f .claude/hooks/test_guard.py ] && run_one "test_guard.py" python3 .claude/hooks/test_guard.py
[ -d audit/harness/tests ] && run_one "the audit harness's tests" python3 -m unittest discover -s audit/harness/tests
[ "$ran" -gt 0 ] || { echo "  tests: nothing ran — refusing to call that clean"; exit 2; }

echo "── a check with no test"
missing=0
for c in tools/*.py tools/*.sh .claude/hooks/guard.py; do
  [ -f "$c" ] || continue
  # The guard is a check by its place: its header says what it does when it cannot check a
  # call far below its first 60 lines, and it must never lose its test unseen.
  if [ "$c" != .claude/hooks/guard.py ]; then
    head -n 60 "$c" | sed -E 's/^[[:space:]]*#+[[:space:]]?//' | tr '\n' ' ' \
      | grep -qiE 'could[[:space:]]+not[[:space:]]+run' || continue      # not a check
  fi
  name="$(basename "$c")"; stem="${name%.*}"; stem="${stem//-/_}"
  if grep -q -- '--selftest' "$c" || [ -f "tools/tests/test_${stem}.sh" ] \
      || { [ "$name" = guard.py ] && [ -f .claude/hooks/test_guard.py ]; }; then
    continue
  fi
  echo "  ✗ $c says it can fail to run, and has no planted fault: give it --selftest or tools/tests/test_${stem}.sh"
  missing=1
done
[ "$missing" -eq 0 ] && echo "  ✓ every check has its test"

[ "$fail" -eq 0 ] && [ "$missing" -eq 0 ]
