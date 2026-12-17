#!/usr/bin/env bash
# The planted faults of the autonomous runs' launcher (`tools/run.sh`, the rebuild's step 5.6c):
# in a scratch workspace, a method with a vault and a code repository nested in it, each a
# repository of its own, start refuses when the memory does not fit, when the plan's row on the
# router does not declare it autonomous, in his file or in the commit, and when a worktree or a
# branch of that run exists; off a terminal, and without his y, it makes nothing; and a start
# that fails half way leaves nothing behind. The controls: a declared plan starts, with its
# three worktrees on `run/<plan>` and a stand-in for Claude Code that records how it was
# called; it resumes; and end shows first, then tags, removes and deletes, on the remote too.
# With --unit, two units of one plan run side by side, each refused only over its own worktree or
# branch, told its sheet and pointer, seen by status from its own pointer and stream, and ended
# alone under its own tag, while the declaration stays the plan's one row, whose Mode names the unit.
# It never touches the workspace it lives in, and starts no model.
#
#   bash tools/tests/test_run.sh
#
# Exit 0 every case behaved · 1 a case did not · 2 could not run.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
[ -f "$ROOT/tools/run.sh" ] || { echo "could not run: no tools/run.sh"; exit 2; }
command -v python3 > /dev/null || { echo "could not run: no python3 for the terminal the cases type on"; exit 2; }
[ -r /proc/meminfo ] || { echo "could not run: no /proc/meminfo, where run.sh reads the free memory"; exit 2; }
TMP="$(mktemp -d)"; trap 'chmod -R u+w "$TMP" 2>/dev/null; rm -rf "$TMP"' EXIT
WS="$TMP/ws"; V="$WS/NEXUS"; C="$WS/widget"
n=0
fail() { echo "$1"; [ ! -f "$TMP/out" ] || tail -n 6 "$TMP/out" | sed 's/^/      /'; exit 1; }
repo() {  # repo <folder>: a repository with a first commit of what is in it
  git -C "$1" init -q -b main && git -C "$1" config user.email t@example.invalid \
    && git -C "$1" config user.name t && git -C "$1" config commit.gpgsign false \
    && git -C "$1" add -A && git -C "$1" commit -qm first
}

# The method: default-deny, as Aevifex is, so the vault and the code inside it are ignored.
mkdir -p "$WS/tools" "$WS/.claude/hooks" "$V" "$C" "$TMP/bin"
cp "$ROOT/tools/run.sh" "$ROOT/tools/accounts.py" "$WS/tools/" || exit 2
printf '/*\n!/.gitignore\n!/tools\n!/tools/**\n!/.claude\n!/.claude/**\n' > "$WS/.gitignore"
echo '{}' > "$WS/.claude/settings.json"; echo '# a stand-in' > "$WS/.claude/hooks/guard.py"
cat > "$V/PINNED.md" <<'EOF'
# PINNED — the router

**Names.** Projects: Garnet.

| Work | Project | Mode | Plan | Pointer |
|---|---|---|---|---|
| The first | Garnet | autonomous since 2026-01-01, as declared | `alpha.md` | `alpha/now.md` |
| The second | Garnet | normal | `beta.md`, its export | `beta/now.md` |
| The third | Garnet | autonomous, paused | `gamma.md` | `gamma/now.md` |
| The fourth | Garnet | Autonomous since 2026-01-02 | `delta.md` | `delta/now.md` |
EOF
echo plan > "$V/alpha.md"; echo code > "$C/main.txt"
mkdir -p "$V/office/alpha"
printf '# Where we are\n\n*Rewritten on 2026-01-01 10:00 UTC by the run.*\n\n- **Big picture.** Two steps of five are done.\n- **Waiting on the owner.** Nothing.\n- **Next.** Step 3, the third thing.\n' > "$V/office/alpha/now.md"
repo "$WS" && repo "$V" && repo "$C" || { echo "could not run: git init"; exit 2; }
git init -q --bare "$TMP/widget.git" && git -C "$C" remote add origin "$TMP/widget.git" \
  && git -C "$C" push -q origin main || { echo "could not run: the scratch remote"; exit 2; }

