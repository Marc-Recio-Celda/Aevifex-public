#!/usr/bin/env bash
# Initialize a working starter NEXUS vault beside Aevifex and verify every check passes.
#
#   bash scripts/quickstart.sh
#
# Creates ./NEXUS/ from templates/vault/NEXUS/, initializes it as a private git repository,
# copies denylist.example.txt -> denylist.txt, generates the compiled knowledge catalogue,
# and runs all 10 structural verifiers. Safe to re-run against an existing NEXUS/.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ -e "$ROOT/NEXUS" ]; then
  echo "quickstart: $ROOT/NEXUS already exists — running verification against it."
else
  echo "── 1. Copy starter vault from templates/vault/NEXUS -> NEXUS"
  cp -a "$ROOT/templates/vault/NEXUS" "$ROOT/NEXUS"
  cp "$ROOT/NEXUS/00-09_System/06_Security/denylist.example.txt" \
     "$ROOT/NEXUS/00-09_System/06_Security/denylist.txt"
  # Seed one non-matching synthetic HARD term (assembled at runtime so this script never holds it whole).
  SENTINEL="synthetic-starter""-private-sentinel"
  awk -v s="$SENTINEL" '1; /^## HARD$/ { print s }' \
    "$ROOT/NEXUS/00-09_System/06_Security/denylist.txt" > "$ROOT/NEXUS/00-09_System/06_Security/denylist.txt.tmp"
  mv "$ROOT/NEXUS/00-09_System/06_Security/denylist.txt.tmp" "$ROOT/NEXUS/00-09_System/06_Security/denylist.txt"

  echo "── 2. Initialize NEXUS as its own private git repository"
  git -C "$ROOT/NEXUS" init -q
  git -C "$ROOT/NEXUS" config user.name "${GIT_AUTHOR_NAME:-Aevifex Owner}"
  git -C "$ROOT/NEXUS" config user.email "${GIT_AUTHOR_EMAIL:-owner@example.invalid}"
  git -C "$ROOT/NEXUS" add -A
  git -C "$ROOT/NEXUS" commit -q -m "Initialize starter NEXUS vault"
fi

echo "── 3. Build compiled knowledge catalogue"
python3 "$ROOT/tools/catalogue.py" \
  --nexus "$ROOT/NEXUS" \
  --settings 00-09_System/00_Index/catalogue.toml \
  --write

echo "── 4. Run structural verification suite against starter vault"
python3 "$ROOT/tools/lint.py"
python3 "$ROOT/tools/office_check.py" --nexus "$ROOT/NEXUS"
python3 "$ROOT/tools/projects_check.py" --nexus "$ROOT/NEXUS"
python3 "$ROOT/tools/inbox_check.py" --inbox "$ROOT/NEXUS/00-09_System/01_Inbox"
python3 "$ROOT/tools/kinds_check.py" "$ROOT/NEXUS/00-09_System/03_Templates/KINDS.md" --nexus "$ROOT/NEXUS" --aevifex "$ROOT"
python3 "$ROOT/tools/decisions_check.py" \
  "$ROOT/NEXUS/00-09_System/02_Office/DECISIONS.md" \
  "$ROOT/NEXUS/40-49_Projects/41_Example/example-project/nexus/decisions.md"
python3 "$ROOT/tools/budget_check.py" "$ROOT/NEXUS/00-09_System/00_Index/POINTING.md" --workspace "$ROOT"
python3 "$ROOT/tools/library_check.py" --nexus "$ROOT/NEXUS" --settings 00-09_System/00_Index/catalogue.toml --catalogue
python3 "$ROOT/tools/archive_check.py" --nexus "$ROOT/NEXUS"
python3 "$ROOT/tools/inventory.py" >/dev/null
echo "  ✓ inventory.py clean"

echo ""
echo "Starter vault ready and verified at: $ROOT/NEXUS"
echo "Next steps:"
echo "  1. Run the full planted-fault + guard suite: bash tools/tests/run.sh"
echo "  2. Edit NEXUS/00-09_System/06_Security/denylist.txt with your own private terms"
echo "  3. Open an agent session at $ROOT and follow TUTORIAL.md"
