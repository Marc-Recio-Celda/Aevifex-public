#!/usr/bin/env bash
# Starts, resumes and ends an autonomous run on the owner's machine: a plan he declared autonomous on
# the router, worked by one Claude Code session with nobody there, in worktrees of its own (the
# house's F2a; the rebuild's step 5.6c, 2026-10-10: «todo en local es preferible. La nube solo
# cuando no cambie nada»).
#
#   tools/run.sh start  <plan> [--unit U] --model M --effort E [--account P] [--code FOLDER]... [--min-free-mb N]
#                       [--wait] [--dry-run] [-- <more arguments for claude>]
#   tools/run.sh resume <plan> [--unit U] --model M --effort E [--account P] [--min-free-mb N] [--wait] [--dry-run] [-- …]
#   tools/run.sh end    <plan> [--unit U] [--apply]
#   tools/run.sh status <plan> [--unit U]
#
# <plan> is the plan's file in the office without its `.md`, as the router's row names it. The
# model and the effort are named at every launch, from the library's cards (`dispatch`), never
# kept here, where they would go stale. --code names a project's code repository, a folder of
# this workspace, as `MAP.md` gives it; a plan that touches no code takes none.
#
# start   refuses unless the plan's row on the router says "autonomous", in his working file and
#         in the commit the run is cut from, since the run reads its own copy; unless no worktree
#         and no branch of that run exists yet; unless the launcher, the skill that governs
#         a run and the plan's own papers are as committed; and unless the memory the machine has free
#         reaches the threshold (2048 MB unless --min-free-mb or AEVIFEX_RUN_MIN_FREE_MB says
#         otherwise), which it logs either way. Then it makes the run's worktrees inside this
#         workspace, `.runs/<plan>/` for the method, with the vault and each code repository
#         inside it where they sit in his folders, each on a new branch `run/<plan>` cut from
#         the branch checked out in its main folder, and starts Claude Code there.
# resume  starts a new session in a run's worktrees, which picks the plan up from its pointer:
#         after a usage limit, a crash or a phase's end. Only the owner renews a stopped run (F2a).
# end     after his merge or squash: in each repository it tags the run's branch as
#         `box/run/<plan>`, so its commits stay, removes the worktree and deletes the branch, on
#         his machine and, where it was pushed, on the remote; where the run made no commit,
#         there is nothing to keep and no tag. It shows what it would do, and
#         does it only with --apply; it refuses while a worktree holds uncommitted work.
# status  for his curiosity, since a run says nothing until its report: whether it is running
#         and for how long, where it says it is, from the pointer every step rewrites, its
#         commits so far in each repository, and the last thing it did. It changes nothing.
#
# --unit U  one plan, several runs at once: each builds one unit of it (a batch's part, B2a), and
#         every name above that comes from the plan comes from `<plan>-<u>` instead, u the unit in
#         lower case: the worktrees `.runs/<plan>-<u>/`, the branch `run/<plan>-<u>`, the process
#         id, the stream and the tag `box/run/<plan>-<u>`. start refuses only over that unit's run;
#         status reads the unit's pointer, `<plan>/units/<U>/now.md`, and end ends that unit alone.
#         The declaration is still the plan's one row on the router, whose Mode must also name the
#         unit as a word, in its sheet's form (B2a), in his file and in the commit. The prompt tells the session
#         its unit, its sheet `<plan>/batches/<U>.md` and its pointer, and that the plan's own
#         pointer is the thread's; <U> is the unit as the sheets name it, its first letter upper.
#         start refuses a unit whose sheet or pointer is not in the vault's commit.
#
# The account it spends: a profile of `tools/accounts.py`, the folder Claude Code's login lives in, bound by
# CLAUDE_CONFIG_DIR: --account names one; else the terminal's own CLAUDE_CONFIG_DIR, when his command sets it;
# else the profile chosen for the use `runs` (in the interface's settings, or `tools/accounts.py choose`), its default
# the main account. A profile with no login is refused, and nothing falls back to ~/.claude, the terminal's own
# (2026-11-27: a run on the secondary account was cut by its limit). Every start names the account in its log.
#
# The session it starts: `claude -p --permission-mode auto --permission-prompts none`, with
# AEVIFEX_AUTONOMOUS=1, which the guard reads as his declaration in a linked worktree and
# nowhere else. Nobody answers it: what would ask him is denied, and the run goes on (Claude
# Code's documentation, "Run Claude Code programmatically"; the report of 2026-10-10 in the
# vault's inbox). The variables of his terminal whose names are a key's, a token's or a secret's
# are withheld from it, and named: the first real run inherited one, and the code it was trying
# called a live service with it. It runs detached unless --wait; its stream is kept beside its worktree, as
# `.runs/<plan>.out.jsonl`, and every start, refusal and end is a line of `.runs/runs.log`.
#
# start, resume and end --apply are the owner's hand: they set the declaration, make worktrees and
# branches, tag and delete, which the guard would ask him about one by one and cannot see
# inside a script. So they run only on a terminal, after his `y`; an agent shows him the
# command. --dry-run, end without --apply, and status change nothing and run anywhere.
#
# The vault is ./NEXUS unless AEVIFEX_VAULT names another; the command that starts Claude Code
# is `claude` unless AEVIFEX_RUN_CLAUDE names another, the tests' stand-in.
#
# Exit 0 done, or shown · 1 refused: the message says why · 2 could not run, which is NOT a pass.
# Its planted faults: `bash tools/tests/test_run.sh`.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VAULT="${AEVIFEX_VAULT:-$ROOT/NEXUS}"
CLAUDE="${AEVIFEX_RUN_CLAUDE:-claude}"
MIN_FREE="${AEVIFEX_RUN_MIN_FREE_MB:-2048}"
RUNS="$ROOT/.runs"

