#!/usr/bin/env bash
# The accounts' registry (`tools/accounts.py`), over an invented one: a use takes its default until a choice is
# written, a choice it cannot drive is refused, a profile without a login binds nothing, a provider with no variable
# is not launchable, the page's view names no folder, and a registry missing or malformed is said, never guessed.
#
#   bash tools/tests/test_accounts.sh
#
# Exit 0 every case behaved · 1 a case did not · 2 could not run.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
T="$ROOT/tools/accounts.py"
[ -f "$T" ] || { echo "could not run: no tools/accounts.py"; exit 2; }
command -v python3 > /dev/null || { echo "could not run: no python3"; exit 2; }
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
export AEVIFEX_ACCOUNTS="$TMP/reg"
mkdir -p "$TMP/reg" "$TMP/first" "$TMP/second" "$TMP/tool"
echo login > "$TMP/first/.credentials.json"; echo login > "$TMP/tool/auth.json"
cat > "$TMP/reg/accounts.json" <<EOF
{"providers": {
   "claude": {"profiles": {"first": {"label": "the first", "dir": "$TMP/first"},
                           "second": {"label": "the second", "dir": "$TMP/second"}}},
   "codex": {"profiles": {"only": {"dir": "$TMP/tool"}}},
   "plain": {"profiles": {"one": {"dir": "$TMP/first"}}}},
 "uses": {"runs": {"providers": ["claude"], "default": {"provider": "claude", "profile": "first"}},
          "studio": {"providers": ["claude", "codex", "plain"], "default": {"provider": "codex", "profile": "only"}}}}
EOF
n=0
fail() { echo "$1"; [ ! -f "$TMP/out" ] || sed 's/^/      /' "$TMP/out" | tail -n 4; exit 1; }
expect() {  # expect <label> <exit> <text its output must hold, or -> <arguments...>
  local label="$1" want="$2" text="$3" got; shift 3
  python3 "$T" "$@" > "$TMP/out" 2>&1; got=$?
  [ "$got" -eq "$want" ] || fail "$label: exit $got, not $want"
  [ "$text" = - ] || grep -qF -- "$text" "$TMP/out" || fail "$label: its output does not say «$text»"
  n=$((n + 1))
}

expect "1 · the default" 0 "export CLAUDE_CONFIG_DIR=$TMP/first" env runs
expect "1 · another provider's variable" 0 "export CODEX_HOME=$TMP/tool" env studio
expect "2 · a profile without a login" 1 "has no login" env runs --profile second
expect "2 · its sign-in named" 1 "claude auth login" env runs --profile second
expect "2 · the sign-in's command" 0 "CLAUDE_CONFIG_DIR=$TMP/second claude auth login" signin claude second
expect "3 · a choice it cannot drive" 1 "does not drive" choose runs codex only
expect "3 · a profile that does not exist" 1 "has no profile" choose runs claude nosuch
expect "3 · a provider with no variable" 1 "cannot be launched" choose studio plain one
[ ! -e "$TMP/reg/chosen.json" ] || fail "3 · a refused choice wrote a file"
expect "4 · a choice without a login, written" 0 "now launches with claude/second" choose runs claude second
expect "4 · and its launch refused" 1 "has no login" env runs
expect "4 · the other use keeps its default" 0 "codex/only" show studio
expect "4 · a choice back" 0 "claude/first" choose runs claude first
expect "4 · and bound" 0 "$TMP/first" dir runs
expect "5 · the page's view" 0 '"login": "no-login"' list --json
! grep -qF "$TMP" "$TMP/out" || fail "5 · the page's view names a folder"
grep -qF '"launchable": false' "$TMP/out" || fail "5 · the provider with no variable is not marked"
n=$((n + 1))
echo '{"providers": {"claude": {"profiles": {"x": {}}}}}' > "$TMP/reg/accounts.json"
expect "6 · a profile without its folder" 1 "needs a short name and its folder" list
rm "$TMP/reg/accounts.json"
expect "6 · no registry" 1 "no registry of accounts" list
expect "6 · an unknown command" 2 "unknown command" nosuch
echo "$n/$n · a use binds its default until chosen, never a profile it cannot drive or one without a login; the page's view names no folder; a missing registry is said"
