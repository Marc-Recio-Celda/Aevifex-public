#!/usr/bin/env bash
# Wire Aevifex's git hooks, so its checks stop depending on anyone remembering. Run once per
# clone, by the owner, since it reads the real denylist's path (B7):
#
#   tools/install-hooks.sh /path/to/denylist.txt [--vault PATH] [--branches "master <his>"]
#                          [--dry-run]
#
# His own branch is named in the command, never here: a name of his in this file would be
# published, and the gate stops it (R9's close, 2026-10-03). With no --branches the one named
# branch is `master`, the last state he approved; until the rebuild's step 5.7c the default
# still named the rebuild's own branch, deleted on 2026-10-10.
#
# pre-commit        the gate over what the commit will contain, with the vault whose groups'
#                   names its check 2b reads (./NEXUS unless --vault names another), and the
#                   binary check: either stops the commit. Then the reports, which never stop it: a change to
#                   PHILOSOPHY.md, for the owner to read in the diff (R3), the entry files' budgets,
#                   and work on a branch that is not one of the named ones (AX-17's row); an
#                   autonomous run's branch, `run/<plan>` (`tools/run.sh`), is named by its place.
# pre-merge-commit  the gate again, over the merge's result: a merge commit runs no pre-commit
#                   hook (B7). A fast-forward merge runs neither, and a commit made in a cloud
#                   session never passes them: after such a merge, run the gate in tracked mode
#                   (`bash tools/gate.sh --denylist <path>`), as each room's close does.
#
# Hooks are not tracked by git, which is why this is a script and not a file. A hook is a
# guard, and the git hooks are shut to agents: the owner runs this himself (the desk's Never
# section; R9). It never replaces a hook it did not write: it says so and changes nothing.
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
DENYLIST=""; BRANCHES="master"; DRY=0; VAULT="$ROOT/NEXUS"
while [ $# -gt 0 ]; do
  case "$1" in
    --branches) BRANCHES="${2:-}"; shift 2 ;;
    --vault) VAULT="${2:-}"; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    *) DENYLIST="$1"; shift ;;
  esac
done
DENYLIST="${DENYLIST:-${AEVIFEX_DENYLIST:-}}"

if [ -z "$DENYLIST" ] || [ ! -f "$DENYLIST" ]; then
  echo "  Give me the denylist: tools/install-hooks.sh /path/to/denylist.txt"
  echo "  It lives with the instance, never here — a list of names is personal data."
  exit 2
fi
HP="$(git -C "$ROOT" config --get core.hooksPath || true)"
if [ -n "$HP" ]; then
  echo "  core.hooksPath is set ($HP): a hook there would run in every repository that uses it. Nothing changed."
  exit 2
fi

# In a worktree `.git` is a file, not a directory, so the path is asked for rather
# than assumed. Building it by hand silently installed nothing here — and a hook
# that is not installed looks exactly like a hook that found nothing wrong.
HOOKS="$(cd "$ROOT" && git rev-parse --git-path hooks)"
case "$HOOKS" in /*) ;; *) HOOKS="$ROOT/$HOOKS" ;; esac
MARK="# Installed by tools/install-hooks.sh."
for h in pre-commit pre-merge-commit; do
  if [ -e "$HOOKS/$h" ] && ! grep -qF "$MARK" "$HOOKS/$h"; then
    echo "  A $h hook is already at $HOOKS/$h, and this script did not write it: nothing changed."
    exit 2
  fi
done

# ⚠️ Each check is invoked through `bash` or `python3` rather than by exec-ing the file. The
# gate's execute bit is not part of the gate: anything that writes the file without
# preserving mode — a sync, a container bridge, an unzip, a checkout from a filesystem with no
# mode bits — leaves a correct script that cannot be run, and every commit then dies with
# "Permission denied" naming the gate instead of anything wrong with the commit. That happened
# once and cost a working session. Reading a file needs no mode bit, so this form cannot fail
# that way.
PRE_COMMIT="#!/usr/bin/env bash
$MARK What the commit will contain is checked; a stop is exit 1 or 2.
bash \"$ROOT/tools/gate.sh\" --denylist \"$DENYLIST\" --vault \"$VAULT\" --staged || exit \$?
python3 \"$ROOT/tools/binary_check.py\" --repo \"$ROOT\" --staged || exit \$?
# The reports: they never stop the commit.
if git diff --cached --name-only | grep -qx 'PHILOSOPHY.md'; then
  echo '  ! PHILOSOPHY.md changes in this commit: the owner reads its diff (a report; the commit goes on).'
fi
if [ -d \"$ROOT/NEXUS/00-09_System\" ]; then  # the budgets are the house's, from the move on
  out=\$(python3 \"$ROOT/tools/budget_check.py\" \"$ROOT/NEXUS/00-09_System/00_Index/POINTING.md\" --workspace \"$ROOT\" 2>&1) \\
    || printf '%s\n' '  The budgets (a report; the commit goes on):' \"\$out\"
fi
branch=\$(git symbolic-ref --quiet --short HEAD || echo '(no branch)')
case \"\$branch\" in run/*) ;; *)  # an autonomous run's own branch (tools/run.sh), named by its place
  case \" $BRANCHES \" in *\" \$branch \"*) ;; *)
    echo \"  ! this commit is on \$branch, not one of the named branches ($BRANCHES, or a run's run/…): RULES.md, AX-17's row (a report; the commit goes on).\" ;;
  esac ;;
esac
exit 0"
PRE_MERGE="#!/usr/bin/env bash
$MARK A merge commit runs no pre-commit hook, so the gate checks the merge's result here.
bash \"$ROOT/tools/gate.sh\" --denylist \"$DENYLIST\" --vault \"$VAULT\" --staged"

if [ "$DRY" = 1 ]; then
  printf 'Would write %s:\n%s\n\nWould write %s:\n%s\n' "$HOOKS/pre-commit" "$PRE_COMMIT" "$HOOKS/pre-merge-commit" "$PRE_MERGE"
  exit 0
fi
mkdir -p "$HOOKS"
printf '%s\n' "$PRE_COMMIT" > "$HOOKS/pre-commit"
printf '%s\n' "$PRE_MERGE" > "$HOOKS/pre-merge-commit"
chmod +x "$HOOKS/pre-commit" "$HOOKS/pre-merge-commit"

# ⚠️ And repair the mode where git can keep it. `git update-index --chmod=+x` writes the
# bit into the INDEX, so it survives every checkout and every copy from then on. The hook
# change above stops a lost mode from breaking commits; this stops the file being wrong.
if [ -f "$ROOT/tools/gate.sh" ] && [ ! -x "$ROOT/tools/gate.sh" ]; then
  chmod +x "$ROOT/tools/gate.sh"
  git -C "$ROOT" update-index --chmod=+x tools/gate.sh 2>/dev/null || true
  echo "  ! tools/gate.sh was not executable — fixed, and the mode recorded in the index."
fi

echo "  ✓ pre-commit and pre-merge-commit hooks installed in $HOOKS"
echo "    denylist: $DENYLIST"
echo "    vault:    $VAULT (check 2b reads its groups' names there)"
echo
echo "  A commit, or a merge commit, made here now stops when it would publish a name or a"
echo "  project's path, or put a binary or a dataset into history. It does not see a"
echo "  fast-forward merge, nor a commit made elsewhere: after one, run the gate in tracked mode."
echo "  Skipping it (git commit --no-verify) is shut to agents; if you find yourself typing it"
echo "  twice, the gate is wrong, not the commit."