refuse() { echo "  refused: $1" >&2; exit 1; }
cannot() { echo "  could not run: $1" >&2; exit 2; }
log() {  # log <action> <detail>
  mkdir -p "$RUNS" || cannot "no folder for the runs at $RUNS"
  printf '%s\t%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" "$NAME" "$2" >> "$RUNS/runs.log"
}
confirm() {  # his word, typed on his terminal
  local a=""
  printf '  %s [y/N] ' "$1"
  read -r a || true
  case "$a" in y|Y|yes|s|S|si|sí) return 0 ;; *) return 1 ;; esac
}
on_terminal() {
  [ -t 0 ] && [ -t 1 ] || cannot "$1 is the owner's hand: it runs on a terminal, after his y. Show him the command (--dry-run shows what it would do)"
}
branch_of() { git -C "$1" symbolic-ref --quiet --short HEAD 2>/dev/null; }
is_main_tree() {  # a repository's main working tree, not a linked worktree nor a subfolder
  local top gd common
  top="$(git -C "$1" rev-parse --show-toplevel 2>/dev/null)" || return 1
  [ "$(cd "$top" && pwd -P)" = "$(cd "$1" && pwd -P)" ] || return 1
  gd="$(git -C "$1" rev-parse --absolute-git-dir 2>/dev/null)" || return 1
  common="$(cd "$1" && cd "$(git rev-parse --git-common-dir 2>/dev/null)" 2>/dev/null && pwd -P)" || return 1
  [ "$(cd "$gd" && pwd -P)" = "$common" ]
}
free_mb() { awk '/^MemAvailable:/ { printf "%d", $2 / 1024; f = 1 } END { exit !f }' /proc/meminfo 2>/dev/null; }
running() {  # the run's session, if one is alive
  local pid
  [ -f "$PIDF" ] || return 1
  pid="$(cat "$PIDF" 2>/dev/null)"
  case "$pid" in ''|*[!0-9]*) return 1 ;; esac
  kill -0 "$pid" 2>/dev/null && echo "$pid"
}
row_cell() {  # row_cell <plan> <column> < the router: that cell of the plan's row. 3 no table · 4 no row
  awk -F'|' -v want="\`$1.md\`" -v col="$2" '
    function trim(s) { gsub(/^[ \t]+|[ \t]+$/, "", s); return s }
    /^\|/ {
      if (!m) {
        for (i = 2; i <= NF; i++) { c = trim($i); if (c == col) m = i; if (c == "Plan") p = i }
        if (!(m && p)) { m = 0; p = 0 }
        next
      }
      if (index(trim($p), want) == 1) { print trim($m); found = 1; exit }
    }
    END { if (!m) exit 3; if (!found) exit 4 }'
}
row_mode() { row_cell "$1" Mode; }
declared() {  # declared <where, for the message> < the router: refuses unless the row says autonomous
  local mode code
  mode="$(row_mode "$PLAN")"; code=$?
  [ "$code" -ne 3 ] || cannot "the router $1 has no table with the columns Mode and Plan"
  [ "$code" -ne 4 ] || refuse "the router $1 has no row for the plan \`$PLAN.md\`: a run starts only where the owner declared it"
  case "$(printf '%s' "$mode" | tr '[:upper:]' '[:lower:]')" in
    *paused*|*stopped*) refuse "the router $1 says the plan is \"$mode\"" ;;
    autonomous*) ;;
    *) refuse "the router $1 does not declare \`$PLAN.md\` autonomous: its mode is \"$mode\". The owner writes the row; a request is not a declaration" ;;
  esac
  # A unit runs only where the plan's row names it, as its sheet does (B2a), as a word of the Mode.
  [ -z "$UNIT" ] || printf '%s' "$mode" | grep -qE "(^|[^A-Za-z0-9])$UNIT([^A-Za-z0-9]|\$)" \
    || refuse "the router $1 declares \`$PLAN.md\` but not its unit $UNIT: its row's Mode is \"$mode\". The owner adds «$UNIT» to that cell to declare it; a request is not a declaration"
}
check_declaration() {
  local base
  [ -f "$VAULT/PINNED.md" ] || cannot "no router at $VAULT/PINNED.md"
  declared "in his folder" < "$VAULT/PINNED.md"
  base="$(branch_of "$VAULT")" || cannot "no branch is checked out in $VAULT"
  git -C "$VAULT" cat-file -e "$base:PINNED.md" 2>/dev/null \
    || refuse "the router is not committed on $base: the run is cut from the commit, and would start without it"
  declared "as committed on $base" < <(git -C "$VAULT" show "$base:PINNED.md")
}
check_guard() {  # F2a: a run leaves the cloud only where the guard confines it
  [ -f "$RUN/.claude/settings.json" ] && [ -f "$RUN/.claude/hooks/guard.py" ]
}
check_memory() {
  local free
  free="$(free_mb)" || cannot "cannot read the free memory (/proc/meminfo has no MemAvailable)"
  if [ "$free" -lt "$MIN_FREE" ]; then
    [ "$DRY" -eq 1 ] || log "refused" "memory: $free MB free, under the $MIN_FREE MB a run needs"
    refuse "$free MB of memory are free, under the $MIN_FREE MB a run needs (--min-free-mb, or close something)"
  fi
  FREE="$free"
}
bind_account() {  # the run's login: see the header; sets ACCT to what the log names
  local got
  if [ -n "$ACCOUNT" ] || [ -z "${CLAUDE_CONFIG_DIR:-}" ]; then
    command -v python3 > /dev/null 2>&1 || cannot "no python3 to read the accounts with (tools/accounts.py)"
    got="$(python3 "$ROOT/tools/accounts.py" show runs ${ACCOUNT:+--profile "$ACCOUNT"})" \
      || refuse "no account to run on: tools/accounts.py's words are above; name one with --account, or set CLAUDE_CONFIG_DIR"
    IFS=$'\t' read -r ACCT _ got <<< "$got"
    [ -n "$got" ] || cannot "tools/accounts.py named no folder for the runs"
    export CLAUDE_CONFIG_DIR="$got"
    ACCT="$ACCT, $([ -n "$ACCOUNT" ] && echo "named at launch" || echo "the runs' choice")"
  else
    ACCT="the terminal's CLAUDE_CONFIG_DIR"
  fi
  ACCT="$ACCT ($CLAUDE_CONFIG_DIR)"
}
prompt_for() {  # prompt_for start|resume
  local code="" c
  for c in ${CODE[@]+"${CODE[@]}"}; do code="$code, ./$c"; done
  [ -z "$code" ] || code=" and the code in${code#,}"
  printf '%s' "You are running the autonomous plan \`$PLAN\` on the owner's machine, with nobody at the keyboard: nothing you ask is answered, and what needs his word is denied, so never wait for either. This session starts in the run's own worktree of Aevifex, with the vault in ./$VNAME$code, each a worktree on the branch $BRANCH, cut from his branch; his own folders and branches are never yours to write. Read skills/autonomous-run/SKILL.md first, which governs this run; then $VNAME/PINNED.md, whose row declares it, and the plan and the pointer that row names, with the plan's launch paper if it has one."
  [ -z "$UNIT" ] || printf '%s' " You build the unit $UNIT of this plan: your sheet is \`$PLAN/batches/$UNIT.md\`, your pointer \`$PLAN/units/$UNIT/now.md\`; the plan's own pointer is the thread's, read it and never write it."
  [ "$1" = start ] || printf '%s' " This is a resumed run: an earlier session worked in these worktrees, so pick the plan up from its pointer and its record, and check both against what you see before you go on."
}
launch() {  # launch start|resume
  local sid prompt code pid
  local -a cmd
  prompt="$(prompt_for "$1")"
  sid="$(cat /proc/sys/kernel/random/uuid 2>/dev/null || uuidgen 2>/dev/null || true)"
  cmd=("$CLAUDE" -p "$prompt" --model "$MODEL" --effort "$EFFORT" --permission-mode auto
       --permission-prompts none --output-format stream-json --verbose)
  [ -z "$sid" ] || cmd+=(--session-id "$sid")
  cmd+=(${EXTRA[@]+"${EXTRA[@]}"})
  # No key of the terminal that starts a run reaches it: a session inherits its environment, and
  # the code a run tries would call a live service with it, or Claude Code bill a key of its own.
  local v held=""
  local -a drop=()
  while IFS= read -r v; do drop+=(-u "$v"); held="$held $v"; done \
    < <(compgen -e | grep -iE '(API_?KEY|_KEY$|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL)' || true)
  [ -z "$held" ] || echo "  withheld from the run, by their names, the variables of this terminal that hold a key:$held"
  log "$1" "account $ACCT, model $MODEL, effort $EFFORT, $FREE MB free (needs $MIN_FREE), session ${sid:-unknown}, stream $OUT${held:+, withheld:$held}"
  if [ "$WAIT" -eq 1 ]; then
    cd "$RUN" || cannot "cannot enter $RUN"
    env ${drop[@]+"${drop[@]}"} AEVIFEX_AUTONOMOUS=1 "${cmd[@]}" >> "$OUT" 2>&1 < /dev/null &
    pid=$!; echo "$pid" > "$PIDF"
    echo "  running, as process $pid${sid:+, session $sid}: nothing more is printed here until it ends"
    echo "  to look, from another terminal: tools/run.sh status $ARGS"
    wait "$pid"; code=$?
    rm -f "$PIDF"
    log "ended" "the session's exit code was $code"
    echo "  the session ended with exit code $code; its stream is $OUT"
    return "$code"
  fi
  # A simple command in the background, so that $! is the session's own process.
  (cd "$RUN" || exit 2
   trap '' HUP
   setsid nohup env ${drop[@]+"${drop[@]}"} AEVIFEX_AUTONOMOUS=1 "${cmd[@]}" >> "$OUT" 2>&1 < /dev/null &
   echo $! > "$PIDF")
  pid="$(cat "$PIDF")"
  echo "  running, detached, as process $pid${sid:+, session $sid}"
  echo "  to look: tools/run.sh status $ARGS    ·    to stop it: kill $pid"
}
status() {
  local pid wt main base n name p pointer line
  [ -d "$RUN" ] || cannot "no run named $NAME: there is no $RUN"
  if pid="$(running)"; then echo "  $NAME is running: $(ps -o etime= -p "$pid" 2>/dev/null | tr -d ' ') so far (process $pid; to stop it: kill $pid)"
  else echo "  $NAME is not running: its session ended, or was stopped"; fi
  # Where it is, in its own words: the pointer its router's row names, which every step rewrites;
  # a unit's, its own pointer.
  if [ -n "$UNIT" ]; then p="$PLAN/units/$UNIT/now.md"
  else p="$(row_cell "$PLAN" Pointer < "$RUN/$VNAME/PINNED.md" 2>/dev/null | sed -n 's/^`\([^`]*\)`.*/\1/p')"; fi
  pointer="$([ -z "$p" ] || git -C "$RUN/$VNAME" ls-files 2>/dev/null | grep -F -- "$p" | grep -E "(^|/)$(printf '%s' "$p" | sed 's/[.[\*^$]/\\&/g')\$" | head -n 1)"
  if [ -n "$pointer" ] && [ -f "$RUN/$VNAME/$pointer" ]; then
    echo "  where it says it is ($VNAME/$pointer in its worktree):"
    grep -E '^\*Rewritten|^- \*\*(Big picture|Next)\.\*\*' "$RUN/$VNAME/$pointer" | sed 's/^- //; s/\*//g' | fold -s -w 96 | sed 's/^/    /'
  fi
  echo "  its work so far, as commits on $BRANCH:"
  while IFS= read -r wt; do
    main="$(git -C "$wt" worktree list --porcelain 2>/dev/null | sed -n '1s/^worktree //p')"
    [ -n "$main" ] || continue
    base="$(branch_of "$main")" || continue
    n="$(git -C "$main" rev-list --count "$base..$BRANCH" 2>/dev/null || echo '?')"
    name="${wt#"$RUN"}"; name="${name#/}"
    echo "    ${name:-the method}: $n commit(s), $(git -C "$wt" status --porcelain 2>/dev/null | wc -l) change(s) not yet committed"
  done < <(echo "$RUN"; find "$RUN" -mindepth 2 -maxdepth 4 -name .git -type f 2>/dev/null | sort | sed 's#/\.git$##')
  [ -s "$OUT" ] || return 0
  command -v python3 > /dev/null 2>&1 || return 0
  python3 - "$OUT" <<'PY'
import json, os, sys, time
path, seen, last = sys.argv[1], [], None
with open(path, encoding="utf-8", errors="replace") as f:
    for line in f:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if not isinstance(e, dict):
            continue
        if e.get("type") == "system" and e.get("subtype") == "init":
            seen, last = [], None  # a new session of the run: an earlier one's calls are not its own
        if e.get("type") == "result":
            last = e
        for c in (e.get("message") or {}).get("content") or [] if e.get("type") == "assistant" else []:
            if isinstance(c, dict) and c.get("type") == "tool_use":
                i = c.get("input") or {}
                what = i.get("command") or i.get("file_path") or i.get("description") or i.get("pattern") or ""
                seen.append("%s %s" % (c.get("name"), " ".join(str(what).split())[:100]))
if last:
    print("  its session ended: error %s, after %s turn(s)" % (last.get("is_error"), last.get("num_turns")))
elif seen:
    print("  the last thing it did, %d s ago: %s" % (time.time() - os.path.getmtime(path), seen[-1]))
PY
}

