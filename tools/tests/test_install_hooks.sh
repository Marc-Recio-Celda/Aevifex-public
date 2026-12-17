#!/usr/bin/env bash
# The planted faults of Aevifex's git hooks (`tools/install-hooks.sh`, R9 on B7's ruling): in a
# scratch repository with an invented denylist, the pre-commit hook stops a leak and a dataset
# and only reports a commit on another branch, and the pre-merge-commit hook stops a merge that
# brings a leak in. It never touches the repository it lives in.
#
#   bash tools/tests/test_install_hooks.sh
#
# Exit 0 every case behaved · 1 a case did not · 2 could not run.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
WS="$TMP/ws"; mkdir -p "$WS/tools"
for f in gate.sh binary_check.py install-hooks.sh; do
  cp "$ROOT/tools/$f" "$WS/tools/" || { echo "could not run: no tools/$f"; exit 2; }
done
# The budgets' report runs only where the vault has the house's tree (from the move on), which
# this scratch repository never has; the check rides along where it exists.
[ ! -f "$ROOT/tools/budget_check.py" ] || cp "$ROOT/tools/budget_check.py" "$WS/tools/"
cd "$WS" || exit 2
git init -q -b main && git config user.email t@example.invalid && git config user.name t \
  && git config commit.gpgsign false || { echo "could not run: git init"; exit 2; }
printf '/*\n!/.gitignore\n!/tools\n!/tools/**\n!/doc.md\n!/other.md\n' > .gitignore
printf '## HARD — a veto.\nZafiro\n' > "$TMP/denylist.txt"
bash tools/install-hooks.sh "$TMP/denylist.txt" > "$TMP/install.txt" 2>&1 \
  || { echo "could not run: the installer failed"; cat "$TMP/install.txt"; exit 2; }
fail() { echo "$1"; exit 1; }

echo hello > doc.md; echo o > other.md; git add -A
git commit -qm first > "$TMP/out" 2>&1 || fail "1 · a clean commit was stopped: $(cat "$TMP/out")"

echo 'the Zafiro lab' > doc.md; git add doc.md
git commit -qm leak > "$TMP/out" 2>&1 && fail "2 · a leak was committed"
git checkout -q HEAD -- doc.md

printf '!/data.csv\n' >> .gitignore; printf 'a,b\n' > data.csv; git add .gitignore data.csv
git commit -qm csv > "$TMP/out" 2>&1 && fail "3 · a dataset was committed"
grep -q 'data.csv: a dataset' "$TMP/out" || fail "3 · the dataset's stop did not name it"
git rm -q --cached data.csv; rm -f data.csv; git checkout -q HEAD -- .gitignore

git checkout -q -b side; echo side >> doc.md
git commit -qam side > "$TMP/out" 2>&1 || fail "4 · a commit on another branch was stopped"
grep -q 'not one of the named branches' "$TMP/out" || fail "4 · a commit on another branch was not reported"

git checkout -q main; echo two >> other.md; git commit -qam two > /dev/null 2>&1
git merge --no-ff -q -m merge side > "$TMP/out" 2>&1 || fail "5 · a clean merge was stopped: $(cat "$TMP/out")"

git checkout -q side; echo 'Zafiro again' >> doc.md
git -c core.hooksPath=/nonexistent commit -qam leak-on-side > /dev/null 2>&1   # made elsewhere, unchecked
git checkout -q main
git merge --no-ff -q -m merge2 side > "$TMP/out" 2>&1 && fail "6 · a merge bringing a leak in was not stopped"
git merge --abort 2>/dev/null

# An autonomous run commits in a linked worktree (`tools/run.sh`, 5.6c), which shares the main
# folder's hooks: they must read the worktree's own index, not the main folder's.
git checkout -q main
git worktree add -q -b run/x "$TMP/wt" main || { echo "could not run: git worktree add"; exit 2; }
echo 'a line of the run' >> "$TMP/wt/other.md"
git -C "$TMP/wt" commit -qam "in a worktree" > "$TMP/out" 2>&1 || fail "7 · a clean commit in a linked worktree was stopped: $(cat "$TMP/out")"
grep -q 'not one of the named branches' "$TMP/out" && fail "10 · a run's own branch, run/x, was reported as not named: $(cat "$TMP/out")"
echo 'the Zafiro lab' > "$TMP/wt/doc.md"; git -C "$TMP/wt" add doc.md
git -C "$TMP/wt" commit -qm leak > "$TMP/out" 2>&1 && fail "8 · a leak was committed in a linked worktree"
git -C "$TMP/wt" checkout -q HEAD -- doc.md
printf '!/data.csv\n' >> "$TMP/wt/.gitignore"; printf 'a,b\n' > "$TMP/wt/data.csv"; git -C "$TMP/wt" add .gitignore data.csv
git -C "$TMP/wt" commit -qm csv > "$TMP/out" 2>&1 && fail "9 · a dataset was committed in a linked worktree"
grep -q 'data.csv: a dataset' "$TMP/out" || fail "9 · the dataset's stop in a linked worktree did not name it"

# With no --branches the one named branch is master, and the rebuild's own branch, long deleted, is gone.
grep -q "named branches (master, or a run's run/" "$WS/.git/hooks/pre-commit" || fail "11 · installed with no --branches, the hook does not name master alone"
git checkout -q main; echo three >> other.md
git commit -qam three > "$TMP/out" 2>&1 || fail "12 · a commit on a branch that is not master was stopped"
grep -q 'this commit is on main, not one of the named branches' "$TMP/out" || fail "12 · a commit on a branch that is not master was not reported"

N=$(grep -oE 'fail "[0-9]+ · ' "$ROOT/tools/tests/test_install_hooks.sh" | sort -u | wc -l | tr -d ' ')   # each case numbers its messages: the total is counted, never typed
echo "$N/$N · a clean commit passes · a leak stops · a dataset stops · another branch is reported · a clean merge passes · a merge bringing a leak stops · in a linked worktree a clean commit passes, a leak stops and a dataset stops · a run's branch is named by its place · with no --branches, master alone is named"
