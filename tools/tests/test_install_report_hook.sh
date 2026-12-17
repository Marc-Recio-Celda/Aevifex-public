#!/usr/bin/env bash
# The planted faults of the vault's pre-commit hook (`tools/install-report-hook.sh`, R3 and R9):
# in a scratch vault in the house's shape, a commit with a report goes on and prints it, a
# commit with a dataset stops, and a commit on another branch is reported. It never touches the
# vault it lives beside.
#
#   bash tools/tests/test_report_hook.sh
#
# Exit 0 every case behaved · 1 a case did not · 2 could not run.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
KINDS="${AEVIFEX_KINDS:-}"
for k in "$KINDS" "$ROOT/NEXUS/00-09_System/03_Templates/KINDS.md" "$ROOT/templates/vault/NEXUS/00-09_System/03_Templates/KINDS.md" \
         "$ROOT/../KINDS.md"; do
  [ -n "$k" ] && [ -f "$k" ] && { KINDS="$k"; break; }
done
[ -f "$KINDS" ] || { echo "could not run: no KINDS.md (set AEVIFEX_KINDS)"; exit 2; }
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
WS="$TMP/ws"; mkdir -p "$WS/tools" "$WS/NEXUS/00-09_System/03_Templates"
cp "$ROOT"/tools/*.py "$ROOT/tools/install-report-hook.sh" "$WS/tools/" || exit 2
cp "$KINDS" "$WS/NEXUS/00-09_System/03_Templates/KINDS.md"
V="$WS/NEXUS"
git -C "$V" init -q -b main && git -C "$V" config user.email t@example.invalid \
  && git -C "$V" config user.name t && git -C "$V" config commit.gpgsign false || exit 2
(cd "$WS" && bash tools/install-report-hook.sh > "$TMP/install.txt" 2>&1) \
  || { echo "could not run: the installer failed"; cat "$TMP/install.txt"; exit 2; }
fail() { echo "$1"; exit 1; }

# 1 · a commit goes on, and its reports are printed (a scratch vault has no router to read).
echo '# A sheet' > "$V/00-09_System/03_Templates/x.md"; git -C "$V" add -A
(cd "$V" && git commit -qm one) > "$TMP/out" 2>&1 || fail "1 · a commit was stopped by a report: $(cat "$TMP/out")"
grep -q 'a report; the commit goes on' "$TMP/out" || fail "1 · the reports were not printed"

# 2 · a dataset stops the commit.
printf 'a,b\n' > "$V/t.csv"; git -C "$V" add t.csv
(cd "$V" && git commit -qm two) > "$TMP/out" 2>&1 && fail "2 · a dataset was committed"
grep -q 't.csv: a dataset' "$TMP/out" || fail "2 · the stop did not name the dataset"
git -C "$V" rm -q --cached t.csv; rm -f "$V/t.csv"

# 3 · a commit on another branch is reported, and goes on.
git -C "$V" checkout -q -b elsewhere; echo more >> "$V/00-09_System/03_Templates/x.md"
(cd "$V" && git commit -qam three) > "$TMP/out" 2>&1 || fail "3 · a commit on another branch was stopped"
grep -q 'not one of the named branches' "$TMP/out" || fail "3 · another branch was not reported"

# 4 · the catalogue is compared with the vault's settings: settings that leave a project out, and a
#     catalogue written with them, commit with no catalogue report (read without them, it differed).
git -C "$V" checkout -q main
mkdir -p "$V/00-09_System/00_Index" "$V/40-49_Projects/46_Elsewhere/One/nexus" "$V/10-19_Data-science/a"
printf 'exclude = ["40-49_Projects/46_Elsewhere"]\n' > "$V/00-09_System/00_Index/catalogue.toml"
printf '# A note\n\nOne line of it.\n' > "$V/10-19_Data-science/a/Note.md"
printf '# Decisions\n\n### One\n\n- **Date:** 2026-10-06\n' > "$V/40-49_Projects/46_Elsewhere/One/nexus/decisions.md"
python3 "$WS/tools/catalogue.py" --nexus "$V" --settings 00-09_System/00_Index/catalogue.toml --write > "$TMP/cat" 2>&1 \
  || { echo "could not run: the catalogue could not be written: $(cat "$TMP/cat")"; exit 2; }
git -C "$V" add -A
(cd "$V" && git commit -qm four) > "$TMP/out" 2>&1 || fail "4 · a commit was stopped: $(cat "$TMP/out")"
grep -q 'The catalogue against its rebuild' "$TMP/out" && fail "4 · the catalogue was compared without its settings: $(cat "$TMP/out")"
grep -q 'compile.py" --nexus' "$V/.git/hooks/pre-commit" || fail "4 · the hook does not check the compiled views"

# 5 · an autonomous run commits in a linked worktree of the vault (`tools/run.sh`, 5.6c), which
#     shares this hook: a clean commit goes on there, and a dataset staged there stops.
git -C "$V" worktree add -q -b run/x "$TMP/wt" main || { echo "could not run: git worktree add"; exit 2; }
echo 'a line of the run' >> "$TMP/wt/00-09_System/03_Templates/x.md"
git -C "$TMP/wt" commit -qam five > "$TMP/out" 2>&1 || fail "5 · a commit in a linked worktree was stopped: $(cat "$TMP/out")"
printf 'a,b\n' > "$TMP/wt/run.csv"; git -C "$TMP/wt" add run.csv
git -C "$TMP/wt" commit -qm six > "$TMP/out" 2>&1 && fail "5 · a dataset was committed in a linked worktree"
grep -q 'run.csv: a dataset' "$TMP/out" || fail "5 · the stop in a linked worktree did not name the dataset: $(cat "$TMP/out")"

# 6 · the reports of a run's commit read the run's own files, not the main folder's: an inbox
#     sheet that only the worktree holds, with an id taken twice, is what the inbox check reports.
git -C "$TMP/wt" rm -q --cached run.csv; rm -f "$TMP/wt/run.csv"
mkdir -p "$TMP/wt/00-09_System/01_Inbox"
printf '# The router\n\n**Names.** Projects: Garnet.\n' > "$TMP/wt/PINNED.md"
printf '# The agents\n\n<!-- why: a planted sheet. -->\n\nFormat: x\n\n- `N-261003-0900-Garnet` one · (a test)\n- `N-261003-0900-Garnet` the same id again · (a test)\n' > "$TMP/wt/00-09_System/01_Inbox/agents.md"
git -C "$TMP/wt" add -A
git -C "$TMP/wt" commit -qm seven > "$TMP/out" 2>&1 || fail "6 · a run's commit with a report was stopped: $(cat "$TMP/out")"
grep -q 'taken 2 times' "$TMP/out" || fail "6 · the inbox check did not read the run's own sheet: $(cat "$TMP/out")"
grep -q "no inbox at $V" "$TMP/out" && fail "6 · the inbox check read the main folder's files: $(cat "$TMP/out")"

# 7 · a run's own branch, run/x, is named by its place: its commits carry no report on the branch.
grep -q 'not one of the named branches' "$TMP/out" && fail "7 · a run's own branch was reported as not named: $(cat "$TMP/out")"

# 8 · with no --branches the one named branch is master: a commit on main is reported, and goes on.
echo 'one more line' >> "$V/00-09_System/03_Templates/x.md"
(cd "$V" && git commit -qam eight) > "$TMP/out" 2>&1 || fail "8 · a commit on a branch that is not master was stopped: $(cat "$TMP/out")"
grep -q "this commit is on main, not one of the named branches (master, or a run's run/" "$TMP/out" || fail "8 · the hook does not name master alone: $(cat "$TMP/out")"

N=$(grep -cE '^# [0-9]+ · ' "$ROOT/tools/tests/test_install_report_hook.sh")   # a numbered comment for each case: the total is counted, never typed
echo "$N/$N · reports never stop a commit · a dataset stops it · another branch is reported · the catalogue reads its settings · in a linked worktree a clean commit goes on and a dataset stops · a run's reports read its own files · a run's branch is named by its place · with no --branches, master alone is named"