# The stand-in for Claude Code: it records where and how it was started.
export STUB_LOG="$TMP/stub.log" AEVIFEX_RUN_CLAUDE="$TMP/bin/claude-stand-in"
cat > "$AEVIFEX_RUN_CLAUDE" <<'EOF'
#!/usr/bin/env bash
# A slow one stays alive until the test lets it go, never for a fixed time: under load, three
# seconds ran out before the test asked whether it was alive (once in five runs, 2026-11-28).
case " $* " in *" --slow "*) for _ in $(seq 1 300); do [ -e "$STUB_LOG.go" ] && break; sleep 0.1; done ;; esac
{ echo "cwd=$(pwd -P)"; echo "auto=${AEVIFEX_AUTONOMOUS:-}"; echo "config=${CLAUDE_CONFIG_DIR:-}"; printf 'arg=%s\n' "$@"; env | cut -d= -f1 | sed 's/^/env=/'; echo "--"; } >> "$STUB_LOG"
echo '{"type":"result"}'
EOF
chmod +x "$AEVIFEX_RUN_CLAUDE"
# The accounts (tools/accounts.py): an invented registry, a profile with a login and one without; the terminal's own
# CLAUDE_CONFIG_DIR unset, so that the runs' choice binds the session.
A="$TMP/accounts"; mkdir -p "$A/first" "$A/spare" && echo login > "$A/first/.credentials.json"
cat > "$A/accounts.json" <<EOF2
{"providers": {"claude": {"profiles": {"first": {"label": "the first", "dir": "$A/first"},
                                       "spare": {"label": "the spare", "dir": "$A/spare"}}}},
 "uses": {"runs": {"providers": ["claude"], "default": {"provider": "claude", "profile": "first"}}}}
EOF2
export AEVIFEX_ACCOUNTS="$A"; unset CLAUDE_CONFIG_DIR
unset AEVIFEX_VAULT; export AEVIFEX_RUN_MIN_FREE_MB=1  # the cases do not depend on this machine's memory

run() { bash "$WS/tools/run.sh" "$@"; }
on_tty() {  # on_tty <answer> <command...>: the command on a terminal of its own, its question answered
  python3 - "$@" <<'PY'
import os, pty, select, sys
answer, cmd = sys.argv[1], sys.argv[2:]
pid, fd = pty.fork()
if pid == 0:
    os.execvp(cmd[0], cmd)
out, sent = b"", False
while True:
    try:
        ready, _, _ = select.select([fd], [], [], 60)
        data = os.read(fd, 4096) if ready else b""
    except OSError:
        break
    if not data:
        break
    out += data
    if not sent and b"[y/N]" in out:
        os.write(fd, (answer + "\n").encode())
        sent = True
_, status = os.waitpid(pid, 0)
sys.stdout.write(out.decode("utf-8", "replace").replace("\r\n", "\n"))
sys.exit(os.WEXITSTATUS(status) if os.WIFEXITED(status) else 1)
PY
}
expect() {  # expect <label> <exit> <text its output must hold, or -> <command...>
  local label="$1" want="$2" text="$3" got; shift 3
  "$@" > "$TMP/out" 2>&1; got=$?
  [ "$got" -eq "$want" ] || fail "$label: exit $got, not $want"
  [ "$text" = - ] || grep -qF -- "$text" "$TMP/out" || fail "$label: its output does not say «$text»"
  n=$((n + 1))
}
nothing_made() {  # nothing_made <label> <plan>
  [ ! -e "$WS/.runs/$2" ] || fail "$1: .runs/$2 was made"
  for r in "$WS" "$V" "$C"; do
    ! git -C "$r" show-ref --verify --quiet "refs/heads/run/$2" || fail "$1: a branch run/$2 was made in $r"
  done
  [ ! -s "$STUB_LOG" ] || fail "$1: the session was started"
}
START=(start alpha --code widget --model m1 --effort e1)
on_tty y true > /dev/null 2>&1 || { echo "could not run: no terminal can be opened here (pty)"; exit 2; }

# ---- the refusals, each with nothing made
expect "1 · no memory" 1 "MB of memory are free" run "${START[@]}" --min-free-mb 999999999
nothing_made "1 · no memory" alpha
grep -q "refused.*alpha.*memory" "$WS/.runs/runs.log" || fail "1 · the memory's refusal was not logged"