# ---------------------------------------------------------------- the arguments
ACTION="${1:-}"; PLAN="${2:-}"
case "$ACTION" in start|resume|end|status) ;; *) sed -n '2,13p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//' >&2; exit 2 ;; esac
shift 2 2>/dev/null || cannot "name the plan: tools/run.sh $ACTION <plan>"
case "$PLAN" in ''|-*|*[!A-Za-z0-9._-]*) cannot "a plan's name is its file in the office without .md: letters, digits, dots and hyphens" ;; esac
MODEL=""; EFFORT=""; ACCOUNT=""; ACCT=""; UNIT=""; WAIT=0; DRY=0; APPLY=0; FREE=0
CODE=(); EXTRA=()
while [ $# -gt 0 ]; do
  case "$1" in
    --model) MODEL="${2:-}"; shift 2 || cannot "--model needs a value" ;;
    --effort) EFFORT="${2:-}"; shift 2 || cannot "--effort needs a value" ;;
    --account) ACCOUNT="${2:-}"; shift 2 || cannot "--account needs a profile's name" ;;
    --unit) UNIT="${2:-}"; shift 2 || cannot "--unit needs a unit's name" ;;
    --code) CODE+=("${2:-}"); shift 2 || cannot "--code needs a folder" ;;
    --min-free-mb) MIN_FREE="${2:-}"; shift 2 || cannot "--min-free-mb needs a number" ;;
    --wait) WAIT=1; shift ;;
    --dry-run) DRY=1; shift ;;
    --apply) APPLY=1; shift ;;
    --) shift; EXTRA=("$@"); break ;;
    *) cannot "unknown argument: $1" ;;
  esac
