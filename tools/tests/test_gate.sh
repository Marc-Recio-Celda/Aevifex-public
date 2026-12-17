#!/usr/bin/env bash
# The gate's planted faults (`tools/gate.sh`; the tools' own rules: a check lands with a
# planted fault that fires it).
# Proves check 1 fires on a leak, check 1c on a leak inside an address, check 2b on a path
# into his projects in the house's tree, and that an empty tracked set could not run; last,
# it runs the gate over the method's own tracked files, which must pass.
#
# ⚠️ The plants of checks 2 and 2b are built when the test runs (`$A/41_Lab`, never the
# path written out), so the gate run over this file in the method's own commit does not
# find them: a test's plant is not his work.
#
# ⚠️ It builds a throwaway repository in a temp directory and runs the REAL gate against
# it in `--staged` mode. It never touches the repository it lives in: a test that plants
# a leak into the working tree is one bad exit away from committing it. **The denylist
# lives outside that repository**, where the real one lives — inside it, the gate finds
# the terms in the denylist itself and every run looks like a hit.
#
# ⚠️ **The assertion is check 1's own hit list, not the exit code and not the term.**
# Two earlier versions of this test were wrong in two different ways, and both passed
# something: exit 1 is also what check 3 returns for a repo with no allowlist, and **the
# gate never prints the term it found** — printing the personal data into a log would be
# the leak. It reports `file:line`. This is `AX-7` catching its own author twice.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
GATE="$ROOT/tools/gate.sh"
TMP="$(mktemp -d)"; REPO="$TMP/repo"; trap 'rm -rf "$TMP"' EXIT

mkdir -p "$REPO"
git -C "$REPO" init -q
git -C "$REPO" config user.email t@t; git -C "$REPO" config user.name t
printf '## HARD — a veto.\nZafiro\nTrastevere\n' > "$TMP/denylist.txt"

# Leaves check 1's hit list in $OUT, so check 3's allowlist complaint cannot be
# mistaken for a leak. ⚠️ It writes to a file rather than piping: the gate must run in
# the temp repository's own directory, and a function that both cd's and pipes is one
# more moving part in the thing everything else is verified against.
OUT="$TMP/hits"; ADDR="$TMP/addr"
leaks() {
  printf '%s\n' "$1" > "$REPO/doc.md"
  git -C "$REPO" add -A >/dev/null 2>&1
  cd "$REPO"
  bash "$GATE" --denylist "$TMP/denylist.txt" --staged > "$TMP/raw" 2>&1
  cd - >/dev/null
  sed -n '/personal data in files that would be published/,/^$/p' "$TMP/raw" > "$OUT"
  sed -n '/an address carrying a denied term/,/^$/p' "$TMP/raw" > "$ADDR"
}

# 1 · obvious: the term on its own, exactly as the denylist spells it.
leaks 'The Zafiro project ships on Friday.'
grep -q 'doc.md:1' "$OUT" || { echo "obvious plant did not fire"; exit 1; }

# 2 · subtle: the same term inside an address, which is how it actually escapes —
#     `@` and `-` read as word boundaries, so the address slips past a bare match.
leaks 'Write to owner-trastevere@example.org before the cut.'
grep -q 'doc.md:1' "$OUT" || { echo "subtle plant (term inside an address) did not fire"; exit 1; }

# 3 · negative control: a longer word that merely CONTAINS a denylist term.
#     A pattern with no closing boundary fires here, and a gate that fires on ordinary
#     words is switched off whole — which is why SOFT exists as a separate severity.
leaks 'The zafirolite mineral is unrelated to anything here.'
grep -q 'doc.md' "$OUT" && { echo "negative control fired — the gate matches inside words"; exit 1; }

# 4 · check 1c: the term glued to more letters inside an address. No word boundary follows
#     it, so check 1 cannot see it and only 1c can; and the denylist spells the term with a
#     capital, which 1c once compared against the lowercased address and missed (N-172).
leaks 'Write to trasteveremail@example.org before the cut.'
grep -q 'doc.md:1' "$ADDR" || { echo "glued plant (term inside an address, no boundary) did not fire"; exit 1; }

# 5 · negative control for 1c: an address that carries no listed term stays silent.
leaks 'Clone it from git@github.com as usual.'
grep -q 'doc.md' "$ADDR" && { echo "1c fired on an address with no denied term"; exit 1; }

