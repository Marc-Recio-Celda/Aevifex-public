#!/usr/bin/env python3
"""A plan's page files: the one way a session reads and writes them, and the fold the app serves.

    python3 plan_page.py init    <folder> --from <file>
    python3 plan_page.py get     <folder> <path>
    python3 plan_page.py query   <folder> <collection> [--where field=value]...
    python3 plan_page.py unread  <folder>
    python3 plan_page.py write   <folder> --ops <file>
    python3 plan_page.py export  <folder>
    python3 plan_page.py import  <export> <folder> [--plan <id>] [--write]
    python3 plan_page.py check   [<folder>] [--plan <the plan's file>]

<folder> is a plan's own folder; its page lives in `<folder>/page/`, four files and nothing else:
`plan.json` (the plan's document, rewritten whole), and three records a line is only added to:
`asks.jsonl` and `changes.jsonl`, a session's, through this tool; `answers.jsonl`, the app's, at his press.
A line is one JSON object, `{"n", "at", "by", "op", "path", "data", "call"?, "of"?, "src"?}`, ended by a
newline. `n` is one count across the four files; a document's version is the `n` of the last write that
touched it. The documents are the fold of the records' lines in the order of `n`, over `plan.json`.

Every reader takes the plan's lock shared (`flock` on the `page/` folder, opened anew at each call), every
writer exclusive, five seconds at most. A call of more than one write is first written whole to a journal,
`page/pending.json`: every reader counts what it holds, the next session's write finishes it. A last line
without its newline counts if it parses as a line, and is otherwise a fragment its own file's next writer
ends with a newline. The form is the design's: `interface-p13/architecture.md`, «Added on 2026-12-11»,
its corrections and its nine points.

It names no project, person or path: every folder comes from its arguments. The engine of the interface
loads it by its path and calls `fold`, `token_files` and `press` (`interface/model/plan_pages.py`).

Exit status: 0 done, or nothing found; 1 refused, or something found (`unread`, `check`); 2 could not run
(no such folder, unreadable arguments, the lock not had in five seconds), which is never a pass. Its planted
faults are `tools/tests/test_plan_page.sh`.
"""

import argparse
import copy
import fcntl
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

STORE = 1
PLAN = "plan.json"
RECORDS = ("asks.jsonl", "changes.jsonl", "answers.jsonl")
SESSION_FILES = ("asks.jsonl", "changes.jsonl")
JOURNAL = "pending.json"
TEMPS = ("plan.json.tmp", "pending.json.tmp")
KNOWN = (PLAN,) + RECORDS + (JOURNAL,) + TEMPS
LOCK_WAIT = 5.0
LINE_MAX = 256 * 1024
TEXT_MAX = 20000
WORD_MAX = 200
AHEAD = timedelta(minutes=5)
BYS = ("session", "page", "import")
OPS = ("set", "update", "answer", "undo", "note")
WRITERS = {"asks.jsonl": ("session", "import"), "changes.jsonl": ("session", "import"),
           "answers.jsonl": ("page", "import")}
VERDICTS = ("ok", "ko", "opt")
PLAN_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
NOTE_ID = re.compile(r"^[a-z0-9]{20}$")
PATH = re.compile(r"^(plans|asks|notes|changes|reviews|meta)/([^/]+)$")
STEP_ROW = re.compile(r"^[0-9][0-9A-Za-z.]*$")


class CouldNotRun(Exception):
    """The plan's files could not be read or locked: never a pass (exit 2; the engine's 503)."""


class Refused(Exception):
    """A write the form or the document's state refuses. `current` is the document as it stands, or None;
    `status` is the engine's answer for it: 409 by a document's state, 400 out of shape, 404 no such thing."""

    def __init__(self, why, current=None, status=409, path=None):
        super().__init__(why)
        self.why, self.current, self.status, self.path = why, current, status, path


def now_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _crash(point):
    """A test's way to stop a call by hand at a named point (`PLAN_PAGE_TEST_CRASH`), as a crash would."""
    if os.environ.get("PLAN_PAGE_TEST_CRASH") == point:
        os._exit(70)


# ---------- the lock ----------

class _Lock:
    """`flock` on the `page/` folder, opened anew at each call: the lock belongs to the open, so two calls in
    one process exclude each other too. Shared for a reader, exclusive for a writer; `LOCK_WAIT` seconds."""

    def __init__(self, page, shared=False, wait=None):
        self.page, self.shared = Path(page), shared
        self.wait = LOCK_WAIT if wait is None else wait
        self.fd = None

    def __enter__(self):
        try:
            self.fd = os.open(self.page, os.O_RDONLY | os.O_DIRECTORY)
        except OSError as e:
            raise CouldNotRun(f"no page folder at {self.page}: {e.strerror}") from None
        mode = fcntl.LOCK_SH if self.shared else fcntl.LOCK_EX
        deadline = time.monotonic() + self.wait
        while True:
            try:
                fcntl.flock(self.fd, mode | fcntl.LOCK_NB)
                return self
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    os.close(self.fd)
                    self.fd = None
                    raise CouldNotRun(f"the plan's lock was not had in {self.wait:g} s") from None
                time.sleep(0.02)

    def __exit__(self, *exc):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        return False