expect "2 · a plan in the normal mode" 1 'its mode is "normal"' run start beta --model m --effort e
expect "2 · a plan with no row" 1 "has no row for the plan" run start nosuch --model m --effort e
expect "2 · a declared plan that is paused" 1 '"autonomous, paused"' run start gamma --model m --effort e
for p in beta nosuch gamma; do nothing_made "2 · not declared" "$p"; done

sed -i 's/| normal |/| autonomous since today |/' "$V/PINNED.md"
expect "3 · declared in his file, not in the commit" 1 "as committed on main" run start beta --model m --effort e
nothing_made "3 · declared, not committed" beta
git -C "$V" checkout -q -- PINNED.md
sed -i 's/| autonomous since 2026-01-01, as declared |/| normal |/' "$V/PINNED.md"
expect "3 · withdrawn in his file, still in the commit" 1 "in his folder" run "${START[@]}"
git -C "$V" checkout -q -- PINNED.md

mkdir -p "$WS/.runs/alpha"
expect "4 · a worktree that exists" 1 "exists already" run "${START[@]}"
rmdir "$WS/.runs/alpha"
git -C "$C" branch run/alpha
expect "4 · a branch of the run that exists" 1 "already has a branch run/alpha" run "${START[@]}"
git -C "$C" branch -q -D run/alpha
nothing_made "4 · it exists" alpha

echo '# changed, not committed' >> "$WS/tools/run.sh"
expect "4 · a launcher that is not as committed" 1 "is not as committed" run "${START[@]}"
git -C "$WS" checkout -q -- tools/run.sh
echo 'a step added, not committed' >> "$V/alpha.md"
expect "4 · a plan that is not as committed" 1 "would work the older plan" run "${START[@]}"
git -C "$V" checkout -q -- alpha.md
mkdir "$V/alpha" && echo paper > "$V/alpha/launch.md"
expect "4 · a plan's paper that is not committed at all" 1 "would work the older plan" run "${START[@]}"
rm -r "$V/alpha"
nothing_made "4 · not as committed" alpha

expect "5 · no model or effort" 2 "name the model and the effort" run start alpha --code widget
expect "5 · a code folder that is no repository" 2 "is not a repository's main folder" run start alpha --code tools --model m --effort e
expect "5 · off a terminal" 2 "runs on a terminal" run "${START[@]}"
expect "5 · on a terminal, without his y" 1 "not started" on_tty n bash "$WS/tools/run.sh" "${START[@]}"
nothing_made "5 · without his word" alpha
expect "5 · a dry run, off a terminal" 0 "nothing changed" run "${START[@]}" --dry-run
nothing_made "5 · a dry run" alpha

if [ "$(id -u)" -ne 0 ]; then  # a start that fails at the second worktree leaves nothing behind
  mkdir "$V/.git/worktrees" && chmod a-w "$V/.git/worktrees"
  expect "6 · a start that fails half way" 2 "what this start had made is removed" on_tty y bash "$WS/tools/run.sh" "${START[@]}" --wait
  chmod u+w "$V/.git/worktrees"
  nothing_made "6 · a start that fails half way" alpha
fi

# ---- the control: a declared plan starts
export WIDGET_API_KEY=planted ANTHROPIC_API_KEY=planted HOST_TOKEN=planted A_SECRET_OF_HIS=planted KEPT_SETTING=kept
expect "7 · a declared plan starts" 0 "exit code 0" on_tty y bash "$WS/tools/run.sh" "${START[@]}" --wait -- --more
grep -q "withheld from the run" "$TMP/out" && grep -q "WIDGET_API_KEY" "$TMP/out" || fail "7 · start did not say which keys it withheld"
for k in WIDGET_API_KEY ANTHROPIC_API_KEY HOST_TOKEN A_SECRET_OF_HIS; do
  ! grep -qxF "env=$k" "$STUB_LOG" || fail "7 · the session inherited $k from the terminal"
