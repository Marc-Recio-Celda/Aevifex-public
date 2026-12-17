#!/usr/bin/env bash
# Before a compaction, copy the session's transcript, so that what the compaction may rewrite is
# kept until its turns reach the plan's record (the project method, 2026-10-07: «El compact debe ir
# justo despues del hook, de este modo no se pierde info que pudiese pasar entre medias»). Claude
# Code runs it at its PreCompact event, manual or automatic; `after_compact.sh` names the copy to
# the agent once the compaction is done, and the note-taker reads the record, never this copy. One
# copy per session, replaced at its next compaction, in ~/.claude/aevifex-spool/ (AEVIFEX_SPOOL
# for the tests), outside both repositories, beside the transcripts it copies. It runs no model and
# never stops the compaction: exit 0 always. Wired in .claude/settings.json; a hook is a guard,
# changed only with the owner's yes (R9, 2026-10-02). Tests: .claude/hooks/test_guard.py.
in=""
[ -t 0 ] || in="$(cat)"
read -r sid tp < <(python3 -c 'import json, sys
try:
    d = json.loads(sys.argv[1])
except Exception:
    d = {}
print(d.get("session_id") or "-", d.get("transcript_path") or "-")' "$in" 2>/dev/null)
case "$sid" in "" | - | */* | *..*) exit 0 ;; esac
case "$tp" in *.jsonl) ;; *) exit 0 ;; esac
[ -f "$tp" ] || exit 0
spool="${AEVIFEX_SPOOL:-$HOME/.claude/aevifex-spool}"
mkdir -p "$spool" 2>/dev/null && cp -f -- "$tp" "$spool/$sid.jsonl.part" 2>/dev/null \
  && mv -f -- "$spool/$sid.jsonl.part" "$spool/$sid.jsonl" 2>/dev/null
exit 0
