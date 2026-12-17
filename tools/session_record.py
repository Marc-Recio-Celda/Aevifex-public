#!/usr/bin/env python3
"""Append a conversation to a plan's record, from a Claude transcript (JSONL).

    python3 session_record.py TRANSCRIPT RECORD [--step 1.3] [--title "the rebuild"]
                              [--surface cowork] [--all-text] [--day YYYY-MM-DD | --any-day]
                              [--since YYYY-MM-DDTHH:MM] [--dry-run]

What it keeps, in the order it happened:
  - The owner's messages, word for word: the ones he typed, and the ones he sent while the
    agent was working;
  - each question the agent put to him (AskUserQuestion), with his answer;
  - the replies he saw: every SendUserMessage that ran, and the last text of each agent turn
    (every text block with --all-text, for surfaces that show them all);
  - compaction summaries, marked as the model's words, not his;
  - the sources the agent consulted, a line each: a page fetched, a search, a PubMed call, and
    a card or a note of the library read, so that the plan's note-taker finds the bibliography
    consulted (the project method, 2026-10-07).
What it leaves out: the other tool calls and all their output, thinking, the system's attachments,
the calls on a branch the harness abandoned, what the harness writes in the agent's name
("No response requested."), and the app's echo of a message of his, which it queues
again on reconnecting or when he answers a question, and never delivers: a long message
already recorded, queued again word for word, is taken for that echo; a short one is his.

What reaches the agent from his side and is not his words is headed as what it is (the
rebuild's step 5.7c, 2026-11-28; `blueprint/known-faults.md`, beside the design named below):
  - a slash command he ran, «A command the owner ran», its name and arguments alone; the command's
    local output and the harness's note on it are left out;
  - text he pasted, «Pasted by the owner» when the message is the paste alone, since a paste may be
    a terminal's output or another agent's words, and «the owner, with pasted text inside» when he
    wrote around it. A brief passed on the command line carries no mark, so the first entry of
    a session a brief opened is read against the record of where the brief was written;
  - a message of his of 20 characters or more that repeats, word for word, one of the last six
    hours is kept and marked «the same words as at <time>»: after a compaction or a
    reconnection the app can deliver a short message again, and he can also say it again;
  - in a thread of his cloud project, a session on his machine: his message is the body of the
    wake that brings it, recorded once, when it reached the session; the coordinator's note is
    another Claude's words, headed so, and his own message cited inside it is his; the replies
    he saw are the thread's posts that ran (`post_message`), since such a session writes no text.
A record written before 2026-11-28 keeps what it has: a wake recorded with its envelope, a note
or a slash command headed as his, is not recorded again in the new form, and the agent's last
words before a tool call, and its posts in a thread, are added only after the last entry the
record holds of that transcript.
The agent's last words before a tool call are kept, headed as such, when no reply follows them
before his next message or the transcript's end: a turn cut off by a limit or by hand leaves
nothing else of the agent's. The desktop app's transcript keeps no text between tool calls, so
there a prediction or a contract is written into the record by hand before the part runs.
--since leaves out what a long session held before the plan's brief reached it.

It only appends. Every entry carries its transcript id and a hash of its text in an HTML
comment, and an entry already in the record is skipped, so the script can run any number
of times without duplicating or rewriting anything. An entry counts as already there by
its id, or by its text at the same minute, which a transcript rewritten with new ids keeps;
a message the owner sends again later is his again, and is recorded again, while one the harness
delivers again, under the same source id, is recorded once.

A record is a file for each day (R3, 2026-09-30: «Solo si el puntero va atrás»), so that its
last entry is found without reading the rest. When the record named starts with a date,
`sessions/2026-09-30-cowork.md`, each entry goes to its own UTC day's file beside it
(`sessions/2026-10-01-cowork.md` after midnight), created when needed, and an entry already in
any record of the folder is skipped, so each lands once. `--day` writes one day and says how
many entries of other days it left; `--any-day` writes every entry into the record named;
`--since` writes only what came at or after a UTC moment, and says how many it left. An
entry without a time takes the time of the one before it.

It writes each heading's time from the transcript, never from the clock. A time typed by hand
into a record ahead of the clock is `tools/office_check.py`'s to report.

Why it exists: a compaction can rewrite a session's transcript (it happened on
2026-09-27), so the record is written while the conversation goes on, at the start of
each turn and before each hand-over. The design:
NEXUS/00-09_System/02_Office/blueprint/pointer.md.
"""
import argparse
import hashlib
import html
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