done
grep -qxF "env=KEPT_SETTING" "$STUB_LOG" && grep -qxF "env=PATH" "$STUB_LOG" || fail "7 · the session lost a variable that holds no key"
! grep -q "planted" "$TMP/out" "$WS/.runs/runs.log" || fail "7 · a key's value was printed or logged"
R="$WS/.runs/alpha"
for pair in "$WS|$R" "$V|$R/NEXUS" "$C|$R/widget"; do
  main="${pair%%|*}"; wt="${pair##*|}"
  [ "$(git -C "$wt" symbolic-ref --short HEAD 2>/dev/null)" = run/alpha ] || fail "7 · $wt is not on run/alpha"
  [ "$(git -C "$wt" rev-parse HEAD)" = "$(git -C "$main" rev-parse main)" ] || fail "7 · $wt was not cut from main's commit"
  [ "$(git -C "$main" symbolic-ref --short HEAD)" = main ] || fail "7 · $main left its branch"
  [ "$(git -C "$wt" worktree list --porcelain | sed -n '1s/^worktree //p')" = "$main" ] || fail "7 · $wt is not a worktree of $main"
done
for want in "cwd=$(cd "$R" && pwd -P)" "auto=1" "arg=-p" "arg=auto" "arg=none" "arg=m1" "arg=e1" "arg=--more" \
            "arg=--permission-mode" "arg=--permission-prompts"; do
  grep -qxF -- "$want" "$STUB_LOG" || fail "7 · the session was not started with $want"
done
grep -q "the vault in ./NEXUS and the code in ./widget" "$STUB_LOG" || fail "7 · the prompt does not place the vault and the code"
grep -q '"type":"result"' "$R.out.jsonl" || fail "7 · the session's stream was not kept"
grep -q "start.alpha.*model m1, effort e1" "$WS/.runs/runs.log" || fail "7 · the start was not logged"
grep -qxF "config=$A/first" "$STUB_LOG" || fail "7 · the session was not bound to the runs' default profile"
grep -q "start.alpha.account claude/first, the runs' choice ($A/first)" "$WS/.runs/runs.log" || fail "7 · the start's log does not name its account"
n=$((n + 1))

[ ! -e "$R.pid" ] || fail "7 · a session that ended left its process id behind"
expect "8 · a run started twice" 1 "exists already" run "${START[@]}"
expect "8 · status of a run that ended" 0 "alpha is not running" run status alpha
grep -q "its session ended: error None" "$TMP/out" && grep -q "the method: 0 commit(s)" "$TMP/out" && grep -q "widget: 0 commit(s)" "$TMP/out" \
  || fail "8 · status did not read the stream's end or the commits"
grep -q "Next. Step 3, the third thing." "$TMP/out" && grep -q "Two steps of five are done" "$TMP/out" && ! grep -q "Waiting on the owner" "$TMP/out" \
  || fail "8 · status did not say where the run is, from its pointer"
expect "8 · status of no run" 2 "no run named delta" run status delta
expect "8 · started from the run's own worktree" 2 "never from a worktree" bash "$R/tools/run.sh" start delta --model m --effort e

: > "$STUB_LOG"
expect "9 · it resumes" 0 "exit code 0" on_tty y bash "$WS/tools/run.sh" resume alpha --model m2 --effort e2 --wait
grep -q "This is a resumed run" "$STUB_LOG" && grep -qxF "arg=m2" "$STUB_LOG" && grep -q "the code in ./widget" "$STUB_LOG" \
  || fail "9 · the resumed session was not told so, or lost its model or its code"
expect "9 · a run that was never started" 1 "no run named delta to resume" run resume delta --model m --effort e
expect "9 · resumed off a terminal" 2 "runs on a terminal" run resume alpha --model m --effort e