# gate_rc runs the gate over the temp repository as it stands and leaves its exit code in RC.
gate_rc() {
  cd "$REPO"
  bash "$GATE" --denylist "${1:-$TMP/denylist.txt}" --staged > "$TMP/raw" 2>&1; RC=$?
  cd - >/dev/null
  sed -n '/personal data in files that would be published/,/^$/p' "$TMP/raw" > "$OUT"
}

# 6 · the commit carries the leak and the working tree does not: staged, then cleaned on disk
#     without staging again. The commit is made from the index, so the gate must read the index.
printf 'The Zafiro project ships on Friday.\n' > "$REPO/doc.md"; git -C "$REPO" add -A >/dev/null 2>&1
printf 'Nothing to see here.\n' > "$REPO/doc.md"
gate_rc
grep -q 'doc.md:1' "$OUT" || { echo "staged leak with a clean working copy did not fire"; exit 1; }

# 7 · negative control for 6: the leak only on disk, never staged, is not in the commit.
printf 'Nothing to see here.\n' > "$REPO/doc.md"; git -C "$REPO" add -A >/dev/null 2>&1
printf 'The Zafiro project ships on Friday.\n' > "$REPO/doc.md"
gate_rc
grep -q 'doc.md' "$OUT" && { echo "a leak that is not staged fired: the gate read the working tree"; exit 1; }
git -C "$REPO" checkout -q -- doc.md

# 8 · a leak in a staged file whose name has an accent. git prints such a name quoted
#     unless asked for raw names, and grep then cannot open it: the file went unchecked.
printf 'The Zafiro project ships on Friday.\n' > "$REPO/café.md"; git -C "$REPO" add -A >/dev/null 2>&1
gate_rc
grep -q 'café.md:1' "$OUT" || { echo "a leak in a file with an accented name did not fire"; exit 1; }
git -C "$REPO" rm -q --cached café.md; rm -f "$REPO/café.md"

# 9 · a denylist line that is not a valid pattern (a stray bracket) must stop the gate with 2.
#     Before, every grep failed quietly and the gate reported the commit clean.
printf '## HARD — a veto.\nZafiro\nTrast[evere\n' > "$TMP/broken.txt"
printf 'The Zafiro project ships on Friday.\n' > "$REPO/doc.md"; git -C "$REPO" add -A >/dev/null 2>&1
gate_rc "$TMP/broken.txt"
[ "$RC" -eq 2 ] || { echo "a broken denylist pattern did not stop the gate (exit $RC)"; exit 1; }

# 10 · a term joined by underscores, before it or after it (N-197): grep's word boundary
#      counts `_` as a letter, so `old_Zafiro` and `Trastevere_v2` passed check 1 until
#      2026-09-27. Case 3 stays the control: a letter glued to the term still hides it.
leaks "$(printf 'The notes are in old_Zafiro.\nThe file is Trastevere_v2.md.')"
grep -q 'doc.md:1' "$OUT" && grep -q 'doc.md:2' "$OUT" \
  || { echo "a term joined by underscores did not fire"; exit 1; }

# The next cases come from B7's ruling, built in R9 (2026-10-02): check 2b looks for the
# names of the vault's groups and projects. paths2 leaves check 2b's hit list in $P2; the
# fixture vault has a project of its own (41_Lab), a group (42_Mine), the vault's own
# project (43_Nexus), a name glued to it (43_NexusLab) and the area's index (40_Index).
P2="$TMP/paths2"; A="40-49_Projects"; VAULT="$TMP/vault"
mkdir -p "$VAULT/$A/41_Lab/proj" "$VAULT/$A/42_Mine" "$VAULT/$A/43_Nexus" "$VAULT/$A/43_NexusLab" "$VAULT/$A/40_Index"
paths2() {  # paths2 <text> [vault]
  printf '%s\n' "$1" > "$REPO/doc.md"
  git -C "$REPO" add -A >/dev/null 2>&1
  cd "$REPO"
  bash "$GATE" --denylist "$TMP/denylist.txt" --vault "${2:-$VAULT}" --staged > "$TMP/raw" 2>&1
  cd - >/dev/null
  sed -n "/named inside the public structure ($A)/,/^\$/p" "$TMP/raw" > "$P2"
}

# 11 · a path into one of his projects fires, as a path below the old projects folder always has.
paths2 "Its notes are in $A/41_Lab/proj/notes.md."
grep -q 'doc.md:1' "$P2" || { echo "a path into a project did not fire check 2b"; exit 1; }

# 12 · a group named alone fires too: its name is his, a lab's or his own projects'.
paths2 "The group is $A/42_Mine."
grep -q 'doc.md:1' "$P2" || { echo "a group named alone did not fire check 2b"; exit 1; }

