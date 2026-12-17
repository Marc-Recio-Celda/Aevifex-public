"""The results: one JSON line per run, with its lineage, on the audit's side in the vault.

A file per launch, `results/<launch>.jsonl`, never edited once written. A resume writes a file of
its own, whose runs take the place of those of the launch it resumes that ended in an error or did
not run; the launch with its resumes is what counts as whole, or not (`gaps`). The final set's
lines go to `results/final/<launch>.jsonl`, kept apart, and the launch's own file gets only
their total, since whoever tunes sees the final set as a total and nothing else (F2b). No
line carries a login: every secret the harness handled is replaced before a line is written.
"""
import json
import os
import re
import threading

SECRET_ENV = ("CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")


class Redactor:
    def __init__(self):
        self.values = set()

    def add(self, value):
        if isinstance(value, str) and len(value) >= 12:
            self.values.add(value)

    def add_env(self, env):
        for k in SECRET_ENV:
            self.add(env.get(k))

    def add_json_file(self, path):
        try:
            data = json.load(open(path))
        except (OSError, ValueError):
            return

        def walk(x):
            if isinstance(x, dict):
                for k, v in x.items():
                    if isinstance(v, str) and re.search(r"token|key|secret", k, re.I):
                        self.add(v)
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(data)

    def clean(self, obj):
        if isinstance(obj, str):
            for v in self.values:
                if v in obj:
                    obj = obj.replace(v, "[redacted]")
            return obj
        if isinstance(obj, list):
            return [self.clean(x) for x in obj]
        if isinstance(obj, dict):
            return {k: self.clean(v) for k, v in obj.items()}
        return obj