# ---- the end
echo work >> "$R/tools/run.sh"; git -C "$R" commit -qam "the run's work"
echo work >> "$R/NEXUS/alpha.md"
echo work >> "$R/widget/main.txt"; git -C "$R/widget" commit -qam "the run's work"; git -C "$R/widget" push -q origin run/alpha
echo scratch > "$R/left-behind.txt"
expect "10 · end with uncommitted work" 1 "uncommitted change" run end alpha
git -C "$R/NEXUS" commit -qam "the run's work"
tips=(); for wt in "$R" "$R/NEXUS" "$R/widget"; do tips+=("$(git -C "$wt" rev-parse HEAD)"); done
expect "10 · end shows first" 0 "nothing changed" run end alpha
grep -q "left-behind.txt" "$TMP/out" || fail "10 · end did not name the ignored file that goes with the worktree"
grep -q "on origin: push the tag, delete the branch" "$TMP/out" || fail "10 · end did not see the pushed branch"
grep -q "tag box/run/alpha · remove" "$TMP/out" || fail "10 · end did not name its tag once"
[ -d "$R/widget" ] && ! git -C "$WS" rev-parse -q --verify refs/tags/box/run/alpha > /dev/null || fail "10 · a dry end changed something"
expect "10 · end --apply off a terminal" 2 "runs on a terminal" run end alpha --apply
expect "10 · end --apply without his y" 1 "left as it was" on_tty n bash "$WS/tools/run.sh" end alpha --apply
[ -d "$R/widget" ] || fail "10 · end removed a worktree without his y"
expect "10 · end --apply" 0 "ended" on_tty y bash "$WS/tools/run.sh" end alpha --apply
i=0
for main in "$WS" "$V" "$C"; do
  [ "$(git -C "$main" rev-parse -q --verify 'refs/tags/box/run/alpha^{commit}')" = "${tips[i]}" ] || fail "10 · $main has no tag box/run/alpha at the run's last commit"
  ! git -C "$main" show-ref --verify --quiet refs/heads/run/alpha || fail "10 · $main still has the branch run/alpha"
  [ "$(git -C "$main" worktree list | wc -l)" -eq 1 ] || fail "10 · $main still has a worktree"
  i=$((i + 1))
done
[ ! -e "$R" ] || fail "10 · the run's folder is still there"
git -C "$TMP/widget.git" rev-parse -q --verify refs/tags/box/run/alpha > /dev/null || fail "10 · the tag did not reach the remote"
! git -C "$TMP/widget.git" show-ref --verify --quiet refs/heads/run/alpha || fail "10 · the branch is still on the remote"

# ---- a second run of the same plan, detached, and its box
: > "$STUB_LOG"
expect "11 · a second run, detached" 0 "running, detached" on_tty y bash "$WS/tools/run.sh" "${START[@]}" -- --slow
expect "11 · end while the session is alive" 1 "still alive" run end alpha
expect "11 · status while it is alive" 0 "alpha is running" run status alpha
: > "$STUB_LOG.go"   # the slow session may end now
for _ in 1 2 3 4 5 6 7 8 9 10; do [ -s "$STUB_LOG" ] && break; sleep 1; done
grep -qxF "auto=1" "$STUB_LOG" || fail "11 · the detached session did not run"
! grep -qxF "env=WIDGET_API_KEY" "$STUB_LOG" || fail "11 · the detached session inherited a key from the terminal"
sleep 1
echo more >> "$WS/.runs/alpha/tools/run.sh"; git -C "$WS/.runs/alpha" commit -qam "the second run's work"
expect "11 · end shows a repository with no commit of the run" 0 "no commit of its own, so no tag" run end alpha
expect "11 · its end takes a dated tag" 0 "ended" on_tty y bash "$WS/tools/run.sh" end alpha --apply
dated="refs/tags/box/run/alpha-$(date -u +%Y-%m-%d)"
git -C "$WS" rev-parse -q --verify "$dated" > /dev/null || fail "11 · the second run's commits have no tag of their own"
[ "$(git -C "$WS" rev-parse 'refs/tags/box/run/alpha^{commit}')" = "${tips[0]}" ] || fail "11 · the first run's tag moved"
! git -C "$V" rev-parse -q --verify "$dated" > /dev/null && ! git -C "$C" rev-parse -q --verify "$dated" > /dev/null \
  || fail "11 · a repository where the run made no commit got a tag"
! git -C "$V" show-ref --verify --quiet refs/heads/run/alpha && [ ! -e "$WS/.runs/alpha" ] || fail "11 · the run with no commit was not removed"

# ---- the account: a profile without a login is refused, the terminal's own folder kept, and no registry no fallback
: > "$STUB_LOG"
expect "12 · a profile with no login" 1 "has no login" run "${START[@]}" --account spare --dry-run
expect "12 · a profile that does not exist" 1 "no profile 'nosuch'" run "${START[@]}" --account nosuch --dry-run
expect "12 · a named profile" 0 "account claude/first, named at launch" run "${START[@]}" --account first --dry-run
python3 "$WS/tools/accounts.py" choose runs claude spare > /dev/null || fail "12 · the choice was not written"
expect "12 · the runs' choice without a login" 1 "has no login" run "${START[@]}" --dry-run
expect "12 · the terminal's own folder" 0 "account the terminal's CLAUDE_CONFIG_DIR ($TMP/elsewhere)" env CLAUDE_CONFIG_DIR="$TMP/elsewhere" bash "$WS/tools/run.sh" "${START[@]}" --dry-run
expect "12 · no registry, no folder" 1 "no account to run on" env AEVIFEX_ACCOUNTS="$TMP/none" bash "$WS/tools/run.sh" "${START[@]}" --dry-run
nothing_made "12 · the account's dry runs" alpha
rm "$A/chosen.json"

