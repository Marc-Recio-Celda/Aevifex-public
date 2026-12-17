#!/usr/bin/env bash
# The planted cases of the inbox's merge rule (the vault's `.gitattributes`; the rebuild's step
# 5.7c): in a scratch repository with the vault's own attributes, two writers that each add a
# line at the end of one sheet merge with both lines kept and no conflict, at the inbox's top
# and in a project's folder; the inbox's README, his own notes and a file outside the inbox
# still conflict, as any file does. It reads the attributes file and nothing else of the vault.
#
#   bash tools/tests/test_inbox_union.sh        (AEVIFEX_ATTRIBUTES names another attributes file)
#
# Exit 0 every case behaved · 1 a case did not · 2 could not run.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ATTR="${AEVIFEX_ATTRIBUTES:-$ROOT/NEXUS/.gitattributes}"
[ -f "$ATTR" ] || ATTR="$ROOT/templates/vault/NEXUS/.gitattributes"
[ -f "$ATTR" ] || { echo "could not run: no attributes file at $ATTR (set AEVIFEX_ATTRIBUTES)"; exit 2; }
TMP="$(mktemp -d)" || { echo "could not run: no temporary folder"; exit 2; }
trap 'rm -rf -- "$TMP"' EXIT
R="$TMP/vault"; I="00-09_System/01_Inbox"
mkdir -p "$R/$I/Garnet" "$R/notes" && cd "$R" || exit 2
git init -q -b main && git config user.email t@example.invalid && git config user.name t \
  && git config commit.gpgsign false || { echo "could not run: git init"; exit 2; }
cp "$ATTR" .gitattributes
for f in "$I/agents.md" "$I/Garnet/notes.md" "$I/Garnet/ideas.md" "$I/README.md" "$I/manual-notes.md" notes/log.md; do
  printf '# A file\n\n- the first line\n' > "$f"
done
git add -A && git commit -qm base || { echo "could not run: the first commit"; exit 2; }
fail() { echo "$1"; exit 1; }
both() {  # both <file>: two branches each add a line at the file's end; the merge's exit code in RC
  git checkout -q main; git branch -qD one two 2>/dev/null
  git checkout -q -b one; printf -- '- a line of the first writer\n' >> "$1"; git commit -qam one
  git checkout -q main; git checkout -q -b two; printf -- '- a line of the second writer\n' >> "$1"; git commit -qam two
  git merge -q -m both one > "$TMP/out" 2>&1; RC=$?
}
kept() { grep -q 'first writer' "$1" && grep -q 'second writer' "$1" && ! grep -q '^<<<<<<<\|^>>>>>>>' "$1"; }

# 1 · two lines added at the end of a sheet at the inbox's top: both kept, no conflict.
both "$I/agents.md"
[ "$RC" -eq 0 ] && kept "$I/agents.md" || fail "1 · two writers' lines on a sheet at the inbox's top met as a conflict: $(cat "$TMP/out")"
git checkout -q main; git merge -q two 2>/dev/null

# 2 · the same on a project's sheet.
both "$I/Garnet/notes.md"
[ "$RC" -eq 0 ] && kept "$I/Garnet/notes.md" || fail "2 · two writers' lines on a project's sheet met as a conflict: $(cat "$TMP/out")"
git checkout -q main; git merge -q two 2>/dev/null

# 3 · and on a project's park of ideas.
both "$I/Garnet/ideas.md"
[ "$RC" -eq 0 ] && kept "$I/Garnet/ideas.md" || fail "3 · two writers' lines on a park of ideas met as a conflict: $(cat "$TMP/out")"
git checkout -q main; git merge -q two 2>/dev/null

# 4 · the inbox's README is rewritten, not added to: it conflicts, as any file.
both "$I/README.md"
[ "$RC" -ne 0 ] || fail "4 · the inbox's README merged by union"
git merge --abort 2>/dev/null

# 5 · his own notes are his alone to write: no union there.
both "$I/manual-notes.md"
[ "$RC" -ne 0 ] || fail "5 · his own notes merged by union"
git merge --abort 2>/dev/null

# 6 · a file outside the inbox conflicts as before.
both notes/log.md
[ "$RC" -ne 0 ] || fail "6 · a file outside the inbox merged by union"
git merge --abort 2>/dev/null

N=$(grep -cE '^# [0-9]+ · ' "$ROOT/tools/tests/test_inbox_union.sh")   # a numbered comment for each case: the total is counted, never typed
echo "$N/$N · two writers' lines are both kept on a sheet at the inbox's top, on a project's sheet and on its ideas · the README, his own notes and a file outside the inbox still conflict"
