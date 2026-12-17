#!/usr/bin/env python3
"""Check the inbox, the queue's sheets, as KINDS.md asks of the queue (R4).

    python3 tools/inbox_check.py [--inbox NEXUS/00-09_System/01_Inbox] [--names "Nexus,huerto"] [--skip "x.md"]
    python3 tools/inbox_check.py --selftest

Run from Aevifex's root, it finds the inbox at NEXUS/00-09_System/01_Inbox, and the names of the
projects and courses on the router's Names line, NEXUS/PINNED.md.

What it reports (exit status 1):
  - an entry of a sheet on more than one line (an idea in a park may keep `rnd`'s four lines
    under it), without its id, with an id out of form or naming an impossible moment, or without
    who wrote it, the parenthesis after ` · ` at its end;
  - an id taken twice, on one sheet or on two, or taken again after a drain moved its entry;
  - an id of the shared sequence written after it ended, where the inbox's README says it ended,
    and an id later than now (local time taken for UTC, or a slip of the year);
  - a sheet without its format line, unless the move kept it in the old shape (it carries an id
    of the old sequence, or it is a park), which is listed until it is rewritten;
  - text after a sheet's first entry that is not an entry, and a why-comment that never closes;
  - a file that is not a sheet outside `drafts/`, `gathered/`, `drains/` and `sessions/`;
  - a file in `drafts/` that no entry points to;
  - a session's report misnamed, filed below `sessions/`, dated in the future, or whose `Plan:`
    line names no plan in the office; and one holding an item that no "Curated" section settles
    once its plan has left the office, or, when it names no plan, a week after its date;
  - a session's report dated after the project method of 2026-10-07, under which a plan keeps
    its memory beside it instead (`03_Templates/memory.md`); the reports before it wait for their
    plans' closes, as above;
  - a folder at the inbox's root that is not a lane and that no project or course is called;
  - a file name with a control character, and a file with more than one hard link, unread.
It lists, without reporting: a sheet a drain emptied, which stays ready for its next line; the owner's
own notes on each `manual-notes.md`, and a colleague's he pastes into a project's folder as
`<who>-notes.md`, whose words it never judges; a sheet in the old shape; the
old sequence's ids taken twice before it ended (a committed id never changes, and a citation
names its sheet: `N-214`); an entry waiting for its moment, `N-<YYMMDD>-?-<project>`, written
with no clock; a session's report not yet curated, or waiting for its plan's close.

A session's report names the plan it works under on its `- **Plan:**` line, by its path in the
office, `00-09_System/02_Office/<name>.md`, or none: it is curated at that plan's close, its last
step (curation runs as the closing step of the plan), so while the plan's file is in the office its items wait. Of the plan it only asks
whether its file is there, and never reads it.

An id is `N-<YYMMDD>-<HHMM>-<project>`: the moment the entry was written in UTC, with up to two
letters after the minute for more in it, and the project or course its writer works on, as the
router's line of names spells it, or `Nexus` for none (R4, at the owner's word: two lanes at once work on
two projects); or `N-<n>`, the shared sequence used until R4. An id whose project the router does not
name is reported.

What it never reads, by name and in any case: a `Config` or `Configuration` folder, the security
folder, a finance folder (`44_*`, or any name holding `finan`), a file named `denylist*` or
`.env*`, anything a symbolic or hard link leads to. It writes nothing.
The audit harness's `ids` check reads the ids through `id_findings`, so that a sheet and an id
have one definition: each finding about an id, and each listed line, begins with the id.
Exit status: 0 when clean, 1 with findings, 2 when it could not run.
Why it exists: the rebuild's step 3.4, R4 (NEXUS/90_Office/blueprint/debate-r4.md).
"""
import argparse
import datetime
import os
import re
import sys
import tempfile
import urllib.parse

ENTRY_ID = re.compile(r"^- `(N-[^`]*)`")
NAME = r"([A-Za-z0-9][A-Za-z0-9_.-]*)"  # a project's or a course's name, as the router spells it
NEW_ID = re.compile(r"^N-(\d{6})-(\d{4})([a-z]{0,2})-" + NAME + "$")
OLD_ID = re.compile(r"^N-(\d+)$")
WAITING_ID = re.compile(r"^N-(\d{6})-\?-" + NAME + "$")
WHO = re.compile(r" · \((?:[^()]|\([^()]*\))+\)\s*(?:\^[A-Za-z0-9-]+)?\s*$")
FORMAT = re.compile(r"^Format: ", re.M)
CURATED = re.compile(r"^## Curated\b")
ITEM = re.compile(r"^### P(\d+)\b")
SETTLED = re.compile(r"^- P(\d+) →")
PLAN = re.compile(r"^- \*\*Plan:\*\*\s*(.*)$")
OFFICE = ("00-09_System", "02_Office")
REPORT_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
ENDED = re.compile(r"ended at `N-(\d+)`")
NEVER_FOLDERS = {"config", "configuration", "06_security", "security", "finance", "finanzas"}
LANES = {"drafts", "gathered", "drains", "skills"}
PROJECT_SHEETS = {"notes.md", "manual-notes.md", "ideas.md"}
PASTED = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*-notes\.md$")  # a colleague's notes he pastes: `<who>-notes.md`
METHOD = datetime.date(2026, 10, 7)  # the project method: no session's report after it (the house's log, that day)
ROOT_SHEETS = {"agents.md", "manual-notes.md", "ideas.md"}
KEPT = "manual-notes-kept.md"  # his placed notes, moved whole: a record beside his sheet, never judged (2026-12-11)
SKIP = {"mailbox-open.md"}  # the old mailbox's open entries, at the root until the first drain boxes them
WAIT_DAYS = 7
CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def private(name):
    n = name.casefold()
    return n in NEVER_FOLDERS or n.startswith("44_") or "finan" in n