def lock(page, shared=False, wait=None):
    return _Lock(page, shared, wait)


# ---------- reading ----------

def parse_line(raw):
    """A line of the store as a dict, or None when it is not one. `raw` is bytes or str, without its newline."""
    try:
        rec = json.loads(raw if isinstance(raw, str) else raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(rec, dict):
        return None
    n = rec.get("n")
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        return None
    if not isinstance(rec.get("at"), str) or rec.get("by") not in BYS or rec.get("op") not in OPS:
        return None
    if not isinstance(rec.get("path"), str) or not PATH.match(rec["path"]):
        return None
    if rec["op"] != "undo" and not isinstance(rec.get("data"), dict):
        return None
    if "data" in rec and rec["data"] is not None and not isinstance(rec["data"], dict):
        return None
    return rec


def _stray_n(raw):
    """The `n` of a line out of shape that still names one, so that it is never given again."""
    try:
        rec = json.loads(raw if isinstance(raw, str) else raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    n = rec.get("n") if isinstance(rec, dict) else None
    return n if isinstance(n, int) and not isinstance(n, bool) else None


def _parse_env(env):
    if not isinstance(env, dict) or env.get("store") != STORE or not isinstance(env.get("data"), dict):
        return None
    n = env.get("n")
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        return None
    if not isinstance(env.get("id"), str) or not PLAN_ID.match(env["id"]) or not isinstance(env.get("at"), str):
        return None
    return env


class Store:
    """The page's files as read: `env` (plan.json, or the journal's newer one), each record's lines (the
    journal's counted), the faults named, the last lines cut short, the journal, and every `n` used."""

    def __init__(self):
        self.env = None
        self.lines = {f: [] for f in RECORDS}
        self.faults = []
        self.fragments = []
        self.journal = None
        self.journal_fault = None
        self.used = set()
        self.order = {f: [] for f in RECORDS}

    @property
    def plan_id(self):
        return self.env["id"] if self.env else None

    def max_n(self):
        return max(self.used, default=0)


def _read_record(page, name, store):
    p = Path(page) / name
    try:
        raw = p.read_bytes()
    except FileNotFoundError:
        return
    except OSError as e:
        raise CouldNotRun(f"{name}: {e.strerror}") from None
    parts = raw.split(b"\n")
    tail = parts.pop()
    for i, part in enumerate(parts, 1):
        rec = parse_line(part)
        if rec is None:
            store.faults.append(f"{name}, line {i}: out of shape, skipped")
            stray = _stray_n(part)
            if stray is not None:
                store.used.add(stray)
            continue
        store.lines[name].append(rec)
        store.order[name].append(rec["n"])
        store.used.add(rec["n"])
    if tail:
        rec = parse_line(tail)
        if rec is None:
            store.fragments.append(f"{name}, line {len(parts) + 1}: a last line cut short, not counted")
        else:
            store.lines[name].append(rec)
            store.order[name].append(rec["n"])
            store.used.add(rec["n"])


def read_journal(page):
    """The journal left by a call, as `(journal, fault)`: `(None, None)` when there is none."""
    p = Path(page) / JOURNAL
    try:
        raw = p.read_bytes()
    except FileNotFoundError:
        return None, None
    except OSError as e:
        raise CouldNotRun(f"{JOURNAL}: {e.strerror}") from None
    bad = (None, f"{JOURNAL}: a journal that does not parse; every write is refused until a hand takes it out")
    try:
        j = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return bad
    if not isinstance(j, dict) or j.get("store") != STORE or not isinstance(j.get("call"), int):
        return bad
    lines = j.get("lines")
    if not isinstance(lines, dict) or any(k not in RECORDS or not isinstance(v, list) for k, v in lines.items()):
        return bad
    parsed = {}
    for k, v in lines.items():
        parsed[k] = []
        for s in v:
            rec = parse_line(s) if isinstance(s, str) else None
            if rec is None:
                return bad
            parsed[k].append((s, rec))
    if j.get("plan") is not None and _parse_env(j["plan"]) is None:
        return bad
    j["parsed"] = parsed
    return j, None


def read_store(page):
    """The page's files, read without the lock: the caller holds it."""
    page = Path(page)
    store = Store()
    try:
        raw = (page / PLAN).read_bytes()
        env = _parse_env(json.loads(raw.decode("utf-8")))
        if env is None:
            store.faults.append(f"{PLAN}: out of shape")
        store.env = env
    except FileNotFoundError:
        store.faults.append(f"{PLAN}: missing")
    except (ValueError, UnicodeDecodeError):
        store.faults.append(f"{PLAN}: does not parse")
    except OSError as e:
        raise CouldNotRun(f"{PLAN}: {e.strerror}") from None
    if store.env:
        store.used.add(store.env["n"])
    for name in RECORDS:
        _read_record(page, name, store)
    j, fault = read_journal(page)
    store.journal, store.journal_fault = j, fault
    if fault:
        store.faults.append(fault)
    if j:
        for name, entries in j["parsed"].items():
            have = set(store.order[name])
            for _s, rec in entries:
                if rec["n"] not in have:
                    store.lines[name].append(rec)
                    store.used.add(rec["n"])
        if j.get("plan") and (store.env is None or j["plan"]["n"] > store.env["n"]):
            store.env = j["plan"]
            store.used.add(j["plan"]["n"])
    return store


# ---------- the fold ----------

def merge(old, new):
    """The contract's update: an object merges into the one there, anything else (an array, a null) replaces."""
    out = dict(old)
    for k, v in new.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def apply(docs, rec, plan_id):
    """One line applied to the documents; a fault's words when it cannot be, and the documents unchanged."""
    path, op, data = rec["path"], rec["op"], rec.get("data") or {}
    if path.startswith("plans/") or path.startswith("reviews/") or path.startswith("meta/"):
        return f"n {rec['n']}: {path} is no record's document, skipped"
    doc = docs.get(path)
    if op in ("set", "note"):
        if doc is not None:
            return f"n {rec['n']}: a second set of {path}, skipped"
        if op == "set":
            body = copy.deepcopy(data)
        else:
            body = {"v": 1, "plan": plan_id, "step": data.get("step"), "text": data.get("text"), "at": rec["at"]}
            for k in ("about", "ask"):
                if data.get(k) is not None:
                    body[k] = data[k]
        docs[path] = {"data": body, "version": rec["n"], "updatedAt": rec["at"]}
        return None
    if doc is None:
        return f"n {rec['n']}: {op} of {path}, which does not exist, skipped"
    if op == "update":
        body = merge(doc["data"], data)
    elif op == "answer":
        body = dict(doc["data"], state="answered",
                    answer={"verdict": data.get("verdict"), "word": data.get("word"), "note": data.get("note"),
                            "at": rec["at"]})
    else:  # undo
        body = dict(doc["data"], state="open", answer=None)
    docs[path] = {"data": body, "version": rec["n"], "updatedAt": rec["at"]}
    return None


def fold_store(store):
    """The documents of a store read, `{path: {data, version, updatedAt}}`, and the faults named: the records'
    lines in the order of `n`, never of the files, each applied to its document over `plan.json`."""
    docs = {}
    faults = list(store.faults)
    seen = set()
    if store.env:
        docs[f"plans/{store.env['id']}"] = {"data": copy.deepcopy(store.env["data"]), "version": store.env["n"],
                                            "updatedAt": store.env["at"]}
        seen.add(store.env["n"])
    entries = sorted((rec["n"], RECORDS.index(name), i, rec)
                     for name in RECORDS for i, rec in enumerate(store.lines[name]))
    for n, _f, _i, rec in entries:
        if n in seen:
            faults.append(f"n {n} used twice, the second skipped")
            continue
        seen.add(n)
        fault = apply(docs, rec, store.plan_id)
        if fault:
            faults.append(fault)
    return docs, faults


def fold(folder, held=False, wait=None):
    """The plan's documents and faults. A reader takes the lock shared; a caller that already holds it says so
    (`held=True`) and none is taken: on this machine a process that holds it exclusive is refused a new ask."""
    page = Path(folder) / "page"
    if held:
        return fold_store(read_store(page))
    with lock(page, shared=True, wait=wait):
        return fold_store(read_store(page))


def token_files(folder):
    """The names whose sizes and times make a plan's token: its four files, the journal with them."""
    return (PLAN,) + RECORDS + (JOURNAL,)


# ---------- writing ----------

def _fsync_dir(page):
    try:
        fd = os.open(page, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass


def _append(page, name, lines):
    """Lines added at a file's end in one write, flushed."""
    if not lines:
        return
    data = "".join(line + "\n" for line in lines).encode("utf-8")
    fd = os.open(Path(page) / name, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)


def _replace(page, name, tmp, obj):
    """A file written to its fixed temporary, flushed, then renamed over the old one."""
    t = Path(page) / tmp
    with open(t, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(obj, ensure_ascii=False, sort_keys=True))
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(t, Path(page) / name)
    _fsync_dir(page)


def end_fragments(page, names):
    """Each of the writer's own files that ends without its newline is given one: from then on its last line
    is a line like any other, counted if it parses, skipped and named if not."""
    for name in names:
        p = Path(page) / name
        try:
            size = p.stat().st_size
        except FileNotFoundError:
            continue
        if size == 0:
            continue
        with open(p, "rb") as fh:
            fh.seek(size - 1)
            last = fh.read(1)
        if last != b"\n":
            fd = os.open(p, os.O_WRONLY | os.O_APPEND)
            try:
                os.write(fd, b"\n")
                os.fsync(fd)
            finally:
                os.close(fd)


def finish_journal(page, journal):
    """A call left by a crash after its journal, finished: each line its file lacks added, the plan written
    when the journal's is newer, the journal taken away."""
    page = Path(page)
    for name, entries in journal["parsed"].items():
        have = set()
        p = page / name
        if p.exists():
            for part in p.read_bytes().split(b"\n"):
                rec = parse_line(part) if part else None
                if rec:
                    have.add(rec["n"])
        _append(page, name, [s for s, rec in entries if rec["n"] not in have])
    if journal.get("plan"):
        cur = None
        try:
            cur = _parse_env(json.loads((page / PLAN).read_text(encoding="utf-8")))
        except (OSError, ValueError):
            cur = None
        if cur is None or journal["plan"]["n"] > cur["n"]:
            _replace(page, PLAN, TEMPS[0], journal["plan"])
    os.unlink(page / JOURNAL)
    _fsync_dir(page)


def _line(rec):
    s = json.dumps(rec, ensure_ascii=False, sort_keys=True)
    if len(s.encode("utf-8")) + 1 > LINE_MAX:
        raise Refused(f"{rec['path']}: a line over {LINE_MAX // 1024} KiB", status=400, path=rec["path"])
    return s


def _ask_ids(plan_id):
    return re.compile(rf"^{re.escape(plan_id)}-[ah][0-9]{{2,}}$")


def _change_ids(plan_id):
    return re.compile(rf"^{re.escape(plan_id)}-c-[0-9]{{8}}-[0-9]{{4}}b?$")


def check_op(i, op, docs, before, plan_id):
    """One op of a session's call against «Who writes what»; raises Refused with the document as it stands."""
    if not isinstance(op, dict):
        raise Refused(f"op {i}: not an object", status=400)
    kind, path, data = op.get("op"), op.get("path"), op.get("data")
    where = f"op {i} ({path})"
    if kind not in ("set", "update"):
        raise Refused(f"{where}: {kind!r} is no op of a session's: set or update, and nothing deletes", status=400,
                      path=path)
    m = PATH.match(path) if isinstance(path, str) else None
    if not m:
        raise Refused(f"{where}: not a document's path", status=400, path=path)
    if not isinstance(data, dict):
        raise Refused(f"{where}: its data is not an object", status=400, path=path)
    coll, ident = m.group(1), m.group(2)
    if coll in ("reviews", "meta"):
        raise Refused(f"{where}: {coll} are his marks, the app's alone", path=path)
    if coll == "plans" and ident != plan_id:
        raise Refused(f"{where}: not this plan's id ({plan_id})", status=400, path=path)
    if coll == "asks" and not _ask_ids(plan_id).match(ident):
        raise Refused(f"{where}: an ask's id is {plan_id}-aNN or {plan_id}-hNN", status=400, path=path)
    if coll == "changes" and not _change_ids(plan_id).match(ident):
        raise Refused(f"{where}: a change's id is {plan_id}-c-<yyyymmdd>-<hhmm>, b for a second in a minute",
                      status=400, path=path)
    if coll == "notes" and not NOTE_ID.match(ident):
        raise Refused(f"{where}: not a note's id", status=400, path=path)
    doc = docs.get(path)
    old = before.get(path)
    if kind == "set":
        if doc is not None:
            raise Refused(f"{where}: the id is already used; an id is never used twice", current=doc, path=path)
        if coll == "notes":
            raise Refused(f"{where}: a note is the page's to make; a session adds its receipt alone", path=path)
        if coll == "asks":
            if data.get("state") == "answered":
                raise Refused(f"{where}: only his press sets an ask answered", path=path)
            if "answer" in data and data.get("answer") is not None and not (
                    data.get("state") == "read" and isinstance(data.get("receipt"), dict)):
                raise Refused(f"{where}: an answer he gave elsewhere is written with its receipt, read", path=path)
        return
    # update
    if doc is None:
        raise Refused(f"{where}: no such document to update", status=404, path=path)
    if old is not None:
        if "ifVersion" not in op:
            raise Refused(f"{where}: written without the version read", current=doc, path=path)
        if op.get("ifVersion") != old["version"]:
            raise Refused(f"{where}: the version read, {op.get('ifVersion')}, is not the document's, "
                          f"{old['version']}: read it again", current=doc, path=path)
    if coll == "asks":
        state = doc["data"].get("state")
        if state in ("read", "withdrawn"):
            raise Refused(f"{where}: an ask {state} takes nothing more", current=doc, path=path)
        if state == "answered":
            if set(data) != {"state", "receipt"} or data.get("state") != "read" or not isinstance(
                    data.get("receipt"), dict):
                raise Refused(f"{where}: on an answered ask, only state read with its receipt", current=doc,
                              path=path)
            return
        if data.get("state") == "answered":
            raise Refused(f"{where}: only his press sets an ask answered", current=doc, path=path)
        if "answer" in data and data.get("answer") is not None and not (
                data.get("state") == "read" and isinstance(data.get("receipt"), dict)):
            raise Refused(f"{where}: an answer he gave elsewhere is written with its receipt, read", current=doc,
                          path=path)
    if coll == "notes":
        if set(data) != {"receipt"} or not isinstance(data.get("receipt"), dict):
            raise Refused(f"{where}: on a note, its receipt alone", current=doc, path=path)
        if doc["data"].get("receipt") is not None:
            raise Refused(f"{where}: the note has its receipt already", current=doc, path=path)


def write(folder, ops, now=None):
    """A session's call: all its ops or none, under the plan's lock. Returns `{written, n, versions}`."""
    page = Path(folder) / "page"
    if not isinstance(ops, list) or not ops:
        raise Refused("a call holds a list of one op or more", status=400)
    with lock(page):
        journal, jfault = read_journal(page)
        if jfault:
            raise Refused(jfault, status=503)
        end_fragments(page, SESSION_FILES)
        if journal:
            finish_journal(page, journal)
        store = read_store(page)
        if store.env is None:
            raise Refused(f"{PLAN} is missing or out of shape: `init` makes it", status=404)
        before, _faults = fold_store(store)
        plan_id = store.plan_id
        docs = dict(before)
        at = now or now_utc()
        n = store.max_n()
        recs, versions = [], {}
        plan_data = None
        for i, op in enumerate(ops, 1):
            check_op(i, op, docs, before, plan_id)
            path, data = op["path"], op["data"]
            if path.startswith("plans/"):
                plan_data = merge(plan_data if plan_data is not None else docs[path]["data"], data)
                docs[path] = {"data": plan_data, "version": docs[path]["version"], "updatedAt": at}
                continue
            n += 1
            rec = {"n": n, "at": at, "by": "session", "op": op["op"], "path": path, "data": copy.deepcopy(data)}
            fault = apply(docs, rec, plan_id)
            if fault:
                raise Refused(f"op {i} ({path}): {fault}", status=400, path=path)
            recs.append(rec)
            versions[path] = n
        env = None
        if plan_data is not None:
            n += 1
            env = {"store": STORE, "id": plan_id, "n": n, "at": at, "data": plan_data}
            versions[f"plans/{plan_id}"] = n
        count = len(recs) + (1 if env else 0)
        if count > 1:
            first = recs[0]["n"] if recs else env["n"]
            for rec in recs:
                rec["call"], rec["of"] = first, count
            if env:
                env["call"], env["of"] = first, count
        lines = {name: [] for name in SESSION_FILES}
        for rec in recs:
            name = "changes.jsonl" if rec["path"].startswith("changes/") else "asks.jsonl"
            lines[name].append(_line(rec))
        if env:
            s = json.dumps(env, ensure_ascii=False)
            if len(s.encode("utf-8")) > LINE_MAX:
                raise Refused(f"plans/{plan_id}: a document over {LINE_MAX // 1024} KiB", status=400)
        if count > 1:
            _crash("before-journal")
            _replace(page, JOURNAL, TEMPS[1], {"store": STORE, "call": first,
                                               "lines": {k: v for k, v in lines.items() if v}, "plan": env})
            _crash("after-journal")
        for name in SESSION_FILES:
            _append(page, name, lines[name])
        _crash("after-lines")
        if env:
            _replace(page, PLAN, TEMPS[0], env)
        if count > 1:
            os.unlink(page / JOURNAL)
            _fsync_dir(page)
        return {"written": True, "n": [r["n"] for r in recs] + ([env["n"]] if env else []), "versions": versions}


def init(folder, plan_id, data, now=None):
    page = Path(folder) / "page"
    if not PLAN_ID.match(plan_id or ""):
        raise Refused("a plan's id is lowercase letters, digits and hyphens", status=400)
    if not isinstance(data, dict):
        raise Refused("the plan's document is an object", status=400)
    if not Path(folder).is_dir():
        raise CouldNotRun(f"no plan folder at {folder}")
    if page.exists() and any((page / k).exists() for k in KNOWN):
        raise Refused(f"{page} holds a page already: init makes a first one alone")
    page.mkdir(exist_ok=True)
    with lock(page):
        if (page / PLAN).exists():
            raise Refused(f"{page} holds a page already: init makes a first one alone")
        env = {"store": STORE, "id": plan_id, "n": 1, "at": now or now_utc(), "data": data}
        _replace(page, PLAN, TEMPS[0], env)
    return {"written": True, "n": [1], "versions": {f"plans/{plan_id}": 1}}


# ---------- his press, for the app ----------

def _text(body, key, limit, need=False):
    v = body.get(key)
    if v is None or v == "":
        if need:
            raise Refused(f"{key} is needed", status=400)
        return None
    if not isinstance(v, str) or len(v) > limit:
        raise Refused(f"{key}: a text of {limit} characters at most", status=400)
    return v


def press(folder, body, now=None):
    """His press, as the app's engine takes it: one line added to `answers.jsonl` under one hold of the plan's
    exclusive lock, and no other file touched. Returns `{written, n, at, path}`; raises Refused with the
    document as it stands, or CouldNotRun when the lock is not had."""
    page = Path(folder) / "page"
    if not isinstance(body, dict):
        raise Refused("the body is an object", status=400)
    op = body.get("op")
    if op not in ("answer", "undo", "note"):
        raise Refused("op: answer, undo or note", status=400)
    with lock(page):
        journal, jfault = read_journal(page)
        if jfault:
            raise Refused(jfault, status=503)
        end_fragments(page, ("answers.jsonl",))
        store = read_store(page)
        if store.env is None:
            raise Refused("the plan has no page", status=404)
        docs, _faults = fold_store(store)
        plan_id = store.plan_id
        if body.get("plan") != plan_id:
            raise Refused("not this plan", status=404)
        at = now or now_utc()
        if op in ("answer", "undo"):
            ask = body.get("ask")
            if not isinstance(ask, str) or not _ask_ids(plan_id).match(ask):
                raise Refused("ask: an ask of this plan, as the contract writes its id", status=400)
            path = f"asks/{ask}"
            doc = docs.get(path)
            if doc is None:
                raise Refused(f"no ask {ask}", status=404, path=path)
            state = doc["data"].get("state")
            if op == "answer":
                verdict = body.get("verdict")
                if verdict not in VERDICTS:
                    raise Refused("verdict: ok, ko or opt", status=400, path=path)
                word = _text(body, "word", WORD_MAX, need=(verdict == "opt"))
                note = _text(body, "note", TEXT_MAX, need=(verdict == "ko"))
                if state != "open":
                    raise Refused(f"the ask is {state}: an answer is taken only on an open one", current=doc,
                                  path=path)
                data = {"verdict": verdict, "word": word, "note": note}
            else:
                if state != "answered":
                    raise Refused(f"the ask is {state}: an undo is taken only on an answered one", current=doc,
                                  path=path)
                data = None
        else:
            ident = body.get("id")
            if not isinstance(ident, str) or not NOTE_ID.match(ident):
                raise Refused("id: twenty characters of a to z and 0 to 9", status=400)
            path = f"notes/{ident}"
            step = body.get("step")
            text = _text(body, "text", TEXT_MAX, need=True)
            about = _text(body, "about", TEXT_MAX)
            steps = [s.get("id") for s in store.env["data"].get("steps") or [] if isinstance(s, dict)]
            if not isinstance(step, str) or step not in steps:
                raise Refused("step: a step of this plan", status=400, path=path)
            ask = body.get("ask")
            if ask is not None:
                if not isinstance(ask, str) or f"asks/{ask}" not in docs:
                    raise Refused("ask: an ask of this plan", status=400, path=path)
            data = {"step": step, "text": text}
            if about is not None:
                data["about"] = about
            if ask is not None:
                data["ask"] = ask
            doc = docs.get(path)
            if doc is not None:
                same = all(doc["data"].get(k) == data.get(k) for k in ("step", "text", "about", "ask"))
                if same:
                    return {"written": True, "n": _first_n(store, path), "at": doc["data"].get("at"), "path": path}
                raise Refused("the note's id is used by another note", current=doc, path=path)
        n = store.max_n() + 1
        rec = {"n": n, "at": at, "by": "page", "op": op, "path": path}
        if data is not None:
            rec["data"] = data
        _append(page, "answers.jsonl", [_line(rec)])
        return {"written": True, "n": n, "at": at, "path": path}


def _first_n(store, path):
    return min((rec["n"] for name in RECORDS for rec in store.lines[name] if rec["path"] == path), default=None)


# ---------- the commands ----------

def unread(docs):
    """His answers no session has read, and his notes with no receipt, the oldest first."""
    out = []
    for path, doc in docs.items():
        d = doc["data"]
        if path.startswith("asks/") and d.get("state") == "answered":
            out.append(((d.get("answer") or {}).get("at") or doc["updatedAt"], path, doc))
        elif path.startswith("notes/") and d.get("receipt") is None:
            out.append((d.get("at") or doc["updatedAt"], path, doc))
    return [{"path": p, **doc} for _t, p, doc in sorted(out, key=lambda x: (x[0], x[1]))]


def _matches(value, want):
    if isinstance(value, str):
        return value == want
    return json.dumps(value, ensure_ascii=False) == want


def query(docs, collection, where):
    out = {}
    for path, doc in sorted(docs.items()):
        if not path.startswith(collection + "/"):
            continue
        if all(_matches(doc["data"].get(k), v) for k, v in where):
            out[path] = doc
    return out


def _plan_table(text):
    """Each step of a plan's table: its id (the row's first cell) and whether its last cell begins «done»."""
    steps = {}
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("|") or not s.endswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 2 or not STEP_ROW.match(cells[0]):
            continue
        steps[cells[0]] = cells[-1].replace("*", "").strip().lower().startswith("done")
    return steps


def check(folder, plan_file=None, now=None):
    """Every finding, in words: an empty list is a clean plan."""
    page = Path(folder) / "page"
    found = []
    if not page.is_dir():
        raise CouldNotRun(f"no page folder at {page}")
    clock = now or datetime.now(timezone.utc)
    with lock(page, shared=True):
        for f in sorted(os.listdir(page)):
            if f == JOURNAL:
                found.append(f"{JOURNAL}: a call not finished; the next write finishes it")
            elif f in TEMPS:
                found.append(f"{f}: a write cut short")
            elif f not in KNOWN:
                found.append(f"{f}: no file of a plan's page")
        store = read_store(page)
        docs, faults = fold_store(store)
    found.extend(store.fragments)
    found.extend(faults)
    allns = {}
    for name in RECORDS:
        prev = 0
        for n in store.order[name]:
            if n <= prev:
                found.append(f"{name}: n {n} out of order, after {prev}")
            prev = max(prev, n)
            allns.setdefault(n, []).append(name)
        for rec in store.lines[name]:
            if rec["by"] not in WRITERS[name] and rec["n"] in store.order[name]:
                found.append(f"{name}: n {rec['n']} written by {rec['by']}, in a file that is not its writer's")
    if store.env:
        allns.setdefault(store.env["n"], []).append(PLAN)
    for n, where in sorted(allns.items()):
        if len(where) > 1:
            found.append(f"n {n} used twice: {', '.join(where)}")
    stamps = [(PLAN, store.env["at"])] if store.env else []
    stamps += [(name, rec["at"]) for name in RECORDS for rec in store.lines[name]]
    for name, at in stamps:
        try:
            t = datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        except ValueError:
            found.append(f"{name}: a time out of shape, {at!r}")
            continue
        if t > clock + AHEAD:
            found.append(f"{name}: a time ahead of the clock, {at}")
    if plan_file is not None:
        try:
            table = _plan_table(Path(plan_file).read_text(encoding="utf-8"))
        except OSError as e:
            raise CouldNotRun(f"{plan_file}: {e.strerror}") from None
        page_steps = {}
        if store.env:
            for s in store.env["data"].get("steps") or []:
                if isinstance(s, dict) and isinstance(s.get("id"), str):
                    page_steps[s["id"]] = s.get("state") == "done"
        for sid in table:
            if sid not in page_steps:
                found.append(f"step {sid}: in the plan's table, not on the page")
        for sid in page_steps:
            if sid not in table:
                found.append(f"step {sid}: on the page, not in the plan's table")
        for sid in table:
            if sid in page_steps and table[sid] != page_steps[sid]:
                found.append(f"step {sid}: done {'in the plan' if table[sid] else 'on the page'}, "
                             f"not {'on the page' if table[sid] else 'in the plan'}")
    seen, out = set(), []
    for f in found:
        if f not in seen:
            seen.add(f)
            out.append(f)
    return out


def import_export(export, folder, plan=None, write_it=False, src=None, now=None):
    """A plan's four files from an export of the page's database. Returns the plan of what it writes."""
    if not isinstance(export, dict):
        raise Refused("an export is one object of documents by their paths", status=400)
    plans = sorted(p[len("plans/"):] for p in export if p.startswith("plans/"))
    if plan is None:
        if len(plans) != 1:
            raise CouldNotRun(f"the export holds {len(plans)} plans: name one with --plan")
        plan = plans[0]
    if plan not in plans:
        raise Refused(f"the export holds no plan {plan}", status=404)
    picked = []
    for path, doc in export.items():
        if not isinstance(doc, dict) or not isinstance(doc.get("data"), dict):
            raise Refused(f"{path}: not a document of the export's form", status=400)
        m = PATH.match(path)
        if not m:
            continue
        coll, ident = m.group(1), m.group(2)
        d = doc["data"]
        mine = (coll == "plans" and ident == plan) or (
            coll in ("asks", "changes", "notes") and (d.get("plan") == plan or (
                coll != "notes" and d.get("plan") is None and ident.startswith(plan + "-"))))
        if mine:
            picked.append((doc.get("version") if isinstance(doc.get("version"), int) else 0, path, doc))
    picked.sort(key=lambda x: (x[0], x[1]))
    at = now or now_utc()
    src = src or "an export"
    lines = {name: [] for name in RECORDS}
    env, n = None, 0
    for version, path, doc in picked:
        n += 1
        if path.startswith("plans/"):
            env = {"store": STORE, "id": plan, "n": n, "at": at, "data": copy.deepcopy(doc["data"])}
            continue
        rec = {"n": n, "at": at, "by": "import", "op": "set", "path": path, "data": copy.deepcopy(doc["data"]),
               "src": f"{src}, version {version}"}
        name = "answers.jsonl" if path.startswith("notes/") else (
            "changes.jsonl" if path.startswith("changes/") else "asks.jsonl")
        lines[name].append(rec)
    count = n
    if count > 1:
        for name in RECORDS:
            for rec in lines[name]:
                rec["call"], rec["of"] = 1, count
        env["call"], env["of"] = 1, count
    shown = {"plan": plan, "files": {PLAN: 1, **{k: len(v) for k, v in lines.items()}},
             "paths": {p: ("plan.json" if p.startswith("plans/") else
                           "answers.jsonl" if p.startswith("notes/") else
                           "changes.jsonl" if p.startswith("changes/") else "asks.jsonl") for _v, p, _d in picked},
             "written": False}
    page = Path(folder) / "page"
    if not Path(folder).is_dir():
        raise CouldNotRun(f"no plan folder at {folder}")
    if page.exists() and any((page / k).exists() for k in KNOWN):
        raise Refused(f"{page} holds a page already: an import never writes over one")
    if not write_it:
        return shown
    page.mkdir(exist_ok=True)
    with lock(page):
        for name in RECORDS:
            _append(page, name, [_line(rec) for rec in lines[name]])
        _replace(page, PLAN, TEMPS[0], env)
    shown["written"] = True
    return shown


# ---------- the command line ----------

def _load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as e:
        raise CouldNotRun(f"{path}: {e.strerror}") from None
    except ValueError as e:
        raise CouldNotRun(f"{path}: does not parse ({e})") from None


def _print(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="plan_page.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init")
    s.add_argument("folder")
    s.add_argument("--from", dest="src", required=True)
    s = sub.add_parser("get")
    s.add_argument("folder")
    s.add_argument("path")
    s = sub.add_parser("query")
    s.add_argument("folder")
    s.add_argument("collection")
    s.add_argument("--where", action="append", default=[])
    s = sub.add_parser("unread")
    s.add_argument("folder")
    s = sub.add_parser("write")
    s.add_argument("folder")
    s.add_argument("--ops", required=True)
    s = sub.add_parser("export")
    s.add_argument("folder")
    s = sub.add_parser("import")
    s.add_argument("export")
    s.add_argument("folder")
    s.add_argument("--plan")
    s.add_argument("--write", action="store_true")
    s = sub.add_parser("check")
    s.add_argument("folder", nargs="?", default=".")
    s.add_argument("--plan", dest="plan_file")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        if a.cmd == "init":
            f = _load_json(a.src)
            if not isinstance(f, dict):
                raise Refused("--from holds one object, {id, data}", status=400)
            _print(init(a.folder, f.get("id"), f.get("data")))
            return 0
        if a.cmd == "write":
            ops = _load_json(a.ops)
            if isinstance(ops, dict) and "ops" in ops:
                ops = ops["ops"]
            if not (Path(a.folder) / "page").is_dir():
                raise CouldNotRun(f"no page folder in {a.folder}")
            _print(write(a.folder, ops))
            return 0
        if a.cmd == "import":
            exp = _load_json(a.export)
            _print(import_export(exp, a.folder, a.plan, a.write, src=Path(a.export).name))
            return 0
        if a.cmd == "check":
            found = check(a.folder, a.plan_file)
            for f in found:
                print(f)
            print(f"check: {len(found)} finding(s)" if found else "check: clean")
            return 1 if found else 0
        docs, faults = fold(a.folder)
        if faults:
            for f in faults:
                print(f"fault: {f}", file=sys.stderr)
        if a.cmd == "get":
            if a.path not in docs:
                print(f"no document {a.path}", file=sys.stderr)
                return 1
            _print(docs[a.path])
            return 0
        if a.cmd == "query":
            where = []
            for w in a.where:
                if "=" not in w:
                    raise CouldNotRun(f"--where {w!r}: field=value")
                k, v = w.split("=", 1)
                where.append((k, v))
            _print(query(docs, a.collection, where))
            return 0
        if a.cmd == "export":
            _print(docs)
            return 0
        if a.cmd == "unread":
            out = unread(docs)
            _print(out)
            return 1 if out else 0
    except Refused as e:
        _print({"written": False, "why": e.why, "path": e.path, "current": e.current})
        print(f"refused: {e.why}", file=sys.stderr)
        return 1
    except CouldNotRun as e:
        print(f"could not run: {e}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
