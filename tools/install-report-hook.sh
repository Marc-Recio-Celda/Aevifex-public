#!/usr/bin/env bash
# Install, in the vault, the pre-commit hook: the binary check, which stops a binary or a
# dataset entering history (AX-18's row), and then the reports, which never stop a commit:
# the lint (`tools/lint.py`, 4.7: every file's kind, the decision logs, the entry files'
# budgets, the library's links, and the paths, retired terms, sections cited by number, rule
# citations, cards and the desk's kinds lines of the standing files), the office check (the
# office against the router, each plan's shape, a plan staged without its pointer), the
# inbox's check, a record whose committed lines changed, the catalogue against its rebuild with
# the vault's settings, the compiled views against theirs, the projects' cartridges, a file of the
# archive that no line of its index names or a line whose box is missing, and work on a branch
# other than the named ones (AX-17's row; `master` with no --branches, and an autonomous run's
# `run/<plan>` by its place). The reports read the vault as the commit sees it, the worktree the
# hook runs in: a run commits in a worktree of its own (`tools/run.sh`), and until the rebuild's
# step 5.7c its commits were reported on the main folder's files, through the paths written here.
#
#   tools/install-report-hook.sh [--branches "master <his>"] [--dry-run]
#   (his own branch is named in the command, never here: this file is published)
#                                from Aevifex's root; the vault is ./NEXUS, or AEVIFEX_VAULT
#
# It is installed at the move, with the owner's yes, once the vault has the house's tree: before
# it, every old path reads as a file with no kind. A hook is a guard: it changes only with his
# yes (the desk's Never section; RULES.md, "The checks"). Hooks are not tracked by git, which
# is why this is a script. It never replaces a pre-commit hook it did not write: it says so and
# changes nothing.
#
# Why it exists: the rebuild's step 3.3, R3 (NEXUS/00-09_System/02_Office/blueprint/debate-r3.md),
# the box's second half, a commit that reports a file out of place, whoever wrote it; R9
# (2026-10-02) added the binary check's stop and the other reports; R11 (2026-10-03), the archive's;
# 4.7 (2026-10-05), the lint, which runs the kinds and decisions checks it replaces here; the
# move's final checks (2026-10-06), the catalogue's settings, without which its rebuild differs on
# every commit, and the compiled views' check (`RULES.md`, "What depends on the old rules").
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VAULT="$(cd "${AEVIFEX_VAULT:-$ROOT/NEXUS}" && pwd)"
BRANCHES="master"; DRY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --branches) BRANCHES="${2:-}"; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

KINDS="$VAULT/00-09_System/03_Templates/KINDS.md"
[ -f "$KINDS" ] || { echo "could not run: no $KINDS (the hook is installed at the move, in the house's tree)"; exit 2; }
for t in binary_check.py lint.py kinds_check.py office_check.py inbox_check.py records_check.py \
         decisions_check.py budget_check.py library_check.py catalogue.py compile.py projects_check.py \
         archive_check.py; do
  [ -f "$ROOT/tools/$t" ] || { echo "could not run: no tools/$t in $ROOT"; exit 2; }
done
git -C "$VAULT" rev-parse --git-dir >/dev/null 2>&1 || { echo "could not run: $VAULT is not a git repository"; exit 2; }
HP="$(git -C "$VAULT" config --get core.hooksPath || true)"
if [ -n "$HP" ]; then
  echo "core.hooksPath is set ($HP): a hook there would run in every repository that uses it. Nothing changed."
  exit 2
fi

# In a worktree `.git` is a file, so git is asked for the hooks' folder rather than assumed.
HOOKS="$(cd "$VAULT" && cd "$(git rev-parse --git-path hooks)" 2>/dev/null && pwd || true)"
[ -n "$HOOKS" ] || HOOKS="$VAULT/$(git -C "$VAULT" rev-parse --git-path hooks)"
HOOK="$HOOKS/pre-commit"
MARK="# Installed by tools/install-report-hook.sh: the binary check stops; the reports never do."

report() {  # report <label> <command...>: the hook's line for one check that only reports
  printf 'out=$(%s 2>&1) || printf %s %s "$out"\n' "$2" "'%s\\n'" "'$1 (a report; the commit goes on):'"
}
T="$ROOT/tools"
BODY="#!/usr/bin/env bash
$MARK
# The vault as this commit sees it: the worktree the hook runs in, a run's own when the run
# commits there, and the main folder when git cannot say or the house's tree is not there.
V=\$(git rev-parse --show-toplevel 2>/dev/null) || V=\"$VAULT\"
[ -f \"\$V/00-09_System/03_Templates/KINDS.md\" ] || V=\"$VAULT\"
python3 \"$T/binary_check.py\" --repo \"\$V\" --staged || exit \$?
$(report "The lint" "python3 \"$T/lint.py\" --aevifex \"$ROOT\" --nexus \"\$V\" --quiet")
$(report "The office check" "python3 \"$T/office_check.py\" --nexus \"\$V\" --staged")
$(report "The inbox check" "python3 \"$T/inbox_check.py\" --inbox \"\$V/00-09_System/01_Inbox\"")
$(report "The records check" "python3 \"$T/records_check.py\" \"\$V/00-09_System/03_Templates/KINDS.md\" --repo \"\$V\" --name NEXUS --staged")
$(report "The catalogue against its rebuild" "python3 \"$T/catalogue.py\" --nexus \"\$V\" --settings 00-09_System/00_Index/catalogue.toml --check")
$(report "The compiled views against their rebuild" "python3 \"$T/compile.py\" --nexus \"\$V\" --check")
$(report "The projects check" "python3 \"$T/projects_check.py\" --nexus \"\$V\"")
$(report "The archive check" "python3 \"$T/archive_check.py\" --nexus \"\$V\" --aevifex \"$ROOT\"")
branch=\$(git symbolic-ref --quiet --short HEAD || echo '(no branch)')
case \"\$branch\" in run/*) ;; *)  # an autonomous run's own branch (tools/run.sh), named by its place
  case \" $BRANCHES \" in *\" \$branch \"*) ;; *)
    echo \"  ! this commit is on \$branch, not one of the named branches ($BRANCHES, or a run's run/…): RULES.md, AX-17's row (a report; the commit goes on).\" ;;
  esac ;;
esac
exit 0"

if [ -e "$HOOK" ] && ! grep -qF "$MARK" "$HOOK" \
    && ! grep -qF "# Installed by tools/install-report-hook.sh: it reports, and never stops a commit." "$HOOK"; then
  echo "A pre-commit hook is already at $HOOK, and this script did not write it: nothing changed."
  exit 2
fi
if [ "$DRY" = 1 ]; then
  echo "Would write $HOOK:"
  echo "$BODY"
  exit 0
fi
mkdir -p "$HOOKS"
printf '%s\n' "$BODY" > "$HOOK"
chmod +x "$HOOK"
echo "Installed at $HOOK: every commit in the vault now stops on a binary or a dataset, and reports the rest without stopping."