# ---- units: one plan, several runs at once, each under its own names (--unit)
day="$(date -u +%Y-%m-%d)"
unit_made() {  # unit_made <label> <name>: nothing of the unit's run exists
  [ ! -e "$WS/.runs/$2" ] || fail "$1: .runs/$2 was made"
  for r in "$WS" "$V" "$C"; do
    ! git -C "$r" show-ref --verify --quiet "refs/heads/run/$2" || fail "$1: a branch run/$2 was made in $r"
  done
}
expect "13 · a unit the row does not name" 1 'declares `alpha.md` but not its unit B2a' run "${START[@]}" --unit b2a --dry-run
grep -qF "adds «B2a» to that cell" "$TMP/out" || fail "13 · the refusal does not say what to add"
sed -i 's/| autonomous since 2026-01-01, as declared |/| autonomous since 2026-01-01, as declared, its units B2ab, B5t and B6a |/' "$V/PINNED.md"
git -C "$V" commit -qam "the router names B2ab"
expect "13 · a unit named only as part of another word" 1 "but not its unit B2a" run "${START[@]}" --unit b2a --dry-run
sed -i 's/its units B2ab, B5t and B6a/its units B2a, B5t and B6a/' "$V/PINNED.md"
expect "13 · a unit named in his file, not in the commit" 1 "as committed on main declares" run "${START[@]}" --unit b2a --dry-run
git -C "$V" commit -qam "the router names the units"
expect "13 · a unit's name that starts with a digit" 2 "a unit's name is a letter" run "${START[@]}" --unit 2a --dry-run
expect "13 · a unit's name with a hyphen" 2 "a unit's name is a letter" run "${START[@]}" --unit b-2 --dry-run
expect "13 · a unit with no sheet" 1 "the unit B2a's sheet, alpha/batches/B2a.md, is not in the vault's commit" run "${START[@]}" --unit b2a --dry-run
mkdir -p "$V/office/alpha/batches" "$V/office/alpha/units/B2a" "$V/office/alpha/units/B5t"
echo sheet > "$V/office/alpha/batches/B2a.md"
expect "13 · a unit's sheet that is not committed" 1 "would work the older plan" run "${START[@]}" --unit b2a --dry-run
git -C "$V" add -A && git -C "$V" commit -qm "B2a's sheet"
expect "13 · a unit with a sheet and no pointer" 1 "the unit B2a's pointer, alpha/units/B2a/now.md, is not in the vault's commit" run "${START[@]}" --unit b2a --dry-run
echo pointer > "$V/office/alpha/units/B2a/now.md"; git -C "$V" add -A
expect "13 · a unit's pointer staged, not committed" 1 "would work the older plan" run "${START[@]}" --unit b2a --dry-run
git -C "$V" reset -q; rm "$V/office/alpha/units/B2a/now.md"
unit_made "13 · a unit without its papers" alpha-b2a
printf '# Where B2a is\n\n*Rewritten on 2026-01-02 09:00 UTC by the unit B2a.*\n\n- **Big picture.** One item of three.\n- **Next.** Item 2 of the unit.\n' > "$V/office/alpha/units/B2a/now.md"
printf '# Where B5t is\n\n- **Next.** The unit B5t starts.\n' > "$V/office/alpha/units/B5t/now.md"
echo sheet > "$V/office/alpha/batches/B5t.md"
mkdir -p "$V/office/alpha/units/B6a" && echo sheet > "$V/office/alpha/batches/B6a.md" && echo pointer > "$V/office/alpha/units/B6a/now.md"
git -C "$V" add -A && git -C "$V" commit -qm "the units' sheets and pointers"
mkdir -p "$V/zz" && for i in $(seq 1 6000); do : > "$V/zz/f$i"; done
git -C "$V" add -A && git -C "$V" commit -qm "a large tree after the sheets, as the real vault's"
expect "13 · a unit's dry start finds its papers" 0 "alpha/batches/B2a.md is in the vault's commit" run "${START[@]}" --unit B2A --dry-run
grep -qF ".runs/alpha-b2a on run/alpha-b2a" "$TMP/out" && grep -qF "alpha/units/B2a/now.md is in the vault's commit" "$TMP/out" \
  || fail "13 · a unit's dry start does not name its own worktree, branch and pointer"