class Results:
    def __init__(self, side, launch, redactor):
        self.dir = os.path.join(side, "results")
        self.path = os.path.join(self.dir, launch + ".jsonl")
        self.final_path = os.path.join(self.dir, "final", launch + ".jsonl")
        self.redactor = redactor
        self.lock = threading.Lock()
        self.final = {"runs": 0, "passed": 0}
        self.lines = []

    def write(self, line):
        line = self.redactor.clean(line)
        with self.lock:
            final = line.get("split") == "final"
            path = self.final_path if final else self.path
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(line, ensure_ascii=False, sort_keys=True) + "\n")
            if final:
                self.final["runs"] += 1
                self.final["passed"] += line.get("verdict") == "pass"
            else:
                self.lines.append(line)

    def close(self, header):
        with self.lock:
            os.makedirs(self.dir, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                if self.final["runs"]:
                    f.write(json.dumps({"type": "final-set-total", **self.final}) + "\n")
                f.write(json.dumps(dict(header, type="launch"), ensure_ascii=False, sort_keys=True) + "\n")


def _read_lines(path):
    out = []
    if not os.path.isfile(path):
        return out
    for line in open(path, encoding="utf-8", errors="replace"):
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def past_runs(side):
    """Every earlier result line, for the dry run's estimate and the grader's calibration."""
    d = os.path.join(side, "results")
    out = []
    if not os.path.isdir(d):
        return out
    for f in sorted(os.listdir(d)):
        if f.endswith(".jsonl"):
            out += _read_lines(os.path.join(d, f))
    return out


# ── whole or not: a launch, its gaps, and the resumes that fill them ────────────────

ERRORS_TOLERATED = 0.1  # a launch may lose this share of its runs to errors, and still count as whole
UNJUDGED = ("error", "ungraded")  # a run that ended but was not measured: the session broke, or the grader gave no verdict
CLOUD_WHY = "a cloud case"  # a run that is not run by design: it runs by hand in a cloud session


def is_run(l):
    return bool(l.get("case") and l.get("run") and not l.get("type"))


def run_lines(lines):
    """The lines of runs, without the checks, the planted faults' states, the totals and the closing line."""
    return [l for l in lines if is_run(l)]


def run_key(l):
    return (l.get("case"), l.get("runtime"), l.get("run"))


def gaps(lines, runtime=None, planned=None):
    """What keeps a launch's runs from being whole, in words; an empty list when they are. A run planned
    and never started is a gap (`planned`: runs per runtime, as its closing line counts them), and so is
    a run not done (other than a cloud case's), and a runtime that lost more than a tenth of its runs to
    errors or to a grader with no verdict."""
    by_rt = {rt: [] for rt, n in (planned or {}).items() if n and runtime in (None, rt)}
    for l in run_lines(lines):
        if runtime in (None, l.get("runtime")):
            by_rt.setdefault(l.get("runtime") or "?", []).append(l)
    out = []
    for rt, runs in sorted(by_rt.items()):
        missing = (planned or {}).get(rt, 0) - len(runs)
        if missing > 0:
            out.append("%s: %d of %d runs never started" % (rt, missing, planned[rt]))
        undone = [l for l in runs if l.get("verdict") == "not run" and not str(l.get("why") or "").startswith(CLOUD_WHY)]
        unjudged = [l for l in runs if l.get("verdict") in UNJUDGED]
        if undone:
            whys = sorted({str(l.get("why") or "no reason given").split(":")[0] for l in undone})
            out.append("%s: %d of %d runs not run (%s)" % (rt, len(undone), len(runs), "; ".join(whys)))
        if len(unjudged) > ERRORS_TOLERATED * len(runs):
            out.append("%s: %d of %d runs ended in an error or with no grader's verdict" % (rt, len(unjudged), len(runs)))
    return out


def undone(lines):
    """The runs a resume runs again: those that ended in an error or with no grader's verdict, or did not
    run (a cloud case's aside)."""
    return sorted({run_key(l) for l in run_lines(lines) if l.get("verdict") in UNJUDGED or (
        l.get("verdict") == "not run" and not str(l.get("why") or "").startswith(CLOUD_WHY))}, key=str)


def merge(lines, newer):
    """`lines` with each run that `newer` ran again replaced by its newer line. A newer line that did not
    run takes no place: the older one stays (still to run again, or an error within the tenth tolerated),
    so a resume cut short never makes a whole launch less whole."""
    done = [l for l in run_lines(newer) if l.get("verdict") != "not run"]
    keys = {run_key(l) for l in done}
    return [l for l in lines if not (is_run(l) and run_key(l) in keys)] + done


def records(side):
    """Each launch, with its own lines (the final set's among them, which the harness reads and whoever
    tunes never does) and `merged`: its lines with what its resumes ran again in their place."""
    d = os.path.join(side, "results")
    recs = {}
    names = set()
    for folder in (d, os.path.join(d, "final")):  # a launch stopped early may have lines of the final set alone
        if os.path.isdir(folder):
            names |= {f for f in os.listdir(folder) if f.endswith(".jsonl")}
    for f in sorted(names):
        lines = _read_lines(os.path.join(d, f)) + _read_lines(os.path.join(d, "final", f))
        header = next((l for l in reversed(lines) if l.get("type") == "launch"), None)
        recs[f[:-6]] = {"id": f[:-6], "header": header, "lines": lines, "merged": list(lines), "resumed_by": []}
    for rec in sorted(recs.values(), key=lambda r: r["id"]):  # a launch's id begins with its start, so this is their order
        target = recs.get((rec["header"] or {}).get("resumes")  # a resume stopped before its closing line says it in its runs
                          or next((l["resumes"] for l in rec["lines"] if l.get("resumes")), ""))
        if target is not None:
            target["merged"] = merge(target["merged"], rec["lines"])
            target["resumed_by"].append(rec["id"])
    return recs


def by_design(header):
    """Whether a launch was meant whole: every case, as often as each asks, with the checks, and not broken.
    Before the harness wrote this apart, `complete` said it."""
    h = header or {}
    return (h.get("mode") in ("audit", "baseline", "light") and not h.get("broke")
            and bool(h.get("by_design", h.get("complete"))))


def whole(rec, runtime=None):
    """A launch, with its resumes, is whole when it was meant whole, its later steps ran (an audit's blocks
    and director), and its runs have no gap (on `runtime` alone, when given)."""
    h = rec.get("header") or {}
    return (by_design(h) and h.get("steps_whole", True) is not False
            and not gaps(rec["merged"], runtime, h.get("planned")))


def last_whole(side, modes=("audit", "baseline", "light"), runtime=None):
    """The last launch of one of `modes` that ran whole, with its resumes; None before the first."""
    recs = [r for r in records(side).values() if (r["header"] or {}).get("mode") in modes and whole(r, runtime)]
    return max(recs, key=lambda r: r["header"].get("started", "")) if recs else None


def last_audit(side):
    """The revisions of the last whole audit (or baseline), for what changed since."""
    rec = last_whole(side)
    if rec is None:
        return None
    return {k: (v or {}).get("commit") for k, v in (rec["header"].get("revisions") or {}).items()}
