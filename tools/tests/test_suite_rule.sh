#!/usr/bin/env bash
# The planted faults of the suite's own rule, «every check has its test» (`tools/tests/run.sh`;
# the tools' rules, `tools/AGENTS.md`): in a scratch tree with a copy of the runner, a check
# whose header says "could not run" and has no test fails the suite, whether the words sit on
# one line or are wrapped over two, in a script's docstring or in a shell's comments; a tool
# that never says them is no check; a check with its `--selftest` passes; and the guard, whose
# long header says it far below its first lines, is a check by its place.
#
#   bash tools/tests/test_suite_rule.sh
#
# Exit 0 every case behaved · 1 a case did not · 2 could not run.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
RUNNER="$ROOT/tools/tests/run.sh"
[ -f "$RUNNER" ] || { echo "could not run: no $RUNNER"; exit 2; }
TMP="$(mktemp -d)" || { echo "could not run: no temporary folder"; exit 2; }
trap 'rm -rf -- "$TMP"' EXIT
mkdir -p "$TMP/tools/tests"
cp "$RUNNER" "$TMP/tools/tests/run.sh"
fail() { echo "$1"; sed 's/^/    /' "$TMP/out"; exit 1; }
suite() { bash "$TMP/tools/tests/run.sh" > "$TMP/out" 2>&1; RC=$?; }

# A check with its own selftest, so that the scratch suite has something to run.
printf '%s\n' '#!/usr/bin/env python3' '"""A check. Exit 2 when it could not run, never a pass. --selftest plants its fault."""' \
  'import sys' 'print("selftest: 1 passed, 0 failed")' > "$TMP/tools/tested_check.py"

# 1 · a check with its selftest, alone: the suite passes.
suite
[ "$RC" -eq 0 ] || fail "1 · a check with its selftest did not pass (exit $RC):"

# 2 · a check that says the words on one line and has no test fails the suite, by its name.
printf '%s\n' '#!/usr/bin/env python3' '"""A check. Exit 2 when it could not run."""' 'import sys' > "$TMP/tools/plain_check.py"
suite
[ "$RC" -eq 1 ] && grep -q 'tools/plain_check.py says it can fail to run' "$TMP/out" || fail "2 · a check with no test was not reported:"
rm "$TMP/tools/plain_check.py"

# 3 · the same when its docstring wraps the words over two lines, as four verifiers' did.
printf '%s\n' '#!/usr/bin/env python3' '"""A check.' '' 'Exit status: 0 when nothing is found; 2 when it could' 'not run, which is never a pass.' '"""' 'import sys' > "$TMP/tools/wrapped_check.py"
suite
[ "$RC" -eq 1 ] && grep -q 'tools/wrapped_check.py says it can fail to run' "$TMP/out" || fail "3 · a check whose header wraps the words was not known for a check:"
rm "$TMP/tools/wrapped_check.py"

# 4 · and when a shell script's comments wrap them, a comment mark between the words.
printf '%s\n' '#!/usr/bin/env bash' '# A check. Exit 2 when it could' '#   not run, never a pass.' 'exit 0' > "$TMP/tools/wrapped-check.sh"
suite
[ "$RC" -eq 1 ] && grep -q 'tools/wrapped-check.sh says it can fail to run' "$TMP/out" || fail "4 · a shell check whose comments wrap the words was not known for a check:"
rm "$TMP/tools/wrapped-check.sh"

# 5 · a tool that never says the words is no check, and needs no test: the suite passes.
printf '%s\n' '#!/usr/bin/env python3' '"""A maintenance script. It could run for a while, and it is not a check."""' 'import sys' > "$TMP/tools/helper.py"
suite
[ "$RC" -eq 0 ] || fail "5 · a tool that is no check was taken for one (exit $RC):"

# 6 · a check whose test is a file of its name passes without a selftest.
printf '%s\n' '#!/usr/bin/env bash' '# A check. Exit 2 when it could not run.' 'exit 0' > "$TMP/tools/named-check.sh"
printf '%s\n' '#!/usr/bin/env bash' 'echo "1/1 · its plant fires"' > "$TMP/tools/tests/test_named_check.sh"
suite
[ "$RC" -eq 0 ] || fail "6 · a check with a test of its name did not pass (exit $RC):"

# 7 · the guard is a check by its place, whatever its header's first lines say: without its
#     test the suite fails, and names it.
mkdir -p "$TMP/.claude/hooks"
printf '%s\n' '#!/usr/bin/env python3' '"""The guard. A long header that says elsewhere what it does when it cannot check a call."""' 'import sys' > "$TMP/.claude/hooks/guard.py"
suite
[ "$RC" -eq 1 ] && grep -q '.claude/hooks/guard.py says it can fail to run' "$TMP/out" || fail "7 · a guard with no test was not reported:"

# 8 · and with its test beside it, the suite passes.
printf '%s\n' '#!/usr/bin/env python3' 'print("guard tests: 1 checks, 0 failed, 0 known gaps")' > "$TMP/.claude/hooks/test_guard.py"
suite
[ "$RC" -eq 0 ] || fail "8 · a guard with its test did not pass (exit $RC):"

N=$(grep -cE '^# [0-9]+ · ' "$ROOT/tools/tests/test_suite_rule.sh")   # a numbered comment for each case: the total is counted, never typed
echo "$N/$N · a tested check passes · an untested one fails, on one line, wrapped in a docstring and wrapped in comments · a tool that is no check needs no test · a test of its name counts · the guard is a check by its place"