# 13 · negative controls: the area alone, its index, the vault's own project, and a method's
#      example that names a group no vault of his has.
paths2 "$(printf 'The area is %s/.\nIts index is %s/40_Index/.\nThe vault s own project is %s/43_Nexus/nexus/.\nAn example: %s/46_Garden/beds.' "$A" "$A" "$A" "$A")"
grep -q 'doc.md' "$P2" && { echo "check 2b fired on the area, its index, 43_Nexus or an invented group"; exit 1; }

# 14 · a name glued to 43_Nexus is not 43_Nexus: when the vault has it, it fires.
paths2 "See $A/43_NexusLab/x."
grep -q 'doc.md:1' "$P2" || { echo "check 2b let a name glued to 43_Nexus through"; exit 1; }

# 15 · with no vault to read, check 2b falls back to the pattern and says so: any group fires,
#      and 43_Nexus still does not.
paths2 "$(printf 'An example: %s/46_Garden/beds.\nThe vault s own project is %s/43_Nexus/.' "$A" "$A")" "$TMP/no-vault"
grep -q 'doc.md:1' "$P2" && ! grep -q 'doc.md:2' "$P2" && grep -q 'check 2b by pattern' "$TMP/raw" \
  || { echo "with no vault, check 2b did not fall back to the pattern, or did not say so"; exit 1; }

# 16 · a vault with no projects area yet (before the move): no name to look for, and it says so.
mkdir -p "$TMP/old-vault"
paths2 "An example: $A/46_Garden/beds." "$TMP/old-vault"
! grep -q 'doc.md' "$P2" && grep -q 'no projects area yet' "$TMP/raw" \
  || { echo "a vault with no projects area did not leave check 2b silent and say so"; exit 1; }

# 17 · an exemption in check 2b is printed, like check 2's: an exemption you cannot see is a hole.
paths2 "Its notes are in $A/41_Lab/proj/notes.md. gate:allow a test of the exemption"
! grep -q 'doc.md' "$P2" && grep -q 'exempted line(s) in check 2b' "$TMP/raw" && grep -q 'doc.md:1' "$TMP/raw" \
  || { echo "an exemption in check 2b was not printed, or still fired"; exit 1; }

# 18 · tracked mode over a repository that tracks nothing could not run: exit 2, never a pass.
EMPTY="$TMP/empty"; mkdir -p "$EMPTY"; git -C "$EMPTY" init -q
cd "$EMPTY"; bash "$GATE" --denylist "$TMP/denylist.txt" > "$TMP/raw" 2>&1; RC=$?; cd - >/dev/null
[ "$RC" -eq 2 ] || { echo "tracked mode over nothing tracked did not stop with 2 (exit $RC)"; exit 1; }

# 19 · the method's own tracked files pass the gate, with a denylist of one term made up now,
#      which nothing can contain, and the vault beside them: no path into his work and no
#      file outside the allowlist. This is what stopped R9's own commit before it was fixed.
if git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  printf '## HARD — a veto.\nQz%sx%sq\n' "$RANDOM" "$RANDOM" > "$TMP/nothing.txt"
  VAULT_ARG="$ROOT/NEXUS"; [ -d "$VAULT_ARG" ] || VAULT_ARG="$ROOT/templates/vault/NEXUS"
  cd "$ROOT"; bash "$GATE" --denylist "$TMP/nothing.txt" --vault "$VAULT_ARG" > "$TMP/raw" 2>&1; RC=$?; cd - >/dev/null
  [ "$RC" -eq 0 ] || { echo "the gate over the method's own files did not pass (exit $RC):"; sed -n '1,30p' "$TMP/raw"; exit 1; }
else
  echo "could not run case 19: $ROOT is not a git repository"; exit 2
fi

N=$(grep -cE '^# [0-9]+ · ' "$ROOT/tools/tests/test_gate.sh")   # a numbered comment for each case: the total is counted, never typed
echo "$N/$N · obvious fires · address-embedded fires · substring stays silent · glued address fires · clean address stays silent · staged leak fires · unstaged leak stays silent · accented name fires · broken pattern stops the gate · underscore-joined names fire · a project's path fires · a group fires · the area, its index, 43_Nexus and an invented group stay silent · a name glued to 43_Nexus fires · no vault falls back to the pattern · no projects area yet stays silent · a 2b exemption is printed · nothing tracked could not run · the method's own files pass"