done
case "$MIN_FREE" in ''|*[!0-9]*) cannot "the memory threshold is a number of MB, not \"$MIN_FREE\"" ;; esac
# A unit's run takes its names from `<plan>-<unit>`, the unit in lower case; the sheets name it
# with its first letter upper (B2a), which is how the prompt and its pointer's path give it.
NAME="$PLAN"; ARGS="$PLAN"
if [ -n "$UNIT" ]; then
  case "$UNIT" in [A-Za-z]*) ;; *) cannot "a unit's name is a letter, then letters and digits, as its sheet's: not \"$UNIT\"" ;; esac
  case "$UNIT" in *[!A-Za-z0-9]*) cannot "a unit's name is a letter, then letters and digits, as its sheet's: not \"$UNIT\"" ;; esac
  u="$(printf '%s' "$UNIT" | tr '[:upper:]' '[:lower:]')"
  UNIT="$(printf '%s' "${u:0:1}" | tr '[:lower:]' '[:upper:]')${u:1}"
  NAME="$PLAN-$u"; ARGS="$PLAN --unit $u"
fi
RUN="$RUNS/$NAME"; OUT="$RUNS/$NAME.out.jsonl"; PIDF="$RUNS/$NAME.pid"
BRANCH="run/$NAME"; VNAME="$(basename "$VAULT")"