def never_file(name):
    n = name.casefold()
    return n.startswith("denylist") or n.startswith(".env")


def shown(path):
    return path.encode("utf-8", "surrogateescape").decode("utf-8", "backslashreplace")


def walk(root, skip):
    """Yield (relative path, absolute path, hard-linked) for every file it may look at."""
    for here, dirs, files in os.walk(root, followlinks=False):
        rel_here = os.path.relpath(here, root)
        dirs[:] = sorted(d for d in dirs
                         if not private(d) and not d.startswith(".")
                         and not os.path.islink(os.path.join(here, d))
                         and os.path.normpath(os.path.join(rel_here, d)) not in skip)
        for f in sorted(files):
            path = os.path.join(here, f)
            rel = os.path.normpath(os.path.join(rel_here, f))
            if never_file(f) or os.path.islink(path) or rel in skip or f.startswith("."):
                continue
            yield rel, path, os.stat(path, follow_symlinks=False).st_nlink > 1


def project(idtext):
    """The project or course an id of the moment names, or None."""
    m = NEW_ID.match(idtext) or WAITING_ID.match(idtext)
    return m.group(m.lastindex) if m else None


def moment(idtext):
    """'new', 'old', 'waiting', or None when the id is out of form or names no real moment."""
    m = NEW_ID.match(idtext)
    if m:
        try:
            datetime.datetime.strptime(m.group(1) + m.group(2), "%y%m%d%H%M")
        except ValueError:
            return None
        return "new"
    if OLD_ID.match(idtext):
        return "old"
    m = WAITING_ID.match(idtext)
    if m:
        try:
            datetime.datetime.strptime(m.group(1), "%y%m%d")
        except ValueError:
            return None
        return "waiting"
    return None


def plan_state(inbox, value):
    """(state, path) of the plan a report's `Plan:` line names: state None when it names none,
    'open' while the plan's file is in the office, 'closed' once it is not, 'outside' for anything
    that is not an office plan's path. It only asks whether the file exists, and never reads it."""
    if value is None or value.strip().strip("`").strip().casefold() in ("", "none", "—", "-"):
        return None, None
    m = re.fullmatch(r"`([^`]+)`(?:[ ,;.].*)?", value.strip())
    if not m:
        return "outside", value.strip()
    path = m.group(1)
    parts = path.split("/")
    if (len(parts) != 3 or tuple(parts[:2]) != OFFICE or not parts[2].endswith(".md")
            or parts[2].startswith(".") or never_file(parts[2]) or CONTROL.search(path)):
        return "outside", path
    here = os.path.join(inbox, os.pardir, os.pardir)
    for part in parts:
        here = os.path.join(here, part)
        if os.path.islink(here):
            return "outside", path
    return ("open" if os.path.isfile(here) else "closed"), path


def read_sheet(text):
    """Return (entries, stray, unclosed): entries as [line, first, continuation...], stray text
    after the first entry, and the line of a why-comment that never closes, or None."""
    lines = text.lstrip("﻿").splitlines()
    unclosed = None
    for n, l in enumerate(lines, 1):
        if unclosed is None and l.lstrip().startswith("<!--") and "-->" not in l:
            unclosed = n
        elif unclosed is not None and "-->" in l:
            unclosed = None
    entries, stray, current = [], [], None
    in_comment = in_fence = False
    front = 0
    if lines and lines[0].strip() == "---":
        for i, l in enumerate(lines[1:], 1):
            if l.strip() == "---":
                front = i + 1
                break
            if ENTRY_ID.match(l):  # a rule above entries, not a frontmatter
                break
    for n, line in enumerate(lines, 1):
        s = line.rstrip()
        if n <= front:
            continue
        if s.lstrip().startswith("```"):
            in_fence = not in_fence
            current = None
            continue
        if in_fence:
            continue
        if in_comment:
            in_comment = "-->" not in s
            continue
        if s.lstrip().startswith("<!--") and n != unclosed:
            in_comment = "-->" not in s
            continue
        if not s.strip():
            current = None
            continue
        if s.startswith("- "):
            current = [n, s]
            entries.append(current)
        elif not entries and (s.startswith(("#", ">", "Format:")) or n == unclosed):
            current = None
        elif current is not None:
            current.append(s)
        elif entries or not s.startswith("<!--"):
            stray.append((n, s))
    return entries, stray, unclosed


