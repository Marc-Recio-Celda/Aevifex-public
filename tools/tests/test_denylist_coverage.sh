#!/usr/bin/env bash
# The planted faults of `tools/denylist-coverage.sh` (R9, on B7's ruling): over an invented
# projects area in the house's shape, with an invented denylist, it sees a name after a
# folder's number, skips the area's index, reads a never-listed name after its number, and
# fires on a name the list lacks. It never reads the real denylist.
#
#   bash tools/tests/test_denylist_coverage.sh
#
# Exit 0 every case behaved · 1 a case did not · 2 could not run.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
TOOL="$ROOT/tools/denylist-coverage.sh"
[ -f "$TOOL" ] || { echo "could not run: no $TOOL"; exit 2; }
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
P="$TMP/40-49_Projects"
mkdir -p "$P/40_Index" "$P/41_Zafiro/trastevere2" "$P/43_Nexus/nexus"
printf '## HARD — a veto.\nZafiro\nTrastevere\n## SOFT\n## NEVER LISTED\n#   nexus      the vault itself, vocabulary\n' > "$TMP/denylist.txt"
run() { bash "$TOOL" --denylist "$TMP/denylist.txt" --projects "$P" > "$TMP/out" 2>&1; RC=$?; }

# 1 · a name after a folder's number, and one with a version, are covered; the index and the
#     vault's own project are not findings.
run
[ "$RC" -eq 0 ] || { echo "1 · the house's shape came back uncovered:"; cat "$TMP/out"; exit 1; }

# 2 · a project the list lacks fires, after its group's number.
mkdir -p "$P/42_Hidden"
run
[ "$RC" -eq 1 ] && grep -q 'UNCOVERED: 42_Hidden' "$TMP/out" \
  || { echo "2 · a name missing from the list did not fire:"; cat "$TMP/out"; exit 1; }
rmdir "$P/42_Hidden"

# 3 · a missing denylist could not run: exit 2, never a pass.
bash "$TOOL" --denylist "$TMP/none.txt" --projects "$P" > "$TMP/out" 2>&1; RC=$?
[ "$RC" -eq 2 ] || { echo "3 · a missing denylist did not stop with 2 (exit $RC)"; exit 1; }

N=$(grep -cE '^# [0-9]+ · ' "$ROOT/tools/tests/test_denylist_coverage.sh")   # a numbered comment for each case: the total is counted, never typed
echo "$N/$N · names after a number are covered, the index and 43_Nexus are skipped · a missing name fires · no denylist could not run"
