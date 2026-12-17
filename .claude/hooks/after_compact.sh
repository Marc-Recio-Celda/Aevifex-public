#!/usr/bin/env bash
# After a compaction, put the router back in the session (POINTING.md, "After a compaction"), and
# the plan's memory on its way (the project method, 2026-10-07). Claude Code adds a SessionStart
# hook's output to the conversation, and the matcher "compact" runs this one when a session resumes
# from a compaction. It says three things: the router, which the desk's Now line says to read again;
# where `before_compact.sh` copied the transcript the compaction may have rewritten, so that its
# turns reach the plan's record and the note-taker notes them before anything else; and the live
# plans whose memory is behind their record, which is how a note-taker that did not run shows.
# Wired in .claude/settings.json; a hook is a guard, changed only with the owner's yes (R9, 2026-10-02).
# Exit 0 always: a reminder never stops a session. Tests: .claude/hooks/test_guard.py.
D="${CLAUDE_PROJECT_DIR:-$(pwd)}"
in=""
[ -t 0 ] || in="$(cat)"
pinned=""
for p in "$D/NEXUS/PINNED.md" "$D/PINNED.md"; do
  if [ -f "$p" ]; then pinned="$p"; break; fi
done
if [ -z "$pinned" ]; then
  printf 'After a compaction, read NEXUS/PINNED.md first, as the desk'"'"'s Now line says. This hook could not run: it found no PINNED.md under %s.\n' "$D"
  exit 0
fi
printf 'After a compaction, the desk'"'"'s Now line: read PINNED.md first. It is %s:\n\n' "$pinned"
cat "$pinned"
read -r -d '' memory <<'PY'
import json, os, re, sys
pinned, spool, raw = sys.argv[1], sys.argv[2], sys.argv[3]
try:
    sid = json.loads(raw).get("session_id") or ""
except Exception:
    sid = ""
copy = os.path.join(spool, sid + ".jsonl")
if sid and "/" not in sid and ".." not in sid and os.path.isfile(copy):
    print(f"\nBefore this compaction, before_compact.sh copied the transcript to {copy}. If you work on a plan, "
          f"before anything else: add it to the plan's record, `python3 tools/session_record.py {copy} "
          "<the plan's folder>/sessions/<today>-claude-code.md`, then start the note-taker, the agent `note-taker`, "
          "on the plan (`planning`, «While it runs»).")
office = os.path.join(os.path.dirname(pinned), "00-09_System", "02_Office")
noted_re = re.compile(r"^\*Noted up to (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) UTC", re.M)
entry_re = re.compile(r"^## (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) UTC\b", re.M)
behind = []
for name in sorted(set(re.findall(r"`([^`/]+)\.md`", open(pinned, encoding="utf-8").read()))):
    folder = os.path.join(office, name)
    memory = os.path.join(folder, "memory.md")
    if not os.path.isfile(memory):
        continue
    noted = noted_re.findall(open(memory, encoding="utf-8", errors="replace").read())
    times, sessions = [], os.path.join(folder, "sessions")
    if os.path.isdir(sessions):
        for f in sorted(os.listdir(sessions)):
            if f.endswith(".md"):
                times += entry_re.findall(open(os.path.join(sessions, f), encoding="utf-8", errors="replace").read())
    last = max(times) if times else None
    if last and (not noted or max(noted) < last):
        behind.append(f"{name}.md, its memory noted up to {max(noted) if noted else 'nothing'} and its record to {last} UTC")
if behind:
    print("\nPlans whose memory is behind their record: " + "; ".join(behind)
          + ". The note-taker of the plan you work on runs first; tell the owner of the others.")
PY
python3 -c "$memory" "$pinned" "${AEVIFEX_SPOOL:-$HOME/.claude/aevifex-spool}" "$in" 2>/dev/null
exit 0