def router_names(inbox):
    """The names on the router's Names line, NEXUS/PINNED.md, or None when there is none."""
    path = os.path.join(inbox, os.pardir, os.pardir, "PINNED.md")
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return None
    m = re.search(r"\*\*Names\.\*\*(.*)", text)
    if not m:
        return None
    names = set()
    for part in re.split(r"(?:Projects|Courses):", m.group(1))[1:]:
        part = part.split(". ")[0].rstrip(".")
        for n in part.split(","):
            n = n.strip().strip("`")
            if n and " " not in n:
                names.add(n)
    return names


def check(inbox, names=None, skip=(), now=None, stats=None, method=None):
    """Return (findings, notes): findings as 'path:line: what', notes as plain lines. `now` is a
    datetime in UTC; `stats`, a dict, gets the number of ids it read; `method`, a date, reports a
    session's report dated after it (main gives METHOD; the harness's ids check gives none)."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    today = now.date()
    soon = (now + datetime.timedelta(minutes=10)).strftime("%y%m%d%H%M")
    skip = {os.path.normpath(s) for s in skip} | SKIP
    findings, notes = [], []
    ids = {}
    entry_lines = []
    drafts, reports, used = [], [], set()
    ended = None
    readme = os.path.join(inbox, "README.md")
    if os.path.isfile(readme) and not os.path.islink(readme):
        m = ENDED.search(open(readme, encoding="utf-8", errors="replace").read())
        ended = int(m.group(1)) if m else None
    for rel, path, linked in walk(inbox, skip):
        parts = rel.split(os.sep)
        if CONTROL.search(rel):
            findings.append(f"{shown(rel)!r}:1: a file name with a control character")
            continue
        if linked:
            findings.append(f"{shown(rel)}:1: a file with more than one hard link, left unread")
            continue
        if parts[0] == "drafts":
            drafts.append(rel)
            continue
        if parts[0] == "gathered":
            continue
        if parts[0] == "drains":
            text = open(path, encoding="utf-8", errors="replace").read()
            used |= set(re.findall(r"^\|\s*`(N-[^`]+)`", text, re.M))
            continue
        if "sessions" in parts[:-1]:
            if len(parts) == 3 and parts[1] == "sessions":
                reports.append((rel, path))
            else:
                findings.append(f"{shown(rel)}:1: a file below `sessions/`, where only a project's reports sit")
            continue
        name = parts[-1]
        if name == KEPT and len(parts) <= 2:
            notes.append(f"{shown(rel)}: his placed notes, kept (a record)")
            continue
        if len(parts) == 1:
            if name == "README.md":
                continue
            sheet = name.endswith(".md")
        elif len(parts) == 2 and parts[0] == "skills":
            sheet = name.endswith(".md")
        elif len(parts) == 2:
            sheet = name in PROJECT_SHEETS or PASTED.match(name) is not None
        else:
            sheet = False
        text = open(path, encoding="utf-8", errors="replace").read() if name.endswith(".md") else ""
        if sheet and len(parts) == 1 and name not in ROOT_SHEETS and not FORMAT.search(text) \
                and not re.search(r"^- `N-", text, re.M):
            sheet = False  # at the root, a file with neither a format line nor an entry is not a sheet
        if not sheet:
            findings.append(f"{shown(rel)}:1: a file that is not a sheet: it waits in `drafts/`, with an entry pointing to it")
            continue
        entries, stray, unclosed = read_sheet(text)
        if unclosed:
            findings.append(f"{shown(rel)}:{unclosed}: a comment that never closes")
        if name == "manual-notes.md" or (len(parts) == 2 and PASTED.match(name)):  # his own notes, or a colleague's he pasted: never judged, only listed
            body = [l for l in text.splitlines() if l.strip() and not l.startswith(("#", ">", "<!--"))]
            whose = "his own notes" if name == "manual-notes.md" else "a colleague's notes he pasted"
            if body:
                notes.append(f"{shown(rel)}: {len(body)} lines of {whose}, waiting for the drain")
            else:
                notes.append(f"{shown(rel)}: empty, ready for its next line")
            for e in entries:
                m = ENTRY_ID.match(e[1])
                if m and moment(m.group(1)) in ("new", "old"):
                    ids.setdefault(m.group(1), []).append(f"{shown(rel)}:{e[0]}")
            continue
        if not entries and not stray:
            notes.append(f"{shown(rel)}: empty, ready for its next line")
        park = name == "ideas.md"
        olds = [e for e in entries if ENTRY_ID.match(e[1]) and moment(ENTRY_ID.match(e[1]).group(1)) == "old"]
        shaped = FORMAT.search(text) is not None
        out = []
        for n, s in stray:
            out.append(f"{shown(rel)}:{n}: text that is not an entry: {s[:60]}")
        for e in entries:
            n, first = e[0], e[1]
            entry_lines.append(" ".join(e[1:]))
            if len(e) > 2 and not (park and len(e) <= 6):
                out.append(f"{shown(rel)}:{n}: an entry on {len(e) - 1} lines, not one")
            m = ENTRY_ID.match(first)
            kind = moment(m.group(1)) if m else None
            if not m:
                out.append(f"{shown(rel)}:{n}: an entry without its id: {first[:60]}")
            elif kind is None:
                out.append(f"{shown(rel)}:{n}: an id out of form, or naming no real moment: `{m.group(1)}`")
            elif kind == "waiting":
                notes.append(f"{shown(rel)}:{n}: `{m.group(1)}` waits for its moment, written with no clock")
            else:
                ids.setdefault(m.group(1), []).append(f"{shown(rel)}:{n}")
                if kind == "old" and ended is not None and int(m.group(1)[2:]) > ended:
                    findings.append(f"{shown(rel)}:{n}: `{m.group(1)}` of the shared sequence, written after it ended at `N-{ended}`")
                if m.group(1) in used:
                    findings.append(f"{shown(rel)}:{n}: `{m.group(1)}` taken again after a drain moved its entry")
                if kind == "new" and "".join(NEW_ID.match(m.group(1)).groups()[:2]) > soon:
                    findings.append(f"{shown(rel)}:{n}: `{m.group(1)}` later than now: local time taken for UTC, or a slip")
            if kind in ("new", "waiting") and names is not None and project(m.group(1)) not in names:
                findings.append(f"{shown(rel)}:{n}: `{m.group(1)}` names a project or course the router does not")
            if not WHO.search(e[1] if park else e[-1]):
                out.append(f"{shown(rel)}:{n}: an entry without who wrote it, the parenthesis after ` · ` at its end")
        if shaped:
            findings += out
        elif olds or park:
            if out:
                notes.append(f"{shown(rel)}: the old shape, with no format line at its top: {len(out)} lines out of form, "
                             "kept until its rewrite, which the owner confirms")
        else:
            findings.append(f"{shown(rel)}:1: a sheet without its format line at its top")
            findings += out
    for i, where in sorted(ids.items()):
        if len(where) < 2:
            continue
        if OLD_ID.match(i) and (ended is None or int(i[2:]) <= ended):
            notes.append(f"`{i}` taken {len(where)} times before the shared sequence ended: " + ", ".join(where))
        else:
            findings.append(f"{where[0]}: `{i}` taken {len(where)} times: " + ", ".join(where))
    for d in drafts:
        base = d.split(os.sep, 1)[1]
        stem = base[:-3] if base.endswith(".md") else base
        if not any(f"drafts/{base}" in t or f"drafts/{stem}" in t for t in map(urllib.parse.unquote, entry_lines)):
            findings.append(f"{shown(d)}:1: a draft that no entry points to")
    for rel, path in reports:
        m = REPORT_NAME.match(os.path.basename(rel))
        if not m:
            findings.append(f"{shown(rel)}:1: a session's report not named `<YYYY-MM-DD>-<runtime>.md`")
            continue
        try:
            day = datetime.date.fromisoformat(m.group(1))
        except ValueError:
            findings.append(f"{shown(rel)}:1: a session's report whose name's date is not a date")
            continue
        if day > today:
            findings.append(f"{shown(rel)}:1: a session's report dated in the future")
            continue
        if method is not None and day > method:
            findings.append(f"{shown(rel)}:1: a session's report written after the project method of {method}: "
                            "the plan keeps its memory instead, `memory.md` beside it")
        items, settled, in_curation, plan = [], set(), False, None
        body = re.sub(r"<!--.*?(?:-->|\Z)", "", open(path, encoding="utf-8", errors="replace").read(), flags=re.S)
        for line in body.splitlines():  # a comment, such as the template's form of the curation, is not read
            if CURATED.match(line):
                in_curation = True
            elif line.startswith("## "):
                in_curation = False
            mp = PLAN.match(line)
            if mp and plan is None and not in_curation:
                plan = mp.group(1)
            mi = ITEM.match(line)
            if mi:
                items.append(int(mi.group(1)))
            ms = SETTLED.match(line)
            if ms and in_curation:
                settled.add(int(ms.group(1)))
        state, where = plan_state(inbox, plan)
        if state == "outside":
            findings.append(f"{shown(rel)}:1: its `Plan:` line names no plan in the office, `{shown(where)[:80]}`: "
                            "a report names `00-09_System/02_Office/<name>.md`, or none")
        open_items = [p for p in items if p not in settled]
        if not open_items:
            continue
        age = (today - day).days
        listed = "P" + ", P".join(map(str, open_items))
        if state == "open":
            notes.append(f"{shown(rel)}: {listed} wait for its plan's close, `{where}`")
        elif state == "closed":
            findings.append(f"{shown(rel)}:1: {listed} not settled, and its plan, `{where}`, has left the office: "
                            "a plan's close curates its reports before it moves")
        elif age > WAIT_DAYS:
            findings.append(f"{shown(rel)}:1: {listed} not settled by any curation, {age} days after its date")
        else:
            notes.append(f"{shown(rel)}: {listed} not yet curated")
    if stats is not None:
        stats["ids"] = len(ids)
    if names is not None:
        for d in sorted(os.listdir(inbox)):
            full = os.path.join(inbox, d)
            if (os.path.isdir(full) and not os.path.islink(full) and d not in LANES and not private(d)
                    and not d.startswith(".") and d not in skip and d not in names):
                findings.append(f"{shown(d)}/:1: a folder no project or course is called")
    return findings, notes


def id_findings(inbox, skip=(), now=None):
    """(findings, listed, count): the findings and the listed lines about ids alone, each beginning
    with its id, and how many ids the sheets hold; what the audit harness's `ids` check reads."""
    stats = {}
    findings, notes = check(inbox, skip=skip, now=now, stats=stats)
    return ([f for f in findings if f.split(": ", 1)[-1].startswith("`N-")],
            [n for n in notes if n.startswith("`N-")], stats["ids"])