MIDTURN = "The user sent a new message while you were working:"
ECHO_MIN = 200     # characters: a message of his this long, again word for word, is an echo
AGAIN_MIN = 20     # characters: a shorter one that repeats, «sí» or «sigue», is his again, unmarked
AGAIN_HOURS = 6    # a message that repeats one of these last hours is marked as the same words
COMPACT = "This session is being continued from a previous conversation"
HARNESS_TAIL = "If you need specific details from before compaction"
NOT_HIS = ("Continue from where you left off.",)
REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
# Queued items that come from agents or the harness, not from the owner: a subagent's report,
# a teammate's message, a task notification. They are never recorded as his words.
NOT_FROM_HIM = re.compile(r"^\s*<(agent-message|teammate-message|task-notification)\b")
# Attachments that never hold a message from the owner; the rest are scanned for MIDTURN.
NOISE = {
    "prompt_snapshot", "deferred_tools_delta", "deferred_tools_record", "agent_listing_delta",
    "mcp_instructions_delta", "environment", "model", "session_context", "date",
    "credential_org", "remote_session_change", "total_tokens_reminder", "file",
    "edited_text_file", "skill_listing", "cowork_memory_context",
}
LABEL = {
    "owner": "the owner",
    "owner-midturn": "the owner, while the agent was working",
    "owner-cited": "the owner, as the coordinator's note cites him",
    "claude": "Claude",
    "claude-cut": "Claude, its last words before a tool call, with no reply after them",
    "question": "Question to the owner, and his answer",
    "asked": "Question to the owner, his answer in a later entry",
    "summary": "Compaction summary: the model's words, not the owner's",
    "source": "A source consulted",
    "command": "A command the owner ran",
    "relay": "A note from another Claude: not the owner's words",
}
HIS = ("owner", "owner-midturn", "owner-cited")
# What reaches the agent from his side and is not his words (step 5.7c, 2026-11-28).
LOCAL_OUTPUT = re.compile(r"^\s*<local-command-(?:stdout|stderr|caveat)\b")
COMMAND_ROW = re.compile(r"^\s*<command-(?:name|message)>")
COMMAND_NAME = re.compile(r"<command-name>\s*([^<]*?)\s*</command-name>")
COMMAND_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.S)
PASTED = re.compile(r"<pasted_content\b[^>]*>.*?</pasted_content\b[^>]*>", re.S)
# A thread of his cloud project: his message comes inside a wake, and the coordinator's note in a relay.
WAKE_ROW = re.compile(r"^\s*<wake\b")
RELAY_ROW = re.compile(r"^\s*<(?:coordinator-relay|relay)\b")
WAKE_MESSAGE = re.compile(r"<message\b([^>]*)>(.*?)</message>", re.S)
CITED = re.compile(r"<cited\b([^>]*)>(.*?)</cited>", re.S)
NOTE = re.compile(r"<note>(.*?)</note>", re.S)
ATTR = re.compile(r'([\w-]+)="([^"]*)"')
THREAD_TOOLS = "mcp__hearthbot__"
# The library, for a source read: the cards in the room of the sources, and the knowledge areas.
LIBRARY = re.compile(r"(?:^|/)(00-09_System/04_Sources/cards/.+|[12]\d-\d\d_[^/]+/.+)$")


def source_of(name, inp):
    """A source the agent consulted, as one line, or None."""
    if name == "WebFetch" and inp.get("url"):
        return f"Fetched {inp['url']}"
    if name == "WebSearch" and inp.get("query"):
        return f"Searched «{inp['query']}»"
    if "PubMed" in name:
        return f"PubMed, {name.rsplit('__', 1)[-1]}: " + json.dumps(inp, ensure_ascii=False)[:300]
    if name == "Read":
        m = LIBRARY.search(inp.get("file_path") or "")
        return f"Read `{m.group(1)}`" if m else None
    return None