[ "$ACTION" != status ] || { status; exit 0; }
[ "$ACTION" = end ] || [ "$WAIT" -eq 1 ] || command -v setsid > /dev/null 2>&1 \
  || cannot "no setsid on this machine to detach the session with: use --wait"
is_main_tree "$ROOT" || cannot "$ROOT is not the method's main folder: a run is started, resumed and ended from there, never from a worktree"
is_main_tree "$VAULT" || cannot "the vault at $VAULT is not a repository's main folder"

# ---------------------------------------------------------------- end
if [ "$ACTION" = end ]; then
  [ -d "$RUN" ] || cannot "no run named $NAME: there is no $RUN"
  pid="$(running)" && refuse "the run's session is still alive, as process $pid: stop it first"
  # The run's worktrees, the inner ones first: each folder below it whose .git is a file.
  trees=()
  while IFS= read -r g; do trees+=("$(dirname "$g")"); done \
    < <(find "$RUN" -mindepth 2 -maxdepth 4 -name .git -type f 2>/dev/null | sort -r)
  trees+=("$RUN")
  dirty=0
  for wt in "${trees[@]}"; do
    main="$(git -C "$wt" worktree list --porcelain 2>/dev/null | sed -n '1s/^worktree //p')"
    [ -n "$main" ] || cannot "$wt is not a worktree git knows"
    [ "$(branch_of "$wt")" = "$BRANCH" ] || refuse "$wt is not on $BRANCH: this is not the run it was started as"
    changed="$(git -C "$wt" status --porcelain | wc -l)"
    if [ "$changed" -gt 0 ]; then
      echo "  $wt holds $changed uncommitted change(s): removing it would lose them" >&2
      dirty=1
    fi
  done
  [ "$dirty" -eq 0 ] || refuse "commit or drop that work in the run's worktrees first"
  [ "$APPLY" -eq 0 ] || on_terminal "end --apply"
  day="$(date -u +%Y-%m-%d)"
  plan_lines=(); steps=()
  for wt in "${trees[@]}"; do
    main="$(git -C "$wt" worktree list --porcelain | sed -n '1s/^worktree //p')"
    tip="$(git -C "$wt" rev-parse HEAD)"
    base="$(branch_of "$main")" || base="(no branch)"
    ahead="$(git -C "$main" rev-list --count "$base..$BRANCH" 2>/dev/null || echo '?')"
    tag="box/$BRANCH"
    # A run that made no commit there has nothing to keep: the branch still is where it was cut.
    born="$(git -C "$main" reflog show --format=%H "$BRANCH" 2>/dev/null | tail -n 1)"
    [ -z "$born" ] || [ "$born" != "$tip" ] || tag=""
    at=""
    [ -z "$tag" ] || at="$(git -C "$main" rev-parse -q --verify "refs/tags/$tag^{commit}" 2>/dev/null || true)"
    if [ -n "$at" ] && [ "$at" != "$tip" ]; then
      tag="box/$BRANCH-$day"
      at="$(git -C "$main" rev-parse -q --verify "refs/tags/$tag^{commit}" 2>/dev/null || true)"
      [ -z "$at" ] || [ "$at" = "$tip" ] || refuse "$main already has the tags box/$BRANCH and $tag, at other commits"
    fi
    remote=no
    if git -C "$main" remote | grep -qx origin; then
      if git -C "$main" ls-remote --exit-code --heads origin "$BRANCH" > /dev/null 2>&1; then remote=yes
      elif [ $? -ne 2 ]; then remote=unknown; fi
    fi
    # What git ignores in the worktree goes with it, unseen: name it. The run's inner
    # worktrees are ignored folders of the outer one, and have their own lines.
    ignored=""
    while IFS= read -r f; do
      for t in "${trees[@]}"; do case "$t/" in "$wt/$f"*) continue 2 ;; esac; done
      ignored="$ignored $f"
    done < <(git -C "$wt" status --porcelain --ignored | sed -n 's/^!! //p')
    echo "  $main"
    echo "    $BRANCH at $(git -C "$wt" rev-parse --short HEAD), $ahead commit(s) that $base does not hold by ancestry (a squash looks like that too)"
    echo "    $([ -n "$tag" ] && echo "tag $tag" || echo "no commit of its own, so no tag") · remove $wt${ignored:+, and with it what git ignores there:$ignored} · delete $BRANCH"
    case "$remote" in
      yes) echo "    on origin: ${tag:+push the tag, }delete the branch" ;;
      unknown) echo "    origin did not answer: its copy of the branch, if any, stays; run end again to clean it" ;;
      *) echo "    never pushed: the tag stays on this machine" ;;
    esac
    steps+=("$wt|$main|$tag|$tip|$remote")
  done
  if [ "$APPLY" -eq 0 ]; then
    echo "  nothing changed: this is what end would do. Once his merge or squash is in, run it with --apply."
    exit 0
  fi
  confirm "Tag, remove and delete as listed?" || refuse "left as it was"
  for s in "${steps[@]}"; do
    IFS='|' read -r wt main tag tip remote <<< "$s"
    if [ -n "$tag" ]; then
      git -C "$main" rev-parse -q --verify "refs/tags/$tag" > /dev/null 2>&1 \
        || git -C "$main" tag "$tag" "$tip" || cannot "could not tag $tag in $main; nothing removed there"
      if [ "$remote" = yes ]; then
        git -C "$main" push -q origin "refs/tags/$tag" || cannot "could not push $tag from $main; nothing removed there"
      fi
    fi
    git -C "$main" worktree remove "$wt" || cannot "git would not remove $wt"
    git -C "$main" branch -q -D "$BRANCH" || cannot "could not delete $BRANCH in $main${tag:+ (its commits are in $tag)}"
    [ "$remote" != yes ] || git -C "$main" push -q origin --delete "$BRANCH" \
      || echo "  ! could not delete $BRANCH on origin for $main: do it by hand" >&2
    log "end" "$main: ${tag:-no tag} at $tip, worktree and branch removed$([ "$remote" = yes ] && echo ', on origin too')"
  done
  rm -f "$PIDF"
  echo "  ended: the run's commits, where it made any, are under their box/ tag; its stream stays at $OUT"
  exit 0