def selftest():
    passed = failed = 0

    def probe(ok, what):
        nonlocal passed, failed
        if ok:
            passed += 1
        else:
            failed += 1
            print("selftest FAIL:", what)

    def write(root, rel, text):
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    head = ("# A sheet\n\n<!-- why: a test.\nIt spans two lines. -->\n\n"
            "Format: `` - `N-<YYMMDD-HHMM>` <one line> · (<who>) ``.\n\n")
    now = datetime.datetime(2026, 10, 20, 12, 0, tzinfo=datetime.timezone.utc)

    def clean(root):
        write(root, "README.md", "# The inbox\n\nThe shared sequence ended at `N-300`.\n")
        write(root, "owner.md", head + "- `N-261001-1524-proj` una idea suya · (Claude via Cowork)\n- `N-12` an old one · (Owner, 2026-09-05)\n")
        write(root, "agents.md", "﻿" + head + "- `N-261001-1530-proj` a crossed thing, see `drafts/letter.md` · (Claude Code (Opus 5.5)) ^a1b2c3\n"
              "- `N-261001-1530b-proj` a second in that minute, the [[drafts/note-two]] one · (Claude Code)\n"
              "- `N-261002-?-proj` written with no clock · (Cowork)\n\n```\n- `N-261001-1524-proj` an example in a fence\n```\n")
        write(root, "manual-notes.md", "Una nota suya, en prosa, sin id.\n\nOtra más.\n")
        write(root, "proj/ana-notes.md", "A colleague's analysis, pasted whole, no id and no who.\n\n- a list item with no id\n")
        write(root, "proj/notes.md", "---\ntags: [proj]\n---\n" + head + "- `N-261002-0800-proj` on proj · [project: proj] · (Cowork)\n")
        write(root, "proj/ideas.md", head + "- `N-261003-0900-proj` an rnd idea · waits: the master · (rnd)\n  problem: x\n  goes away: y\n  smallest test: z\n  cost: w\n")
        write(root, "proj/sessions/2026-10-01-claude-code.md", "# proj: a report\n\n## Proposed\n\n### P1 — x\n\n### P2 — y\n\n"
              "## Curated at the close (2026-10-01 18:00 UTC)\n\n- P1 → D1 · «sí»\n- P2 → left for the weekly drain: `N-261001-1800-proj` on proj's notes\n")
        write(root, "proj/sessions/2026-10-01-claude-code-b.md", "# proj: a report\n\n### P1 — z\n\n## Curated at the weekly drain of 2026-10-05\n\n- P1 → dropped: done\n")
        write(root, "proj/sessions/2026-10-19-cowork.md", "# proj: a report\n\n### P1 — y\n")
        write(root, "drafts/letter.md", "a draft\n")
        write(root, "drafts/note-two.md", "another\n")
        write(root, "drafts/.keep", "")
        write(root, "gathered/2026-10-01-x.md", "# x\n\nNot a sheet: anything here.\n")
        write(root, "drains/2026-10-05-weekly.md", "# The drain\n\n| Entry | Went to |\n|---|---|\n| `N-261001-0700-proj`, agents.md | a plan |\n")
        write(root, "skills/triage.md", head + "- `N-261004-1000-proj` the drain forgot a park · (Claude Code)\n")
        write(root, "mailbox-open.md", "### [open] an old entry\n\nprose\n")
        write(root, "Config/machines.md", "- planted: never read, no id, no who\n")
        write(root, "proj/config/x.md", "- planted\n")
        write(root, "CONFIGURATION/x.md", "- planted\n")
        write(root, "44_Finance/x.md", "- planted\n")
        write(root, "denylist.txt", "- planted\n")
        write(root, "denylist.md", "- planted: a sheet by its name, never read\n")
        write(root, ".env.md", "- planted: never read\n")

    with tempfile.TemporaryDirectory() as tmp:
        clean(tmp)
        f, notes = check(tmp, names={"proj"}, now=now)
        probe(not f, f"silent on a clean inbox, got {f}")
        probe(any("his own notes" in n for n in notes), "lists his own notes")
        probe(any("proj/ana-notes.md: 2 lines of a colleague's notes he pasted" in n for n in notes),
              f"lists a colleague's notes he pasted, never judged: {notes}")
        probe(any("2026-10-19-cowork.md: P1 not yet curated" in n for n in notes), f"lists a report not yet curated: {notes}")
        probe(any("waits for its moment" in n for n in notes), "lists an id written with no clock")
        probe(not any(x in " ".join(f + notes) for x in ("Config", "config/", "CONFIGURATION", "44_Finance", "denylist", ".env")),
              "never reads a private folder, a denylist or an .env")

    def sheet(body):
        return head + body

    cases = [
        ("an entry on two lines", "proj/notes.md", sheet("- `N-261002-0800-proj` first line\n  continued · (Cowork)\n"), "on 2 lines"),
        ("a park's idea past rnd's four lines", "proj/ideas.md",
         head + "- `N-261003-0900-proj` x · waits: y · (rnd)\n  a\n  b\n  c\n  d\n  e\n", "on 6 lines"),
        ("an entry without its id", "proj/notes.md", sheet("- no id here · (Cowork)\n"), "without its id"),
        ("an id out of form", "proj/notes.md", sheet("- `N-261002-080-proj` short · (Cowork)\n"), "out of form"),
        ("an id without its project", "proj/notes.md", sheet("- `N-261002-0800` x · (Cowork)\n"), "out of form"),
        ("an id naming no project on the router", "proj/notes.md", sheet("- `N-261002-0800-elsewhere` x · (Cowork)\n"),
         "names a project or course the router does not"),
        ("an id with three letters", "proj/notes.md", sheet("- `N-261002-0800abc-proj` x · (Cowork)\n"), "out of form"),
        ("an id naming no real moment", "proj/notes.md", sheet("- `N-261332-2575-proj` month 13 · (Cowork)\n"), "out of form"),
        ("an entry without who", "proj/notes.md", sheet("- `N-261002-0800-proj` nobody wrote this\n"), "without who"),
        ("a final parenthesis that is not who", "proj/notes.md", sheet("- `N-261002-0800-proj` see the note (line 3)\n"), "without who"),
        ("a new id taken twice on two sheets", "proj/notes.md", sheet("- `N-261001-1524-proj` the same id · (Cowork)\n"), "`N-261001-1524-proj` taken 2 times"),
        ("a new id taken twice on one sheet", "proj/notes.md", sheet("- `N-261002-0800-proj` a · (Cowork)\n- `N-261002-0800-proj` b · (Cowork)\n"), "taken 2 times"),
        ("an old id after the sequence ended", "proj/notes.md", sheet("- `N-301` after the end · (Cowork)\n"), "written after it ended"),
        ("an old id after the end, taken twice", "proj/notes.md", sheet("- `N-301` a · (Cowork)\n- `N-301` b · (Cowork)\n"), "`N-301` taken 2 times"),
        ("an id taken again after a drain", "proj/notes.md", sheet("- `N-261001-0700-proj` again · (Cowork)\n"), "taken again after a drain"),
        ("an id later than now", "proj/notes.md", sheet("- `N-261020-1300-proj` an hour ahead · (Cowork)\n"), "later than now"),
        ("a rule above entries, which is no frontmatter", "proj/notes.md",
         "---\n- `N-261002-0800-proj` hidden · (Cowork)\n- `N-261002-0800-proj` again · (Cowork)\n---\n" + head, "taken 2 times"),
        ("a new sheet without its format line", "proj/notes.md", "# proj\n\n- `N-261002-0800-proj` x · (Cowork)\n", "without its format line"),
        ("a section after the first entry", "proj/notes.md", sheet("- `N-261002-0800-proj` x · (Cowork)\n\n## What I found\n"), "not an entry"),
        ("a why-comment that never closes", "proj/notes.md", "# p\n\n<!-- why: lost\n\nFormat: x\n\n- `N-261001-1524-proj` hidden · (Cowork)\n", "never closes"),
        ("a comment that never closes still counts its ids", "proj/notes.md", "# p\n\n<!-- why: lost\n\nFormat: x\n\n- `N-261001-1524-proj` hidden · (Cowork)\n", "`N-261001-1524-proj` taken 2 times"),
        ("a file at the root that is not a sheet", "cover-letter.md", "Dear Professor,\n", "not a sheet"),
        ("a file in a project folder that is not a sheet", "proj/nota-de-voz.m4a", "audio", "not a sheet"),
        ("a README in a project folder", "proj/README.md", "# proj\n", "not a sheet"),
        ("a file whose name only starts like a colleague's notes", "proj/notes-old.md", "x\n", "not a sheet"),
        ("a colleague's notes below a project's folder", "proj/sub/ana-notes.md", "x\n", "not a sheet"),
        ("a draft that no entry points to", "drafts/orphan.md", "x\n", "no entry points to"),
        ("a report misnamed", "proj/sessions/claude-code.md", "### P1 — x\n", "not named"),
        ("a report below sessions/", "proj/sessions/2026-10/2026-10-01-claude-code.md", "### P1 — x\n", "below `sessions/`"),
        ("a report with an impossible date", "proj/sessions/2026-02-30-cowork.md", "### P1 — x\n", "not a date"),
        ("a report dated in the future", "proj/sessions/2026-12-01-cowork.md", "### P1 — x\n", "in the future"),
        ("a settled line outside any curation", "proj/sessions/2026-10-03-cowork.md",
         "### P1 — x\n\n- P1 → written under the proposal\n", "P1 not settled"),
        ("a report's item unsettled past a week", "proj/sessions/2026-10-02-cowork.md", "### P1 — x\n\n### P2 — y\n\n## Curated at the close\n\n- P1 → D2\n", "P2 not settled"),
        ("an unknown folder", "nowhere/notes.md", sheet("- `N-261003-0900-proj` x · (Cowork)\n"), "no project or course"),
        ("a name with a control character", "proj/bad\nname.md", "x\n", "control character"),
    ]
    for what, rel, text, expect in cases:
        with tempfile.TemporaryDirectory() as tmp:
            clean(tmp)
            write(tmp, rel, text)
            try:
                f, _ = check(tmp, names={"proj"}, now=now)
            except Exception as e:  # noqa: BLE001 - a crash is a failure of the probe
                f = [f"crash: {e!r}"]
            probe(any(expect in x for x in f), f"reports {what}: got {f}")

    with tempfile.TemporaryDirectory() as tmp:
        clean(tmp)
        write(tmp, "other/notes.md", head)
        write(tmp, "other/manual-notes.md", "\n")
        f, notes = check(tmp, names={"proj", "other"}, now=now)
        probe(not any("other/" in x for x in f) and sum("other/" in n and "ready for its next line" in n for n in notes) == 2,
              f"keeps a sheet a drain emptied, listed as ready: {f} {notes}")

    with tempfile.TemporaryDirectory() as tmp:
        clean(tmp)
        write(tmp, "nowhere/notes.md", sheet("- `N-261001-1524-proj` the same id · (Cowork)\n- no id here · (Cowork)\n"))
        found, listed, count = id_findings(tmp, now=now)
        probe(len(found) == 1 and found[0].split(": ", 1)[1].startswith("`N-261001-1524-proj` taken 2 times") and count == 7,
              f"gives the harness the findings about ids alone: {found} {listed} {count}")

    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
        clean(tmp)
        write(outside, "Config/hosts.md", "Format: x\n\n- `N-261001-1600-proj` planted outside · (Cowork)\n\nsecret-host-9 stray\n")
        os.symlink(outside, os.path.join(tmp, "linked"))
        os.symlink(os.path.join(outside, "Config", "hosts.md"), os.path.join(tmp, "linked.md"))
        os.link(os.path.join(outside, "Config", "hosts.md"), os.path.join(tmp, "proj", "hosts.md"))
        f, notes = check(tmp, names={"proj", "linked"}, now=now)
        probe(not any("secret-host-9" in x or "planted outside" in x for x in f + notes), f"reads nothing a link leads to: {f}")
        probe(any("more than one hard link" in x for x in f), f"reports a hard link without reading it: {f}")

    with tempfile.TemporaryDirectory() as tmp:
        clean(tmp)
        write(tmp, "old/notes.md", "# old\n\n> **Kind: Queue.** an old header.\n\n- `N-14` an old entry\n  on two lines · (Owner, 2026-09-05)\n- `N-12` the old id again · (Owner, 2026-09-05)\n")
        write(tmp, "Nexus/ideas.md", "---\ntags: [x]\n---\n# a park\n\n- **An idea** in the old shape\n  with prose\n\nMore prose.\n")
        f, notes = check(tmp, names={"proj", "old", "Nexus"}, now=now)
        probe(any("old/notes.md: the old shape" in n for n in notes) and any("Nexus/ideas.md: the old shape" in n for n in notes),
              f"lists an old sheet and an old park: {notes}")
        probe(any("`N-12` taken 2 times before the shared sequence ended" in n for n in notes) and not f,
              f"lists an old id taken twice before the end: {f} {notes}")

    with tempfile.TemporaryDirectory() as tmp:
        inbox = os.path.join(tmp, "NEXUS", "00-09_System", "01_Inbox")
        clean(inbox)
        write(tmp, "NEXUS/00-09_System/02_Office/riego.md", "# a plan\n")
        report = "proj/sessions/2026-10-01-cowork.md"
        write(inbox, report, "# proj: a report\n\n- **Plan:** `00-09_System/02_Office/riego.md`\n\n### P1 — x\n")
        f, notes = check(inbox, names={"proj"}, now=now)
        probe(not f and any("2026-10-01-cowork.md: P1 wait for its plan's close" in n for n in notes),
              f"a report whose plan is in the office waits for its close, however old: {f} {notes}")
        write(inbox, report, "# proj: a report\n\n- **Plan:** `00-09_System/02_Office/riego.md`, its step 3\n\n### P1 — x\n")
        f, notes = check(inbox, names={"proj"}, now=now)
        probe(not f and any("P1 wait for its plan's close" in n for n in notes), f"reads a plan line with words after the path: {f}")
        write(inbox, "proj/sessions/2026-10-19-cowork.md", "# proj: a report\n\n- **Plan:** `00-09_System/02_Office/gone.md`\n\n### P1 — y\n")
        f, notes = check(inbox, names={"proj"}, now=now)
        probe(any("2026-10-19-cowork.md:1: P1 not settled, and its plan" in x for x in f),
              f"reports a report whose plan has left the office, however new: {f}")
        write(inbox, "proj/sessions/2026-10-19-cowork.md", "# proj: a report\n\n- **Plan:** `00-09_System/02_Office/gone.md`\n\n### P1 — y\n\n"
              "## Curated at the plan's close (2026-10-19 10:00 UTC)\n\n- P1 → D3 · «sí»\n")
        f, notes = check(inbox, names={"proj"}, now=now)
        probe(not f, f"is silent on a report its plan's close settled: {f}")
        write(inbox, "proj/sessions/2026-10-19-cowork.md", "# proj: a report\n\n- **Plan:** `00-09_System/02_Office/gone.md`\n\n### P1 — y\n\n"
              "<!-- the curation's form:\n## Curated at the plan's close (<HH:MM> UTC)\n\n- P1 → <its place>\n-->\n")
        f, notes = check(inbox, names={"proj"}, now=now)
        probe(any("2026-10-19-cowork.md:1: P1 not settled" in x for x in f), f"reads no curation inside a comment: {f}")
        for bad in ("`../../secret.md`", "`40-49_Projects/46_Home/huerto/nexus/plan.md`", "`00-09_System/02_Office/riego/now.md`",
                    "<the plan it works under>", "`/etc/passwd`", "`00-09_System/02_Office/denylist.md`",
                    "`00-09_System/02_Office/riego.md/now.md`"):
            write(inbox, "proj/sessions/2026-10-19-cowork.md", "# proj: a report\n\n- **Plan:** " + bad + "\n\n### P1 — y\n")
            f, notes = check(inbox, names={"proj"}, now=now)
            probe(any("names no plan in the office" in x for x in f) and not any("2026-10-19-cowork.md: P1 wait" in n for n in notes),
                  f"reports a plan line that is no office plan's, {bad}: {f}")
        write(inbox, "proj/sessions/2026-10-19-cowork.md", "# proj: a report\n\n### P1 — y\n")
        write(inbox, "proj/sessions/2026-10-02-cowork.md", "# proj: a report\n\n- **Plan:** none\n\n### P1 — x\n")
        f, notes = check(inbox, names={"proj"}, now=now)
        probe(any("2026-10-02-cowork.md:1: P1 not settled by any curation" in x for x in f)
              and not any("2026-10-02-cowork.md:1: its `Plan:` line" in x for x in f), f"a report that names no plan waits a week: {f}")
        os.remove(os.path.join(inbox, "proj/sessions/2026-10-02-cowork.md"))
        office = os.path.join(tmp, "NEXUS", "00-09_System", "02_Office")
        os.rename(office, office + "-real")
        os.symlink(office + "-real", office)
        f, notes = check(inbox, names={"proj"}, now=now)
        probe(any("names no plan in the office" in x for x in f), f"follows no link to the office: {f}")

    with tempfile.TemporaryDirectory() as tmp:  # the project method: a report after it is reported, one before it waits
        clean(tmp)
        f, notes = check(tmp, names={"proj"}, now=now, method=METHOD)
        probe(any("2026-10-19-cowork.md:1: a session's report written after the project method" in x for x in f)
              and not any("2026-10-01-claude-code.md:1: a session's report written after" in x for x in f),
              f"reports a session's report written after the project method, and only it: {f}")

    with tempfile.TemporaryDirectory() as tmp:
        write(tmp, "PINNED.md", "**Names.** Projects: proj, Nexus. Courses: added with their boxes. Where: `MAP.md`.\n")
        inbox = os.path.join(tmp, "a", "b")
        clean(inbox)
        probe(router_names(inbox) == {"proj", "Nexus"}, f"reads the router's names: {router_names(inbox)}")

    print(f"selftest: {passed} passed, {failed} failed")
    return 1 if failed else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--inbox", default=os.path.join("NEXUS", "00-09_System", "01_Inbox"), help="the inbox's folder")
    ap.add_argument("--names", help="the projects' and courses' names, comma-separated; by default, the router's Names line")
    ap.add_argument("--skip", default="", help="files or folders to leave out, comma-separated")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    try:
        if a.selftest:
            return selftest()
        if not os.path.isdir(a.inbox):
            print(f"could not run: no inbox at {a.inbox}")
            return 2
        names = router_names(a.inbox) if a.names is None else {n.strip() for n in a.names.split(",") if n.strip()}
        skip = [s.strip() for s in a.skip.split(",") if s.strip()]
        findings, notes = check(a.inbox, names, skip, method=METHOD)
    except Exception as e:  # noqa: BLE001 - a crash is "could not run", never a finding
        print(f"could not run: {e!r}")
        return 2
    for n in notes:
        print("waiting:", n)
    for f in findings:
        print("finding:", f)
    if names is None:
        print("note: no router's names were found, so the folders were not checked against them")
    print(f"{len(findings)} findings, {len(notes)} waiting")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
