#!/usr/bin/env bash
# Link this workspace's skills where supported agent runtimes look for them.
#
# The repository `skills/` folder is the single source of truth; `.claude/skills` and
# `.agents/skills` are relative symlinks so a fresh clone has active skills with zero drift.
#
#   bash tools/install-skills.sh            # dry run, shows what it would do
#   bash tools/install-skills.sh --apply    # creates the relative symlinks
#
# Idempotent; refuses to replace anything that is not already a symlink.
set -uo pipefail

DRY=1
[[ "${1:-}" == "--apply" ]] && DRY=0
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
rc=0

link() {  # $1 = source dir (absolute) · $2 = link path · $3 = target, relative to the link's own dir
  local src="$1" dst="$2" rel="$3"
  if [[ ! -d "$src" ]]; then echo "  skip    ${dst#$ROOT/}  (no $src)"; return 0; fi
  if [[ -L "$dst" && "$(readlink -f "$dst")" == "$(readlink -f "$src")" ]]; then
    echo "  ok      ${dst#$ROOT/} -> $rel"; return 0
  fi
  if [[ -e "$dst" && ! -L "$dst" ]]; then
    echo "  REFUSED ${dst#$ROOT/} exists and is not a symlink"; rc=1; return 0
  fi
  if (( DRY )); then
    echo "  would   ${dst#$ROOT/} -> $rel"
  else
    mkdir -p "$(dirname "$dst")" && ln -sfn "$rel" "$dst" \
      && echo "  linked  ${dst#$ROOT/} -> $rel" \
      || { echo "  FAILED  ${dst#$ROOT/}"; rc=1; }
  fi
}

echo "Workspace: $ROOT"
echo "Method skills:"
link "$ROOT/skills" "$ROOT/.claude/skills" "../skills"
link "$ROOT/skills" "$ROOT/.agents/skills" "../skills"

if (( DRY )); then
  echo
  echo "Dry run — nothing was changed. Re-run with --apply."
fi
exit $rc