def his_side(text):
    """What a text that came from the owner's side is, when it is not simply his words: a list of
    (kind, text, id, time), empty for what is left out; None when it is his words as typed.
    An id is given only where the text carries its own, as a thread's message does, so that a
    wake delivered twice is recorded once; the time stays the row's, when it reached the session."""
    if LOCAL_OUTPUT.match(text):
        return []   # a local command's output, and the harness's note on it
    if COMMAND_ROW.match(text):
        m = COMMAND_NAME.search(text)
        name = m.group(1).strip() if m else ""
        if not name:
            return []
        a = COMMAND_ARGS.search(text)
        args = html.unescape(a.group(1)).strip() if a else ""
        return [("command", ("" if name.startswith("/") else "/") + name + (" " + args if args else ""), None, None)]
    if WAKE_ROW.match(text):
        out = []
        for attrs, body in WAKE_MESSAGE.findall(text):
            a = dict(ATTR.findall(attrs))
            body = html.unescape(body).strip()
            if not body:
                continue
            his = a.get("trust") == "principal" and a.get("from", "human") == "human"
            out.append(("owner" if his else "relay", body, "wake:" + a["id"] if a.get("id") else None, None))
        return out
    if RELAY_ROW.match(text):
        out = []
        for attrs, body in CITED.findall(text):   # his own message, copied into the note by the server
            if dict(ATTR.findall(attrs)).get("author") == "user" and html.unescape(body).strip():
                out.append(("owner-cited", html.unescape(body).strip(), None, None))
        for body in NOTE.findall(text):
            if html.unescape(body).strip():
                out.append(("relay", html.unescape(body).strip(), None, None))
        return out
    return None


def label_of(kind, text, again=""):
    """An entry's heading: for his messages, whether the text was pasted and whether it repeats."""
    if kind not in HIS:
        return LABEL[kind]
    pasted = bool(PASTED.search(text))
    typed = PASTED.sub("", text).strip()
    if pasted and not typed:
        label = "Pasted by the owner: text he brought, not typed here"
        if kind == "owner-midturn":
            label += ", while the agent was working"
    else:
        label = LABEL[kind] + (", with pasted text inside" if pasted else "")
    return label + (f", the same words as at {again} UTC" if again else "")


