#!/usr/bin/env bash
# The planted faults of `tools/dup-prose.sh`: the same prose typed into two files is reported,
# also when it arrives as a quotation; files that share only ids, paths and commands are not; a
# long copy is reported once; and a run with too little prose, or a missing file, could not run.
# Until the move these lived in the old per-axiom test, `tools/tests/ax-20.sh`, which went to the
# box with the axioms (`FATES.md`, 5.5); the check stays, reporting in the audit (R1).
#
#   bash tools/tests/test_dup_prose.sh
#
# Exit 0 every case behaved · 1 a case did not · 2 could not run.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DUP="$ROOT/tools/dup-prose.sh"
[ -f "$DUP" ] || { echo "could not run: no $DUP"; exit 2; }
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
fail() { echo "$1"; cat "$TMP/dup.out"; exit 1; }
dup() { printf '%s\n' "$1" > "$TMP/a.md"; printf '%s\n' "$2" > "$TMP/b.md"
        bash "$DUP" "$TMP/a.md" "$TMP/b.md" > "$TMP/dup.out" 2>&1; }

# 1 · a sentence typed into both files.
dup 'The operator decides and the auditors only ever report what they found.' \
    'Elsewhere: the operator decides and the auditors only ever report what they found.'
[ $? -eq 1 ] && grep -q '✗' "$TMP/dup.out" || fail "1 · a sentence in both files did not fire"

# 2 · the copy arrives as a quotation, which is how it happens: quoting the rule one serves reads
#     as respect for the source, and is a second copy that nothing regenerates.
dup 'A metric must be able to move in the bad direction, and the run where it does is the reason it exists.' \
    'This rule implements *"a metric must be able to move in the bad direction, and the run where it does is the reason it exists"*.'
[ $? -eq 1 ] && grep -q '✗' "$TMP/dup.out" || fail "2 · a quoted copy did not fire"

# 3 · control: two files that share only vocabulary, the same ids, paths and commands, which is
#     how a rule is cited. A check that flags it makes correct citation look like duplication.
dup 'Before merging, run `bash tools/gate.sh --staged --denylist "$DENYLIST"` and read its last line.' \
    'The gate is `bash tools/gate.sh --staged --denylist "$DENYLIST"`, and nothing else stops a commit.'
[ $? -eq 0 ] && ! grep -q '✗' "$TMP/dup.out" || fail "3 · shared ids and commands were read as copied prose"

# 4 · one long copy is reported once, its overlapping runs collapsed to the longest.
LONG='Every check lands with a planted fault that fires it, and a check that cannot run says so instead of passing quietly, because a silent pass is the worst result a check can give.'
dup "$LONG" "Our rule: $LONG"
[ "$(grep -c '^      ' "$TMP/dup.out")" -eq 1 ] || fail "4 · one long copy was not reported once"

# 5 · too little prose to compare is not called clean.
dup 'Two words.' 'Two words.'
[ $? -eq 2 ] || fail "5 · files with too little prose were called clean"

# 6 · a file that is not there could not run.
bash "$DUP" "$TMP/a.md" "$TMP/missing.md" > "$TMP/dup.out" 2>&1
[ $? -eq 2 ] || fail "6 · a missing file did not stop the run"

N=$(grep -cE '^# [0-9]+ · ' "$ROOT/tools/tests/test_dup_prose.sh")   # a numbered comment for each case: the total is counted, never typed
echo "$N/$N · a copy fires · a quoted copy fires · shared ids are silent · a long copy once · too little prose and a missing file could not run"