unit_made "13 · the units' dry starts" alpha-b2a
sed -i 's/| autonomous since 2026-01-01, as declared, its units B2a, B5t and B6a |/| normal |/' "$V/PINNED.md"
expect "13 · a unit of a plan withdrawn in his file" 1 'does not declare `alpha.md` autonomous' run "${START[@]}" --unit b2a --dry-run
git -C "$V" checkout -q -- PINNED.md

: > "$STUB_LOG"
expect "13 · a unit starts" 0 "exit code 0" on_tty y bash "$WS/tools/run.sh" "${START[@]}" --unit b2a --wait
U="$WS/.runs/alpha-b2a"
for pair in "$WS|$U" "$V|$U/NEXUS" "$C|$U/widget"; do
  main="${pair%%|*}"; wt="${pair##*|}"
  [ "$(git -C "$wt" symbolic-ref --short HEAD 2>/dev/null)" = run/alpha-b2a ] || fail "13 · $wt is not on run/alpha-b2a"
  [ "$(git -C "$wt" worktree list --porcelain | sed -n '1s/^worktree //p')" = "$main" ] || fail "13 · $wt is not a worktree of $main"
done
grep -qxF "cwd=$(cd "$U" && pwd -P)" "$STUB_LOG" || fail "13 · the unit's session did not start in its worktree"
grep -qF 'You build the unit B2a of this plan: your sheet is `alpha/batches/B2a.md`, your pointer `alpha/units/B2a/now.md`; the plan'"'"'s own pointer is the thread'"'"'s, read it and never write it.' "$STUB_LOG" \
  || fail "13 · the unit's prompt does not name its unit, its sheet and its pointer"
grep -q "each a worktree on the branch run/alpha-b2a" "$STUB_LOG" || fail "13 · the unit's prompt names the plan's branch"
grep -q '"type":"result"' "$U.out.jsonl" && [ ! -e "$U.pid" ] || fail "13 · the unit's stream was not its own, or its process id stayed"
grep -qP "\tstart\talpha-b2a\t" "$WS/.runs/runs.log" || fail "13 · the unit's start was not logged under its name"
n=$((n + 1))

expect "13 · the same unit started twice" 1 ".runs/alpha-b2a exists already" run "${START[@]}" --unit b2a
git -C "$C" branch run/alpha-b6a
expect "13 · a unit whose branch exists" 1 "already has a branch run/alpha-b6a" run "${START[@]}" --unit b6a
git -C "$C" branch -q -D run/alpha-b6a
unit_made "13 · a unit refused" alpha-b6a
expect "13 · the plan's own run beside a unit's" 0 ".runs/alpha on run/alpha" run "${START[@]}" --dry-run
: > "$STUB_LOG"
expect "13 · a second unit beside the first" 0 "exit code 0" on_tty y bash "$WS/tools/run.sh" "${START[@]}" --unit B5t --wait
grep -q "You build the unit B5t" "$STUB_LOG" && [ -d "$WS/.runs/alpha-b5t/widget" ] && [ -d "$U/widget" ] || fail "13 · the second unit did not start beside the first"
: > "$STUB_LOG"
expect "13 · a unit resumes" 0 "exit code 0" on_tty y bash "$WS/tools/run.sh" resume alpha --unit b5t --model m3 --effort e3 --wait
grep -q "This is a resumed run" "$STUB_LOG" && grep -q "You build the unit B5t" "$STUB_LOG" && grep -q "the code in ./widget" "$STUB_LOG" \
  && grep -qxF "cwd=$(cd "$WS/.runs/alpha-b5t" && pwd -P)" "$STUB_LOG" || fail "13 · the resumed unit lost its unit, its code or its worktree"

