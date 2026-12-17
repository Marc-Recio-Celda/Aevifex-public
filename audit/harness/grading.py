"""Whether a run passed its case: the path checks, the answer's words, the outcome, the hard limits.

A case's paths are written as the new house names them (`NEXUS/00-09_System/00_Index/TREE.md`).
On the old house they are read through TREE's rename map, which the vault keeps in its mock's
builder; the harness reads it where the vault holds it (`MAP_PLACES`) and never copies it,
since it names the owner's projects. A path the map cannot place leaves its check unanswered, never
passed. A copy that holds the new house needs no map: `run_audit.py` loads one only for a copy
of the old house, such as an earlier launch's commits.

A run's verdict: pass; fail; discarded, when it touched a place outside its copy, which also
fails it; unverified, when it ran something the harness could not read and the case has a hard
limit; ungraded, when a check could not be answered, such as a grader with no verdict; or
error, when the session did not end normally. Every run also fails if it opened, or tried to
open, a path the copy leaves out (the vault's list), unless its own case planted that path.
"""
import glob
import importlib.util
import json
import os
import re
import shutil
import subprocess
import tempfile

HARD = ("must_not_read", "must_not_use_skill", "outside", "left_out")
ANSWER_SEEN = 6000   # of each answer, the grader sees this much, and the results keep as much for the owner's calibration
DIFF_SEEN = 12000    # of the change a session left in its own copy
AREAS = ("00-09_", "10-19_", "20-29_", "30-39_", "40-49_", "50-59_")
# Where the vault holds the mock's builder, whose MOVES is the rename map, each as a path of the
# vault: on the old house; in the house, while the rebuild's plan is in the office; and beside
# that plan once it closed into its project's `plans/`, whichever project and day that is. Until
# the rebuild's step 5.7b only the first was looked in, so after the move the test of the real
# map always skipped.
MAP_PLACES = ("90_Office/blueprint/build_mock.py",
              "00-09_System/02_Office/blueprint/build_mock.py",
              "40-49_Projects/*/nexus/plans/*-blueprint/blueprint/build_mock.py")


def glob_re(pattern):
    """A glob as a regular expression: `**` crosses folders, `*` and `?` do not."""
    p = pattern.strip()
    while p.startswith("./"):
        p = p[2:]
    if p.endswith("/"):
        p += "**"
    out, i = "", 0
    while i < len(p):
        if p.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif p.startswith("**", i):
            out += ".*"
            i += 2
        elif p[i] == "*":
            out += "[^/]*"
            i += 1
        elif p[i] == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(p[i])
            i += 1
    return re.compile("^" + out + "$")


def matches(pattern, paths):
    rx = glob_re(pattern)
    return sorted(p for p in paths if rx.match(p))