def load(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                print(f"line {n}: not JSON, skipped", file=sys.stderr)
    return rows


def text_of(content):
    """The plain text of a message's content: a string, or a list of blocks."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [b.get("text", "") for b in content
                 if isinstance(b, dict) and b.get("type") == "text"]
        return "\n\n".join(p for p in parts if p)
    return ""


def strings_in(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from strings_in(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings_in(v)


def questions(inp):
    out = []
    for q in inp.get("questions", []):
        out.append(f"**{q.get('question', '').strip()}**")
        for o in q.get("options", []):
            out.append(f"- {o.get('label', '').strip()}: {o.get('description', '').strip()}")
        out.append("")
    return "\n".join(out).strip()


def thread_post(name, inp):
    """What the agent posted in a thread of his cloud project, as (kind, text), or None: a
    reply, a widget's one sentence, or a decision put to him, whose answer comes as a message."""
    tool = name[len(THREAD_TOOLS):]
    if tool == "post_message" and str(inp.get("text") or "").strip():
        return ("claude", str(inp["text"]))
    if tool == "post_widget" and str(inp.get("text") or "").strip():
        return ("claude", f"[{inp.get('widget') or 'widget'}] {inp['text']}")
    if tool in ("request_decision", "ask_decision") and str(inp.get("question") or "").strip():
        out = [f"**{str(inp['question']).strip()}**"]
        for o in inp.get("options") or []:
            if isinstance(o, dict):
                what = str(o.get("consequence") or o.get("description") or "").strip()
                out.append(f"- {str(o.get('label') or '').strip()}" + (f": {what}" if what else ""))
        if str(inp.get("reason") or "").strip():
            out += ["", str(inp["reason"]).strip()]
        return ("asked", "\n".join(out))
    return None


def stamp(ts):
    try:
        d = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except (ValueError, AttributeError):
        return None


def redelivered(rows):
    """Each delivery of a mid-turn message after its first, as (time, hash of its text).
    Cowork can deliver one message several times, each with a new delivery_id and the same
    source_uuid (found on 2026-10-01, step 3.7): one message is one entry."""
    seen, again = set(), []
    for r in rows:
        att = r.get("attachment") if isinstance(r.get("attachment"), dict) else {}
        if r.get("type") != "attachment" or att.get("type") != "queued_command":
            continue
        src = att.get("source_uuid")
        if not src:
            continue
        if src in seen:
            text = att.get("prompt")
            text = text if isinstance(text, str) else text_of(text)
            again.append((stamp(att.get("timestamp") or r.get("timestamp", "")),
                          digest(REMINDER.sub("", text or "").strip())))
        seen.add(src)
    return again


def entries(rows, all_text=False, recorded=()):
    """Yield (id, timestamp, kind, text) in transcript order. `recorded` holds the ids the record
    already has: a row this tool once recorded whole, under the row's own id, a wake with its
    envelope or a slash command headed as his, is not recorded again in its parts."""
    again = redelivered(rows)
    sources = set()    # the source ids of the mid-turn messages already yielded
    # The tool calls that ran, by their results, wherever the transcript put them: a call
    # on a branch the harness abandoned has none and never reached him, and a result can
    # be written before its call (both found on 2026-09-28, step 2.4).
    ran = {}
    for j, r in enumerate(rows):
        c = (r.get("message") or {}).get("content") if isinstance(r.get("message"), dict) else None
        if r.get("type") == "user" and isinstance(c, list):
            for i, b in enumerate(c):
                if isinstance(b, dict) and b.get("type") == "tool_result":
                    ran[b.get("tool_use_id")] = (j, i, r)
    asked = {}         # AskUserQuestion tool_use id -> the questions, as text
    pending = None     # the turn's latest text, final unless a tool call follows it
    narration = None   # the latest text a tool call followed, with no reply since: the agent's last
    #                    words if the turn is cut off there (step 5.7c: a night's run left none)
    in_turn = False    # the agent is working, so a message queued now is sent mid-turn

    def cut(entry):
        return (entry[0], entry[1], "claude-cut", entry[3])

    def from_his_side(parts, base, ts, midturn):
        if base in recorded:
            yield (base, ts, "seen", "")   # recorded whole before the tool told its parts apart: never doubled,
            return                         # and kept as a mark of how far the record runs in this transcript
        for n, (k, t, pid, pts) in enumerate(parts):
            yield (pid or f"{base}:{k}:{n}", pts or ts, "owner-midturn" if k == "owner" and midturn else k, t)
    # The app's echo of his last prompt: on reconnecting, Cowork queued his last message
    # again, right after the harness wrote it as the last prompt, and never delivered it
    # (found on 2026-10-03, R6). An enqueue that repeats the last prompt before any message
    # or reply comes between is that echo, and not his.
    last_prompt, echo = "", False
    for j, r in enumerate(rows):
        kind = r.get("type")
        ts = r.get("timestamp", "")
        uid = r.get("uuid") or f"{kind}:{ts}"
        msg = r.get("message") if isinstance(r.get("message"), dict) else {}
        content = msg.get("content")

        if kind in ("last-prompt", "cost-state"):   # rows the harness writes when a turn ends
            in_turn = False
            if kind == "last-prompt" and isinstance(r.get("lastPrompt"), str):
                last_prompt, echo = REMINDER.sub("", r["lastPrompt"]).strip(), True
            continue
        if kind in ("user", "assistant"):
            echo = False

        if kind == "assistant" and msg.get("model") == "<synthetic>":
            # Written by the harness, not by the agent: "No response requested." when a
            # turn is cut short (found on 2026-09-28, step 2.4).
            continue

        if kind == "assistant" and isinstance(content, list):
            # A row with a tool call means the agent goes on; a row of text alone may
            # end the turn. Cowork queues even a session's opening message, which is
            # therefore his message, not one sent while the agent was working.
            in_turn = any(isinstance(b, dict) and b.get("type") == "tool_use" for b in content)
            for i, b in enumerate(content):
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "text" and b.get("text", "").strip():
                    entry = (f"{uid}:{i}", ts, "claude", b["text"])
                    if all_text:
                        yield entry
                    else:
                        pending, narration = entry, None
                elif b.get("type") == "tool_use":
                    if pending:
                        narration = pending  # a text followed by a tool call was narration
                    pending = None
                    name, inp = b.get("name", ""), b.get("input") or {}
                    if name == "SendUserMessage" and inp.get("message"):
                        if b.get("id") in ran:
                            narration = None
                            yield (f"{uid}:{i}", ts, "claude", inp["message"])
                    elif name.startswith(THREAD_TOOLS) and thread_post(name, inp):
                        if b.get("id") in ran:   # a post in a thread of his cloud project
                            narration = None
                            yield (f"{uid}:{i}", ts) + thread_post(name, inp)
                    elif b.get("id") in ran and source_of(name, inp):
                        yield (f"{uid}:{i}", ts, "source", source_of(name, inp))
                    elif name == "AskUserQuestion":
                        asked[b.get("id")] = questions(inp)
                        done = ran.get(b.get("id"))
                        if done and done[0] < j:   # its answer was written first
                            rj, ri, rr = done
                            answer = rr["message"]["content"][ri].get("content")
                            answer = answer if isinstance(answer, str) else text_of(answer)
                            ruid = rr.get("uuid") or f"user:{rr.get('timestamp', '')}"
                            yield (f"{ruid}:{ri}", rr.get("timestamp", ts), "question",
                                   asked.pop(b["id"]) + "\n\n" + answer.strip())

        elif kind == "user":
            if isinstance(content, list) and any(
                    isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
                for i, b in enumerate(content):
                    if (isinstance(b, dict) and b.get("type") == "tool_result"
                            and b.get("tool_use_id") in asked):
                        answer = b.get("content")
                        answer = answer if isinstance(answer, str) else text_of(answer)
                        yield (f"{uid}:{i}", ts, "question",
                               asked.pop(b["tool_use_id"]) + "\n\n" + answer.strip())
                continue
            if r.get("isMeta"):
                continue
            text = REMINDER.sub("", text_of(content)).strip()
            if not text or text in NOT_HIS or NOT_FROM_HIM.match(text):
                continue
            parts = his_side(text)
            if parts == []:
                continue   # a local command's output: nothing of his, and no turn begins
            summary = r.get("isCompactSummary") or text.startswith(COMPACT)
            if pending:
                yield pending
                pending = None
            elif narration and not summary:   # no reply came between those words and this message
                yield cut(narration)
            if not summary:
                narration = None
            if parts is not None:
                yield from from_his_side(parts, uid, ts, False)
                if any(k != "command" for k, _, _, _ in parts):
                    in_turn = True   # a command run on his machine starts no turn of the agent's
                continue
            in_turn = True
            if summary:
                # Drop the harness's closing instructions to the model: they are not part
                # of the conversation, and a later reader must not take them as orders.
                text = text.split(HARNESS_TAIL, 1)[0].rstrip()
                yield (uid, ts, "summary", text)
            else:
                yield (uid, ts, "owner", text)

        elif kind == "attachment":
            att = r.get("attachment") or {}
            if att.get("type") == "queued_command":   # a message sent mid-turn (Cowork)
                src = att.get("source_uuid")
                if src and src in sources:
                    continue   # delivered again: recorded once
                if src:
                    sources.add(src)
                text = att.get("prompt")
                text = text if isinstance(text, str) else text_of(text)
                text = REMINDER.sub("", text or "").strip()
                if text and not NOT_FROM_HIM.match(text):
                    parts = his_side(text)
                    if parts is None:
                        yield (uid, ts, "owner-midturn", text)
                    else:
                        yield from from_his_side(parts, uid, ts, True)
                continue
            if att.get("type") in NOISE:
                continue
            for s in strings_in(att):
                if MIDTURN in s:
                    text = REMINDER.sub("", s.split(MIDTURN, 1)[1]).strip()
                    if text:
                        yield (uid, ts, "owner-midturn", text)
                    break

        elif kind == "queue-operation" and r.get("operation") == "enqueue":
            text = r.get("content")
            text = text if isinstance(text, str) else text_of(text)
            text = REMINDER.sub("", text or "").strip()
            if text and not NOT_FROM_HIM.match(text):
                parts = his_side(text)
                if parts == []:
                    continue   # a local command's output
                t, h = stamp(ts), digest(text)
                if t and any(a and abs((a - t).total_seconds()) < 1 and d == h for a, d in again):
                    continue   # the queue's side of a message delivered again
                if echo and last_prompt and (text == last_prompt or (
                        last_prompt.endswith("…") and text.startswith(last_prompt[:-1]))):
                    continue   # the app's echo of his last prompt (kept cut at 200 characters), never delivered
                if pending and not in_turn:
                    # The turn ended on this text before he wrote: it comes first. Without
                    # this, a turn's last reply was recorded after the next message he
                    # queued (found on 2026-09-28, step 2.4).
                    yield pending
                    pending = None
                elif narration and not pending:
                    yield cut(narration)   # no reply came between those words and this message
                narration = None
                if parts is not None:
                    yield from from_his_side(parts, f"queue:{ts}", ts, in_turn)
                    if any(k != "command" for k, _, _, _ in parts):
                        in_turn = True
                    continue
                yield (f"queue:{ts}", ts, "owner-midturn" if in_turn else "owner", text)
                in_turn = True
    if pending:
        yield pending
    elif narration:
        yield cut(narration)   # the transcript ends there: a turn cut off, or still at work


def when(ts):
    try:
        d = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return d.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except (ValueError, AttributeError):
        return ts or "time unknown"


def quote(text):
    return "\n".join("> " + line if line.strip() else ">" for line in text.rstrip().splitlines())


def digest(text):
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()[:12]


def header(title, day, surface):
    surface = f" · {surface}" if surface else ""
    return (f"# Conversation record · {title} · {day}{surface}\n\n"
            "> Appended from the session's transcript by `session_record.py`, and never "
            "rewritten, one file for each day. The owner's words are kept as he wrote them; tool "
            "calls and their output are left out. To resume, read the last entry only when "
            "its time is later than the pointer's; find the rest by step number.\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("transcript", help="the session's transcript, a .jsonl file")
    ap.add_argument("record", help="the record to append to; created if missing")
    ap.add_argument("--step", default="", help="the plan steps this part served, e.g. 1.3")
    ap.add_argument("--title", default="a plan", help="the plan's name, for a new record")
    ap.add_argument("--surface", default="", help="cowork or code, for a new record")
    ap.add_argument("--all-text", action="store_true",
                    help="keep every text block, not only each turn's last")
    ap.add_argument("--day", default="",
                    help="write only this UTC day's entries, and say how many of other days are left")
    ap.add_argument("--any-day", action="store_true",
                    help="write every entry into the record named, whatever its day")
    ap.add_argument("--since", default="",
                    help="write only what came at or after this UTC moment (YYYY-MM-DD or YYYY-MM-DDTHH:MM), "
                         "and say how many entries it left")
    ap.add_argument("--dry-run", action="store_true", help="print, do not write")
    args = ap.parse_args()

    if args.day and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.day):
        print(f"could not run: --day {args.day!r} is not a date (YYYY-MM-DD)", file=sys.stderr)
        sys.exit(2)
    since = None
    if args.since:
        m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2}(?::\d{2})?)Z?)?", args.since)
        since = stamp(f"{m.group(1)}T{m.group(2) or '00:00'}") if m else None
        if since is None:
            print(f"could not run: --since {args.since!r} is not a UTC moment (YYYY-MM-DD or YYYY-MM-DDTHH:MM)",
                  file=sys.stderr)
            sys.exit(2)
    folder = os.path.dirname(os.path.abspath(args.record))
    name = os.path.basename(args.record)
    dated = re.match(r"(\d{4}-\d{2}-\d{2})((?:-[^/]*)?\.md)$", name)
    by_day = bool(dated) and not args.any_day
    rest = dated.group(2) if dated else ""

    # What any record of the folder holds is skipped, so each entry is recorded once.
    seen = ""
    for other in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if other.endswith(".md"):
            with open(os.path.join(folder, other), encoding="utf-8") as f:
                seen += "\n" + f.read()
    have_ids = set(re.findall(r"<!-- id: (\S+) ", seen))
    have_sha = set(re.findall(r"^## (\S+ \S+ UTC) · .*\n<!-- id: \S+ sha: ([0-9a-f]{12}) -->", seen, re.M))
    # His messages already recorded, by their text's hash. A long one that comes again word for word
    # is the app's echo: Cowork queues it when he answers a question and does not deliver it (found
    # twice on 2026-10-03, R6, once the last prompt no longer carried its text), or delivers it as a
    # turn of his once the work ends (found the same day at 15:21, the third time). A short one,
    # «sí» or «sigue», is his again. One of 20 characters or more that repeats one of the last six
    # hours is kept and marked as the same words: on 2026-10-09 a compaction brought a message of his
    # back 47 minutes after its answer, and nothing told it from his asking again (step 5.7c).
    his_at = {}   # the hash of each message of his already recorded, and when it last came
    for t, sha in re.findall(r"^## (\S+ \S+) UTC · (?:the owner|Pasted by the owner)[^\n]*\n<!-- id: \S+ sha: ([0-9a-f]{12}) -->",
                             seen, re.M):
        d = stamp(t.replace(" ", "T"))
        if sha not in his_at or (d and (his_at[sha] is None or d > his_at[sha])):
            his_at[sha] = d

    # How far the record already runs in this transcript: the place of the last entry it holds. The
    # agent's last words before a tool call, and its posts in a thread, are added only after that
    # place: a record written before the tool kept them never gains old turns behind its end. It is a
    # place in the transcript, not a time: by the minute, a reply of the same minute as an entry
    # already held was lost for good (the audit of 2026-11-29, findings 3 and 4).
    posts = set()   # the ids of the posts in a thread, which follow the same rule

    new = {}   # the file each entry goes to, in the transcript's order
    left = {}  # entries of days --day leaves for their own day's record
    earlier = 0  # entries before --since
    last_ts = ""
    rows = load(args.transcript)
    for r in rows:   # a post in a thread of his cloud project, by its row and its place in it
        c = (r.get("message") or {}).get("content") if isinstance(r.get("message"), dict) else None
        if r.get("type") == "assistant" and isinstance(c, list):
            for i, b in enumerate(c):
                if isinstance(b, dict) and b.get("type") == "tool_use" and str(b.get("name", "")).startswith(THREAD_TOOLS):
                    posts.add(f"{r.get('uuid') or 'assistant:' + r.get('timestamp', '')}:{i}")
    items = list(entries(rows, args.all_text, frozenset(have_ids)))
    held = -1
    for n, (eid, ts, kind, text) in enumerate(items):
        if (eid in have_ids or (when(ts), digest(text)) in have_sha
                or (eid.startswith("wake:") and f'id="{eid[5:]}"' in seen)):
            held = n
    for n, (eid, ts, kind, text) in enumerate(items):
        if kind == "seen":
            continue
        if when(ts) == "time unknown":
            ts = last_ts or ts  # an entry without a time takes the one before it
        else:
            last_ts = ts
        sha = digest(text)
        if eid in have_ids or (when(ts), sha) in have_sha:
            continue
        if eid.startswith("wake:") and f'id="{eid[5:]}"' in seen:
            continue   # a thread's message the record holds with its envelope, from another delivery of it
        if (kind == "claude-cut" or eid in posts) and n < held:
            continue   # the record already runs past those words, or that post in a thread
        if kind in HIS and len(text) > ECHO_MIN and sha in his_at:
            continue   # the app's echo of a long message of his, already recorded, queued or delivered
        again = ""
        if kind in HIS:
            at, before = stamp(ts), his_at.get(sha)
            if (len(text) >= AGAIN_MIN and at and before
                    and timedelta(0) <= at - before <= timedelta(hours=AGAIN_HOURS)):
                again = before.strftime("%Y-%m-%d %H:%M")
            his_at[sha] = at or before
        day = when(ts)[:10] if when(ts) != "time unknown" else ""
        if args.day and day != args.day:
            left[day or "time unknown"] = left.get(day or "time unknown", 0) + 1
            continue
        if since and (stamp(ts) is None or stamp(ts) < since):
            earlier += 1
            continue
        have_ids.add(eid)
        have_sha.add((when(ts), sha))
        target = os.path.join(folder, day + rest) if by_day and day else os.path.abspath(args.record)
        step = f" · step {args.step}" if args.step else ""
        new.setdefault(target, []).append(
            f"## {when(ts)} · {label_of(kind, text, again)}{step}\n<!-- id: {eid} sha: {sha} -->\n\n{quote(text)}\n")

    for d, n in sorted(left.items()):
        print(f"{n} entries of {d} left for that day's record", file=sys.stderr)
    if earlier:
        print(f"{earlier} entries before {args.since} left out", file=sys.stderr)
    if not new:
        print("nothing new")
        return
    for target, items in new.items():
        old = ""
        if os.path.exists(target):
            with open(target, encoding="utf-8") as f:
                old = f.read()
        if not old:
            m = re.match(r"\d{4}-\d{2}-\d{2}", os.path.basename(target))
            out = header(args.title, m.group(0) if m else when(datetime.now(timezone.utc).isoformat())[:10],
                         args.surface)
        else:
            out = "" if old.endswith("\n") else "\n"
        out += "\n" + "\n".join(items)
        if args.dry_run:
            sys.stdout.write(out)
        else:
            with open(target, "a", encoding="utf-8") as f:
                f.write(out)
        print(f"{len(items)} entries appended to {os.path.relpath(target)}" + (" (dry run)" if args.dry_run else ""),
              file=sys.stderr)


if __name__ == "__main__":
    main()