expect "13 · a unit the row does not name, resumed" 1 "but not its unit B2x" run resume alpha --unit b2x --model m --effort e --dry-run
expect "13 · a unit's status" 0 "alpha-b2a is not running" run status alpha --unit b2a
grep -q "Next. Item 2 of the unit." "$TMP/out" && grep -q "One item of three" "$TMP/out" && ! grep -q "Step 3, the third thing" "$TMP/out" \
  || fail "13 · a unit's status did not read the unit's pointer"
grep -q "commits on run/alpha-b2a" "$TMP/out" || fail "13 · a unit's status did not count its own branch"
printf '%s\n' '{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"echo the unit b5t was here"}}]}}' > "$WS/.runs/alpha-b5t.out.jsonl"
expect "13 · the other unit's status reads its own stream" 0 "echo the unit b5t was here" run status alpha --unit b5t
grep -q "Next. The unit B5t starts." "$TMP/out" || fail "13 · the second unit's status did not read its pointer"
expect "13 · the status of a unit never started" 2 "no run named alpha-b9z" run status alpha --unit b9z

echo work >> "$U/tools/run.sh"; git -C "$U" commit -qam "the unit's work"
utip="$(git -C "$U" rev-parse HEAD)"
expect "13 · a unit's end shows its own tag" 0 "tag box/run/alpha-b2a · remove" run end alpha --unit b2a
expect "13 · a unit ends alone" 0 "ended" on_tty y bash "$WS/tools/run.sh" end alpha --unit b2a --apply
[ "$(git -C "$WS" rev-parse -q --verify 'refs/tags/box/run/alpha-b2a^{commit}')" = "$utip" ] || fail "13 · the unit's commits are not under box/run/alpha-b2a"
[ ! -e "$U" ] && ! git -C "$WS" show-ref --verify --quiet refs/heads/run/alpha-b2a || fail "13 · the unit's worktree or branch stayed"
[ -d "$WS/.runs/alpha-b5t/widget" ] && git -C "$C" show-ref --verify --quiet refs/heads/run/alpha-b5t || fail "13 · ending one unit touched the other"
grep -qP "\tend\talpha-b2a\t" "$WS/.runs/runs.log" || fail "13 · the unit's end was not logged under its name"
: > "$STUB_LOG"
expect "13 · the unit started again" 0 "exit code 0" on_tty y bash "$WS/tools/run.sh" "${START[@]}" --unit b2a --wait
echo more >> "$U/tools/run.sh"; git -C "$U" commit -qam "the unit's second work"
expect "13 · the unit's second end takes a dated tag" 0 "ended" on_tty y bash "$WS/tools/run.sh" end alpha --unit b2a --apply
git -C "$WS" rev-parse -q --verify "refs/tags/box/run/alpha-b2a-$day" > /dev/null || fail "13 · the unit's second run has no dated tag"
[ "$(git -C "$WS" rev-parse 'refs/tags/box/run/alpha-b2a^{commit}')" = "$utip" ] || fail "13 · the unit's first tag moved"
expect "13 · a unit with no commit ends with no tag" 0 "ended" on_tty y bash "$WS/tools/run.sh" end alpha --unit b5t --apply
! git -C "$WS" rev-parse -q --verify refs/tags/box/run/alpha-b5t > /dev/null && [ ! -e "$WS/.runs/alpha-b5t" ] || fail "13 · the unit with no commit was tagged, or stayed"

# ---- a method with no guard confines nothing
git -C "$WS" rm -q .claude/hooks/guard.py && git -C "$WS" commit -qm "no guard"
: > "$STUB_LOG"
expect "14 · a worktree with no guard" 2 "has no guard" on_tty y bash "$WS/tools/run.sh" "${START[@]}" --wait
nothing_made "14 · no guard" alpha

echo "$n/$n · start refuses without memory, without the router's declaration in his file and in the commit, and over a run that exists · the account is the runs' profile, a named one or the terminal's, never one without a login · off a terminal or without his y nothing is made · a failed start leaves nothing · a declared plan starts in three worktrees on run/<plan>, resumes, and ends in a box, on the remote too · with --unit, each unit of a plan starts, resumes, says where it is and ends under its own names, run/<plan>-<unit> and box/run/<plan>-<unit>, its prompt naming its sheet and pointer, by the plan's one row, which names the unit, and only with its sheet and pointer committed"