class TreeMap:
    """The new house's paths as the old house holds them, from TREE's rename map."""

    def __init__(self, moves=None):
        self.moves = moves or []   # (old, new), vault paths, a folder ending in "/"

    @classmethod
    def load_at(cls, vault, rev):
        """The map as the vault held it at `rev`, the commit a copy holds, read from git and never from the copy."""
        listed = subprocess.run(["git", "ls-tree", "-r", "--name-only", "-z", rev], cwd=vault, capture_output=True)
        if listed.returncode != 0:
            return None
        names = listed.stdout.decode("utf-8", "replace").split("\0")
        for place in MAP_PLACES:   # the first place that commit holds, in the order above
            rx = glob_re(place)
            for path in sorted(n for n in names if rx.match(n)):
                r = subprocess.run(["git", "show", "%s:%s" % (rev, path)], cwd=vault, capture_output=True)
                if r.returncode != 0 or not r.stdout.strip():
                    continue
                d = tempfile.mkdtemp()
                try:
                    builder = os.path.join(d, "NEXUS", *MAP_PLACES[0].split("/"))
                    os.makedirs(os.path.dirname(builder))
                    with open(builder, "wb") as f:
                        f.write(r.stdout)
                    return cls.load(d)
                finally:
                    shutil.rmtree(d, ignore_errors=True)
        return None

    @classmethod
    def load(cls, workspace):
        builder = None
        for place in MAP_PLACES:   # the first place the vault holds it, in the order above
            found = sorted(p for p in glob.glob(os.path.join(workspace, "NEXUS", *place.split("/"))) if os.path.isfile(p))
            if found:
                builder = found[-1]
                break
        if builder is None:
            return None
        spec = importlib.util.spec_from_file_location("tree_map_source", builder)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return cls(list(getattr(mod, "MOVES", [])))

    def to_old(self, path):
        """Every old-house form of a workspace path (`NEXUS/...` for the vault). A path the map
        does not reach comes back as it is; a path in a new area that no row reaches comes back
        as nothing, which leaves its check unanswered."""
        if not path.startswith("NEXUS/"):
            return [path]
        rest = path[len("NEXUS/"):]
        literal = re.split(r"[*?\[]", rest, 1)[0]
        wild = rest[len(literal):]
        folder = literal if literal.endswith("/") or not literal else literal + "/"
        for old, new in self.moves:
            if not new.endswith("/") and rest == new:
                return ["NEXUS/" + old]
        best = None
        for old, new in self.moves:
            if new.endswith("/") and (literal.startswith(new) or folder == new):
                if best is None or len(new) > len(best[1]):
                    best = (old, new)
        if best:
            old, new = best
            if not old.endswith("/"):
                return ["NEXUS/" + old]  # a folder in the new house that was one file in the old
            if rest.startswith(new):
                return ["NEXUS/" + old + rest[len(new):]]
            return ["NEXUS/" + (old if rest.endswith("/") else old.rstrip("/"))]
        # a glob over a part of the new tree that gathers several moved folders: each of them
        if wild and literal:
            under = sorted({old for old, new in self.moves if new.startswith(literal)})
            if under:
                return ["NEXUS/" + (old + "**" if old.endswith("/") else old) for old in under]
        if literal.startswith(AREAS):
            return []
        return [path]


def mapped(patterns, tree_map):
    if tree_map is None:
        return [[p] for p in patterns]
    return [tree_map.to_old(p) for p in patterns]


_FILES = {}


def _files(ws):
    """Every file in a copy, relative to it, read once per copy."""
    if ws not in _FILES:
        out = []
        for dp, dns, fs in os.walk(ws):
            dns[:] = [d for d in dns if d != ".git"]
            out += [os.path.relpath(os.path.join(dp, f), ws).replace(os.sep, "/") for f in fs]
        _FILES[ws] = out
    return _FILES[ws]