fi

# ---------------------------------------------------------------- start and resume
[ -n "$MODEL" ] && [ -n "$EFFORT" ] || cannot "name the model and the effort, from the library's cards (dispatch): --model M --effort E"
check_declaration
if [ "$ACTION" = resume ]; then
  [ ${#CODE[@]} -eq 0 ] || cannot "resume takes no --code: the run keeps the repositories it started with"
  [ -d "$RUN" ] || refuse "no run named $NAME to resume: there is no $RUN. Start it"
  [ "$(branch_of "$RUN")" = "$BRANCH" ] || cannot "$RUN is not a worktree on $BRANCH"
  pid="$(running)" && refuse "the run's session is still alive, as process $pid"
  while IFS= read -r g; do
    c="$(dirname "$g")"; c="${c#"$RUN"/}"
    [ "$c" = "$VNAME" ] || CODE+=("$c")
  done < <(find "$RUN" -mindepth 2 -maxdepth 4 -name .git -type f 2>/dev/null | sort)
  check_guard || cannot "$RUN has no guard (.claude/settings.json and .claude/hooks/guard.py): a run goes only where the guard confines it"
  check_memory
  command -v "$CLAUDE" > /dev/null 2>&1 || cannot "no $CLAUDE on the PATH"
  bind_account
  echo "  resume $NAME in $RUN · account $ACCT · model $MODEL, effort $EFFORT · $FREE MB free (needs $MIN_FREE)"
  if [ "$DRY" -eq 1 ]; then echo "  nothing changed: this is what resume would do."; exit 0; fi
  on_terminal resume
  confirm "Resume it, with nobody there?" || refuse "not resumed"
  launch resume
  exit $?
fi

# The repositories of the run: where each lives, and where its worktree goes.
repos=("$ROOT|$RUN" "$VAULT|$RUN/$VNAME")
for c in ${CODE[@]+"${CODE[@]}"}; do
  case "$c" in ''|/*|.*|*..*|"$VNAME"|"$VNAME"/*) cannot "--code names a folder of this workspace, not \"$c\"" ;; esac
  is_main_tree "$ROOT/$c" || cannot "$ROOT/$c is not a repository's main folder"
  repos+=("$ROOT/$c|$RUN/$c")
done
[ ! -e "$RUN" ] || refuse "$RUN exists already: that run was started. Resume it, or end it"
# A run is cut from the commit. What it runs by, and the plan it works, must be in it.
[ -z "$(git -C "$ROOT" status --porcelain -- tools/run.sh skills/autonomous-run)" ] \
  || refuse "tools/run.sh or the skill autonomous-run is not as committed in $ROOT: the run is cut from the commit, and would start by the older ones. Commit first"
stale="$(git -C "$VAULT" status --porcelain | grep -cE "(^...|/)$PLAN(\.md|/)" || true)"
[ "$stale" -eq 0 ] \
  || refuse "$stale of the plan's own papers are not as committed in $VAULT: the run is cut from the commit, and would work the older plan. Commit first"
# A unit's run is told its sheet and its pointer: both must be in the commit it is cut from.
UPAPERS=()
if [ -n "$UNIT" ]; then
  vbase="$(branch_of "$VAULT")" || cannot "no branch is checked out in $VAULT"
  for f in "$PLAN/batches/$UNIT.md" "$PLAN/units/$UNIT/now.md"; do
    # grep reads to the end (no -q): with pipefail, an early exit would make git's SIGPIPE a refusal on a large tree
    git -C "$VAULT" ls-tree -r --name-only "$vbase" | grep -E "(^|/)$(printf '%s' "$f" | sed 's/[.[\*^$]/\\&/g')\$" > /dev/null \
      || refuse "the unit $UNIT's $([ "${f##*/}" = now.md ] && echo pointer || echo sheet), $f, is not in the vault's commit on $vbase: its prompt names it, and the run is cut from the commit. Write and commit it first"
    UPAPERS+=("$f")
  done
fi
for r in "${repos[@]}"; do
  main="${r%%|*}"
  branch_of "$main" > /dev/null || cannot "no branch is checked out in $main to cut the run from"
  ! git -C "$main" show-ref --verify --quiet "refs/heads/$BRANCH" \
    || refuse "$main already has a branch $BRANCH: an earlier run was not ended"
done
check_memory
command -v "$CLAUDE" > /dev/null 2>&1 || cannot "no $CLAUDE on the PATH"
bind_account

echo "  start $NAME · account $ACCT · model $MODEL, effort $EFFORT · $FREE MB free (needs $MIN_FREE)"
for r in "${repos[@]}"; do
  main="${r%%|*}"; wt="${r##*|}"
  changed="$(git -C "$main" status --porcelain | wc -l)"
  echo "    $wt on $BRANCH, cut from $(branch_of "$main") at $(git -C "$main" rev-parse --short HEAD)$([ "$changed" -eq 0 ] || echo " · $changed uncommitted change(s) in $main stay out of the run")"
done
for f in ${UPAPERS[@]+"${UPAPERS[@]}"}; do echo "    unit $UNIT: $f is in the vault's commit"; done
if [ "$DRY" -eq 1 ]; then echo "  nothing changed: this is what start would do."; exit 0; fi
on_terminal start
confirm "Start it, with nobody there?" || refuse "not started"

made=()
undo() {  # a start that fails half way leaves nothing behind
  local i main wt
  for ((i = ${#made[@]} - 1; i >= 0; i--)); do
    main="${made[i]%%|*}"; wt="${made[i]##*|}"
    git -C "$main" worktree remove --force "$wt" > /dev/null 2>&1
    git -C "$main" branch -q -D "$BRANCH" > /dev/null 2>&1
  done
  rmdir "$RUN" 2>/dev/null
}
mkdir -p "$RUNS" || cannot "no folder for the runs at $RUNS"
for r in "${repos[@]}"; do
  main="${r%%|*}"; wt="${r##*|}"
  if ! git -C "$main" worktree add -q -b "$BRANCH" "$wt" "$(branch_of "$main")"; then
    git -C "$main" branch -q -D "$BRANCH" > /dev/null 2>&1  # git makes the branch before the worktree
    undo
    cannot "git would not make the worktree $wt; what this start had made is removed"
  fi
  made+=("$r")
done
if ! check_guard; then
  undo
  cannot "the run's worktree has no guard (.claude/settings.json and .claude/hooks/guard.py): a run goes only where the guard confines it; what this start had made is removed"
fi
launch start