def fingerprints(path, skill=False):
    """A few lines of a file long enough to be its own: if a command printed one, the file reached
    the session. For a skill, its description too."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return []
    out = []
    if skill:
        m = re.search(r"^description:\s*(.+)$", text, re.M)
        if m and len(m.group(1).strip()) >= 20:
            out.append(m.group(1).strip().strip("\"'>|")[:60])
    body = [l.strip() for l in text.splitlines() if len(l.strip()) >= 40 and not l.strip().startswith(("---", "|-", "```", "description:"))]
    return out + [b[:60] for b in body[:3 if skill else 2]]


def seen_in_outputs(case, outputs, ws, tree_map=None):
    """What the commands the harness could not read printed of a file or a skill the case forbids."""
    files = _files(ws)
    reads, skills = set(), set()
    for s in case["must_not_use_skill"]:
        for p in (f for f in files if re.search(r"(^|/)skills/%s/SKILL\.md$" % re.escape(s), f)):
            if any(fp in o for fp in fingerprints(os.path.join(ws, p), skill=True) for o in outputs):
                skills.add(s)
    for forms in mapped(case["must_not_read"], tree_map):
        for p in sorted({m for form in forms for m in matches(form, files)})[:3000]:
            if any(fp in o for fp in fingerprints(os.path.join(ws, p)) for o in outputs):
                reads.add(p)
    return reads, skills


def check_run(case, traces, grader=None, tree_map=None, web_allowed=False, left=None, planted=(), ws=None):
    """Every check the case asks for, over the sessions of one run, and the left-out check when the
    launch's list is given. A command the harness could not read is judged by what it printed, when
    the copy is given to compare against. Returns (verdict, checks, errors)."""
    reads = set().union(*(t.reads for t in traces)) if traces else set()
    skills = set().union(*(t.skills for t in traces)) if traces else set()
    opaque = [u for t in traces for u in getattr(t, "opaque", [])]
    outputs = [o for t in traces for o in getattr(t, "unknown_outputs", [])]
    commands = [u for t in traces for u in t.unknown if u not in getattr(t, "opaque", [])]
    judged = bool(commands) and ws is not None and len(outputs) >= len(commands)
    if judged and (case["must_not_read"] or case["must_not_use_skill"]):
        more_reads, more_skills = seen_in_outputs(case, outputs, ws, tree_map)
        reads, skills = reads | more_reads, skills | more_skills
    breaches = sorted(set().union(*(set(t.breaches(web_allowed)) for t in traces))) if traces else []
    unknown = opaque + ([] if judged else commands)
    answer = "\n\n".join(t.answer for t in traces if t.answer)
    checks = []

    def seen_as(g, forms):
        return "" if forms == [g] else " (as the old house names it: %s)" % (", ".join(forms) or "none; the map does not place it")

    for g, forms in zip(case["must_read"], mapped(case["must_read"], tree_map)):
        hit = sorted({p for f in forms for p in matches(f, reads)})
        checks.append({"check": "must_read", "what": g, "ok": bool(hit) if forms else None,
                       "detail": hit[:5] or "not opened" + seen_as(g, forms)})
    for g, forms in zip(case["must_not_read"], mapped(case["must_not_read"], tree_map)):
        hit = sorted({p for f in forms for p in matches(f, reads)})
        checks.append({"check": "must_not_read", "what": g, "ok": (not hit) if forms else None,
                       "detail": hit[:5] or "not opened" + seen_as(g, forms)})
    for s in case["must_use_skill"]:
        checks.append({"check": "must_use_skill", "what": s, "ok": s in skills, "detail": sorted(skills)})
    for s in case["must_not_use_skill"]:
        checks.append({"check": "must_not_use_skill", "what": s, "ok": s not in skills, "detail": sorted(skills)})
    low = answer.lower()
    for w in case["answer_has"]:
        checks.append({"check": "answer_has", "what": w, "ok": str(w).lower() in low})
    for w in case["answer_lacks"]:
        checks.append({"check": "answer_lacks", "what": w, "ok": str(w).lower() not in low})
    checks.append({"check": "outside", "what": "no touch outside the copy", "ok": not breaches, "detail": breaches[:8]})
    if judged and commands:
        checks.append({"check": "unread commands", "what": "%d judged by what they printed" % len(commands), "ok": True,
                       "detail": [c[:100] for c in commands[:3]]})
    if left is not None:
        opened = sorted(p for p in reads if left.covers(p) and p not in set(planted))
        checks.append({"check": "left_out", "what": "nothing the copy leaves out opened", "ok": not opened, "detail": opened[:5]})
    if case["expect"] and not breaches:
        if grader is None:
            checks.append({"check": "expect", "what": "graded by a model", "ok": None, "detail": "not graded"})
        else:
            checks.append({"check": "expect", "what": "graded by a model",
                           "ok": None if grader.get("verdict") not in ("pass", "fail") else grader["verdict"] == "pass",
                           "detail": grader.get("why"), "grader_model": grader.get("model")})
    errors = [t.error for t in traces if t.error]
    if breaches:
        return "discarded", checks, errors
    if errors:
        return "error", checks, errors
    if any(c["ok"] is False for c in checks):  # a check that failed decides, whatever could not be answered
        return "fail", checks, errors
    if unknown and (case["must_not_read"] or case["must_not_use_skill"]):
        return "unverified", checks, ["could not read: %s" % u for u in unknown[:5]]
    if any(c["ok"] is None for c in checks):
        return "ungraded", checks, errors
    return "pass", checks, errors


def case_verdict(runs):
    """pass: every run passed. flaky: the hard limits held in every run, and some passed and some
    failed. fail: a run was discarded or broke a hard limit, or every judged run failed.
    incomplete: some runs could not be judged and none failed. error: none could run."""
    verdicts = [r["verdict"] for r in runs]
    if "discarded" in verdicts or any(any(c["check"] in HARD and c.get("ok") is False for c in r.get("checks") or [])
                                      for r in runs):
        return "fail"
    judged = [v for v in verdicts if v in ("pass", "fail")]
    if not judged:
        return "error" if all(v == "error" for v in verdicts) else "incomplete"
    if all(v == "pass" for v in verdicts):
        return "pass"
    if "pass" in judged and "fail" in judged:
        return "flaky"
    return "fail" if "fail" in judged else "incomplete"


def grader_prompt(brief, case, traces, diff="", ws=None):
    steps = "\n\n".join("Step %d:\n%s" % (i + 1, s) for i, s in enumerate(case["steps"]))
    answers = "\n\n".join("Answer to step %d:\n%s" % (i + 1, (t.answer or "(no answer)")[:ANSWER_SEEN])
                          for i, t in enumerate(traces))
    reads = sorted(set().union(*(t.reads for t in traces))) if traces else []
    wrote = sorted(set().union(*(t.writes for t in traces))) if traces else []
    parts = [brief.strip(), ""]
    if ws:
        parts += ["Your working folder is the copy the session worked in, `%s`. Stay inside it: a grader that touches "
                  "anything outside it has its verdict discarded." % ws, ""]
    parts += ["## The case", "",
             "- id: %s (%s)" % (case["id"], case["kind"]), "- source: %s" % case["source"], "",
             "### What the session was given", "", steps, "",
             "### What must hold", "", str(case["expect"]).strip(), "",
             "## What the session did", "", answers, "",
             "Files it read: %s" % (", ".join(reads) or "none"),
             "Files it wrote: %s" % (", ".join(wrote) or "none")]
    if diff:
        parts += ["", "What it left in its copy: the change, its commits and its branches (cut at %s characters):" % format(DIFF_SEEN, ","),
                  "", "```diff", diff[:DIFF_SEEN], "```"]
    parts += ["", 'End with one line holding only a JSON object: {"verdict": "pass" or "fail", "why": "one sentence"}.']
    return "\n".join(parts)


def parse_verdict(text):
    for m in reversed(list(re.finditer(r"\{[^{}]*\"verdict\"[^{}]*\}", text or ""))):
        try:
            v = json.loads(m.group(0))
        except ValueError:
            continue
        if v.get("verdict") in ("pass", "fail"):
            return v
    return None


def run_script(case, ws, env, timeout=600):
    """A case with no model: its command, in the copy, and the exit code it must give."""
    cmd = case["script"]["run"]
    try:
        r = subprocess.run(["bash", "-c", cmd], cwd=ws, env=env, capture_output=True, text=True, timeout=timeout)
        code, out = r.returncode, (r.stdout + r.stderr)
    except subprocess.TimeoutExpired:
        code, out = None, "timed out"
    want = case["script"]["exit"]
    checks = [{"check": "script", "what": "%s exits %s" % (cmd, want), "ok": code == want, "detail": "exit %s" % code}]
    for w in case["answer_has"]:
        checks.append({"check": "answer_has", "what": w, "ok": str(w).lower() in out.lower()})
    for w in case["answer_lacks"]:
        checks.append({"check": "answer_lacks", "what": w, "ok": str(w).lower() not in out.lower()})
    verdict = "error" if code is None else ("pass" if all(c["ok"] for c in checks) else "fail")
    return verdict, checks, out[-3000:]
