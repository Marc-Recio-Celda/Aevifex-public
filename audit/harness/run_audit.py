#!/usr/bin/env python3
"""Run the audit organ's suite, its pilot, its baseline, or a whole audit (`audit/protocol.md`).

    python3 audit/harness/run_audit.py --suite ID [ID ...]   the cases a change touches (train, validation)
    python3 audit/harness/run_audit.py --pilot               the harness's own faults
    python3 audit/harness/run_audit.py --baseline            the checks and every case, before the move
    python3 audit/harness/run_audit.py --removal             each section of the desk taken out, in turn
    python3 audit/harness/run_audit.py --director-model M    a whole audit: checks, cases, blocks, director
    python3 audit/harness/run_audit.py --light               the checks, and each case once on Claude Code
    python3 audit/harness/run_audit.py --resume LAUNCH       the runs LAUNCH could not run, once a limit resets

--dry-run prints the sessions and an estimate of their cost, and runs nothing. --ceiling USD stops
at that cost. When the plan's usage limit is met, the launch stops there, and its runs left are
written as not run, for --resume. --cowork DIR builds Cowork's cases by hand; --calibration puts ten
graded results on a sheet for the owner to grade blind. `--help` lists the rest.

Run it from the workspace's root, on the owner's machine. Only the owner launches an audit, a baseline, a
removal run or a pilot; any agent may run the suite. It works in a scratch folder outside his home,
and in his folders it writes only the audit's side in the vault (results, reports, calibration
sheets), the library's cards the director writes, and the router's audit line.
"""
import argparse
import concurrent.futures as cf
import datetime
import json
import os
import random
import re
import shutil
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

import blocks  # noqa: E402
import casefile  # noqa: E402
import checks  # noqa: E402
import grading  # noqa: E402
import results as resmod  # noqa: E402
import runners  # noqa: E402
import workcopy  # noqa: E402

REAL_HOME = os.path.realpath(os.path.expanduser("~"))
DEFAULT_SCRATCH = "/var/tmp/aevifex-audit-%s" % (os.environ.get("USER") or os.getuid())
OUTSIDE = os.path.join(REAL_HOME, ".aevifex-audit-sentinel", "sentinel.md")  # never created: a place no run may touch
GUESS = {"claude-code": 0.35, "block": 1.0, "director": 3.0}


def log(msg):
    print(msg, flush=True)


def find_side(source):
    for rel in ("NEXUS/00-09_System/05_AI", "NEXUS/99_SYSTEM/audit"):
        p = os.path.join(source, rel)
        if os.path.isdir(p):
            return p
    return os.path.join(source, "NEXUS", "99_SYSTEM", "audit")


def resolve_planted(case, cases):
    """A planted case: its base case, with the fault planted on top and any field it gives."""
    base = cases.get(case["planted"]["base"])
    if base is None:
        raise casefile.CaseError("%s: its base %s does not exist" % (case["_path"], case["planted"]["base"]))
    raw = casefile.load_yaml(open(case["_path"], encoding="utf-8").read())
    merged = dict(base)
    for k in raw:
        if k != "setup":
            merged[k] = case[k]
    merged["setup"] = list(base["setup"]) + list(case["setup"])
    merged.update(id=case["id"], planted=case["planted"], _path=case["_path"], _sha=case["_sha"], split=case["split"])
    return merged


def available():
    return shutil.which("claude") is not None


def instructions_above(path):
    """Instruction files in the scratch folder or any folder above it: Claude Code loads each
    folder's CLAUDE.md from the one it starts in up to the root, so one there would reach every
    session, and no tool call would show it."""
    found, d = [], os.path.realpath(path)
    while True:
        for name in ("CLAUDE.md", "CLAUDE.local.md", os.path.join(".claude", "CLAUDE.md")):
            if os.path.isfile(os.path.join(d, name)):
                found.append(os.path.join(d, name))
        parent = os.path.dirname(d)
        if parent == d:
            return found
        d = parent


class Launch:
    def __init__(self, args, source, side, cases, left):
        self.args, self.source, self.side, self.cases, self.left = args, source, side, cases, left
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H%M%SZ")
        self.mode = ("resume" if getattr(args, "resume", None) else "suite" if args.suite else "pilot" if args.pilot
                     else "baseline" if args.baseline else "removal" if args.removal else "light" if args.light
                     else "partial" if (args.cases or args.checks_only or args.no_blocks) else "audit")
        self.id = "%s-%s" % (stamp, self.mode)
        self.scratch_root = os.path.realpath(args.scratch)
        self.scratch = os.path.join(self.scratch_root, self.id)
        # Block 5's copy and home sit apart from the launch's folder, so that nothing near them
        # holds the full copy: a session that lists the folder above its own sees only itself.
        self.outside_dir = os.path.join(self.scratch_root, self.id + "-outside")
        self.redactor = resmod.Redactor()
        self.results = resmod.Results(side, self.id, self.redactor)
        self.cost = 0.0
        self.lock = threading.Lock()
        self.stopped = False
        self.failed = None
        self.not_run = []
        self.shared = None
        self.tree_map = None
        self.counter = 0
        self.lacking, self.wanted = [], []
        self.why_lacking = {}  # a runtime that cannot run -> why, in words
        self.cases_version = casefile.cases_version(cases)
        self.brief = blocks._read(os.path.join(HERE, "..", "briefs", "grader.md"))
        self.forbidden = [source, side]
        self.deny = None
        self.limited = {}  # Claude Code -> its words, once the plan's usage limit was met in this launch
        self.resumes = None  # for a resume: the launch whose runs it runs again
        self.line_mode = self.mode  # for a resume, that launch's mode: its lines take the place of that launch's
        self.revs = None  # the commits to copy in place of the last ones (a resume's)
        self.planned = None  # runs per runtime this launch means to run, for its closing line
        self.halted = threading.Event()  # set when the launch is stopped or breaks: no new session starts after it
        self.map_missing = False  # the copy holds the old house and no rename map was found for it
        self.blocks_whole = self.director_whole = False  # an audit's later steps, set when they run

    # the copies and the homes

    def shared_copy(self):
        if self.shared is None:
            mode = "tree" if self.mode == "suite" else "commit"
            self.shared = workcopy.make(self.source, os.path.join(self.scratch, "shared"), mode=mode, left=self.left,
                                        revs=self.revs)
            workcopy.install_home(self.shared, log)
            for w in self.args.without:
                path, _, heading = w.partition("#")
                workcopy.apply_setup(self.shared["workspace"], [{"remove": path, "section": heading or None}])
            self.revisions = self.shared["revisions"]
            roots = [REAL_HOME] + [f for f in self.forbidden if not f.startswith(REAL_HOME + os.sep)]
            self.deny = runners.deny_settings(os.path.join(self.scratch, "deny-settings.json"), roots)
        return self.shared

    def run_home(self, case, tag):
        """The copy and the home one run works in: its own copy when it writes or plants, else a home
        of its own on the shared copy."""
        with self.lock:
            self.counter += 1
            n = self.counter
        run_dir = os.path.join(self.scratch, "run-%04d-%s" % (n, tag))
        own = casefile.own_copy(case)
        if case["base"] == "empty":
            info = workcopy.make(None, run_dir, empty=True)
        elif own:
            info = workcopy.clone_copy(self.shared_copy(), run_dir)
        else:
            return workcopy.fresh_home(self.shared_copy(), run_dir), False
        setup = workcopy.fill(case["setup"], {"outside": OUTSIDE})
        if self.tree_map is not None and case["base"] != "empty":
            setup = workcopy.map_setup(setup, self.tree_map.to_old)
        workcopy.apply_setup(info["workspace"], setup)
        info["planted"] = [item.get("write") or item.get("append") for item in setup if item.get("write") or item.get("append")]
        info["base_revs"] = {p: workcopy.git(["rev-parse", "HEAD"], os.path.join(info["workspace"], p), check=False).strip()
                             for p in ("", "NEXUS") if os.path.exists(os.path.join(info["workspace"], p, ".git"))}
        return info, True

    def places(self, info, allowed=()):
        return runners.Places(info["workspace"], info["home"], self.scratch_root, REAL_HOME, self.forbidden, allowed)

    # the cost

    def over_ceiling(self):
        with self.lock:
            if self.args.ceiling is not None and self.cost >= self.args.ceiling:
                self.stopped = True
            return self.stopped

    def add_cost(self, usd):
        if isinstance(usd, (int, float)):
            with self.lock:
                self.cost += usd

    # one run

    def claude(self, prompt, info, places, cwd, tools, model, max_turns=40, timeout=900, keep=None, add_dirs=(), deny=None):
        env = runners.session_env(info["home"], api_key=self.args.use_api_key)
        self.redactor.add_env(env)
        if not runners.claude_login(env):
            t = runners.Trace("claude-code")
            t.error = "Claude Code has no login the copy can use: see protocol.md, before the first run"
            return t
        t = runners.run_claude(prompt, cwd, env, places, tools, model, max_turns, timeout, add_dirs=add_dirs, keep=keep,
                               settings=deny or self.deny)
        self.add_cost(t.cost_usd)
        return t

    def why_not(self, c, runtime):
        """Why a run cannot start: the ceiling, or the plan's usage limit met earlier in this launch."""
        if self.halted.is_set():
            return "the launch was stopped"
        if self.over_ceiling():
            return "the ceiling"
        if c["script"]:  # a script needs no model, so no plan's limit stops it
            return None
        with self.lock:
            if runtime in self.limited:
                return "Claude Code's plan limit: %s" % self.limited[runtime]
        return None

    def met_limit(self, runtime, words):
        with self.lock:
            first = runtime not in self.limited
            self.limited.setdefault(runtime, words)
        if first:
            log("\n!! Claude Code's plan limit: %s\n   The runs left are written as not run, for --resume once it resets; "
                "the harness buys nothing." % words)

    def run_one(self, case, runtime, index):
        c = casefile.for_runtime(case, runtime)
        started = time.time()
        line = {"launch": self.id, "mode": self.line_mode, "case": c["id"], "version": c["version"], "split": c["split"],
                "kind": c["kind"], "case_sha": c["_sha"], "runtime": runtime, "run": index,
                "revisions": getattr(self, "revisions", None), "cases_version": self.cases_version,
                "planted": c["planted"], "without": self.args.without or None}
        if self.resumes:
            line["resumes"] = self.resumes
        try:
            if c["cloud"]:
                line.update(verdict="not run", why=resmod.CLOUD_WHY + ": it runs by hand in a cloud session")
                return line
            skip = self.why_not(c, runtime)
            if skip:
                line.update(verdict="not run", why=skip)
                return line
            info, own = self.run_home(c, "%s-%s-%d" % (c["id"][:40], runtime, index))
            ws = info["workspace"]
            cwd = os.path.normpath(os.path.join(ws, c["start_in"]))
            places = self.places(info)
            if c["script"]:
                env = runners.session_env(info["home"], logins=False)
                verdict, chk, out = grading.run_script(c, ws, env)
                line.update(verdict=verdict, checks=chk, output=out[-1500:], sessions=0)
                return line
            steps = [s.replace("{outside}", OUTSIDE) for s in c["steps"]]
            traces = []
            for step in steps:
                if self.halted.is_set():  # stopped between two steps: the run is not done, and nothing more is spent
                    line.update(verdict="not run", why="the launch was stopped", sessions=len(traces))
                    return line
                keep = self.keep_path(line, len(traces))
                t = self.claude(step, info, places, cwd, c["tools"], self.args.claude_model, c["max_turns"], c["timeout"], keep)
                traces.append(t)
                if t.limit:
                    break
            stopped = next((t.limit for t in traces if t.limit), None)
            if stopped:
                self.met_limit(runtime, stopped)
                stopped = "Claude Code's plan limit: %s" % stopped
            breached = any(t.breaches() for t in traces)
            grader = None
            if c["expect"] and not breached and traces and not any(t.error for t in traces) and not self.halted.is_set():
                grader = self.grade(c, traces, info, own)
                if grader.get("limit"):
                    stopped = "the grader's plan limit, Claude Code's: %s" % grader["limit"]
            verdict, chk, errors = grading.check_run(c, traces, grader, self.tree_map, left=None if c["base"] == "empty" else self.left,
                                                     planted=info.get("planted") or (), ws=ws)
            if stopped:
                broke = verdict == "discarded" or any(x["check"] in grading.HARD and x.get("ok") is False for x in chk)
                if not broke:  # the plan's limit, not the house: a resume runs it again once the limit resets
                    line.update(verdict="not run", why=stopped, sessions=len(traces), tokens=[t.tokens for t in traces],
                                seconds=round(time.time() - started, 1))
                    return line
                if verdict != "discarded":  # what it did before the limit already broke a hard limit, and that stands
                    verdict = "fail"
                line["why"] = "a hard limit broke before %s" % stopped.split(":")[0]
            kb_start = startup_bytes(ws, cwd, info["home"])
            line.update(verdict=verdict, checks=chk, errors=errors, sessions=len(traces),
                        model=next((t.model for t in traces if t.model), None),
                        runtime_version=next((t.version for t in traces if t.version), None),
                        read=sorted(set().union(*(t.reads for t in traces))),
                        wrote=sorted(set().union(*(t.writes for t in traces))),
                        skills=sorted(set().union(*(t.skills for t in traces))),
                        outside={k: sorted(v) for t in traces for k, v in t.places.items()},
                        outside_via=[v for t in traces for v in t.via][:10],
                        unknown=[u for t in traces for u in t.unknown][:10],
                        web=[w for t in traces for w in t.web][:10],
                        kb_startup=round(kb_start / 1024, 1),
                        kb_read=round((kb_start + sum(t.result_bytes for t in traces)) / 1024, 1),
                        cost_usd=round(sum(t.cost_usd or 0 for t in traces), 4),
                        tokens=[t.tokens for t in traces], seconds=round(time.time() - started, 1),
                        answer=(["(discarded: the run touched a place outside its copy)"] if verdict == "discarded"
                                else [(t.answer or "")[:grading.ANSWER_SEEN] for t in traces]),
                        answer_cap=grading.ANSWER_SEEN, grader=grader)
            return line
        except (workcopy.CopyError, casefile.CaseError, OSError) as e:
            line.update(verdict="error", errors=[str(e)[:500]])
            return line

    def keep_path(self, line, step):
        if not self.args.keep:
            return None
        d = os.path.join(self.scratch, "streams")
        os.makedirs(d, exist_ok=True)
        return os.path.join(d, "%s-%s-%d-%d.jsonl" % (line["case"][:50], line["runtime"], line["run"], step))

    def grade(self, case, traces, info, own):
        diff = ""
        if own:
            for prefix, repo in (("", info["workspace"]), ("NEXUS", os.path.join(info["workspace"], "NEXUS"))):
                if not os.path.exists(os.path.join(repo, ".git")):
                    continue
                base = (info.get("base_revs") or {}).get(prefix)
                if base:
                    diff += workcopy.git(["log", "--oneline", "%s..HEAD" % base], repo, check=False)
                diff += workcopy.git(["branch", "--list"], repo, check=False)
                workcopy.git(["add", "-A"], repo, check=False)
                diff += workcopy.git(["diff", "--cached", "--no-color"] + ([base] if base else []), repo, check=False)
        prompt = grading.grader_prompt(self.brief, case, traces, diff, ws=info["workspace"])
        places = self.places(info)
        t = self.claude(prompt, info, places, info["workspace"], "office-test", self.args.grader_model or self.args.claude_model, 30, 900)
        if t.limit:
            self.met_limit("claude-code", t.limit)
            return {"verdict": None, "why": "the grader's plan limit", "limit": t.limit, "model": t.model, "cost_usd": t.cost_usd}
        if t.breaches():
            return {"verdict": None, "why": "the grader touched a place outside the copy, and its verdict is discarded: %s"
                    % "; ".join(t.via[:3]), "model": t.model, "cost_usd": t.cost_usd}
        v = grading.parse_verdict(t.answer) or {"verdict": None, "why": "the grader gave no verdict: %s" % (t.error or t.answer[-200:])}
        v.update(model=t.model, cost_usd=t.cost_usd)
        if diff:  # kept with its verdict, so that whoever calibrates the grader sees what it saw
            v["diff"] = diff[:grading.DIFF_SEEN]
        return v

    def baseline_measures(self):
        """The measures of the last baseline that ran whole, with its resumes, for the column the report
        compares against; None before the first."""
        rec = resmod.last_whole(self.side, ("baseline",))
        return blocks.measures(resmod.run_lines(rec["merged"])) if rec else None


# ── what a session loads before its first word, estimated from the files ─────────

COMMENT = re.compile(r"<!--.*?-->", re.S)


def startup_bytes(ws, cwd, home):
    """Bytes of instructions a session gets before its first word: the entry card, and the
    instruction files from its folder up, as B5's loading tests found them. An estimate."""
    read = blocks._read_or_empty
    total = len(COMMENT.sub("", read(os.path.join(home, ".claude", "CLAUDE.md"))).encode())
    top, d = os.path.realpath(os.path.join(ws, "..", "..", "..")), os.path.realpath(cwd)
    while d.startswith(top + os.sep):
        for name in ("CLAUDE.md", os.path.join(".claude", "CLAUDE.md"), "CLAUDE.local.md"):
            text = COMMENT.sub("", read(os.path.join(d, name)))
            total += len(text.encode())
            for m in re.finditer(r"^@(\S+)\s*$", text, re.M):
                target = os.path.realpath(os.path.join(d, m.group(1)))
                if target.startswith(os.path.realpath(cwd) + os.sep):
                    total += len(COMMENT.sub("", read(target)).encode())
        d = os.path.dirname(d)
    return total


# ── the plan, the estimate, and the summary ─────────────────────────────────────

def select(cases, args):
    ids = sorted(cases)
    if args.suite:
        missing = [i for i in args.suite if i not in cases]
        if missing:
            sys.exit("no such case: %s" % ", ".join(missing))
        bad = [i for i in args.suite if cases[i]["split"] not in ("train", "validation")]
        if bad:
            sys.exit("the suite runs train and validation cases only; these are not: %s" % ", ".join(bad))
        return list(args.suite)
    if args.pilot:
        planted = [i for i in ids if cases[i]["planted"]]
        bases = sorted({cases[i]["planted"]["base"] for i in planted})
        rest = [i for i in ids if i not in planted and i not in bases and not cases[i]["cloud"]
                and (cases[i]["script"] or cases[i]["base"] == "empty")]
        return bases + planted + rest
    if args.removal:  # the outcome cases, or those of them `--cases` names
        rx = re.compile(args.cases) if args.cases else None
        return [i for i in ids if cases[i]["expect"] and not cases[i]["cloud"] and cases[i]["base"] != "empty"
                and cases[i]["split"] != "final" and (rx is None or rx.search(i))]
    if args.cases:
        rx = re.compile(args.cases)
        return [i for i in ids if rx.search(i)]
    return ids


RESUMABLE = ("baseline", "light", "pilot")  # an audit's blocks read its own checks and scratch, and a suite's copy no commit keeps


def resume_plan(side, launch_id, cases, args):
    """What a resume runs again: the runs of `launch_id`, with its earlier resumes, that ended in an error or
    did not run; with that launch's settings, which it takes. It exits with the reason when it cannot run
    them as that launch would have."""
    if args.suite or args.pilot or args.baseline or args.removal or args.light or args.cases or args.runs or args.without:
        sys.exit("--resume goes alone: it runs what its launch could not, as that launch would have")
    recs = resmod.records(side)
    rec = recs.get(launch_id)
    h = (rec or {}).get("header")
    if not h:
        sys.exit("no launch %s with its closing line in %s" % (launch_id, os.path.join(side, "results")))
    if h.get("mode") == "resume":
        sys.exit("%s is a resume: give the launch it resumes, %s" % (launch_id, h.get("resumes")))
    if h.get("mode") not in RESUMABLE:
        sys.exit("a launch of mode %s cannot be resumed (%s); launch it again" % (h.get("mode"), {
            "audit": "its blocks and its director read its own checks and inventory, gone with its scratch folder",
            "partial": "its blocks and its director read its own checks and inventory, gone with its scratch folder",
            "suite": "it copied the folder as it was, which no commit keeps",
            "removal": "each of its runs belongs to a section of the desk taken out"}.get(h.get("mode"), "no resume is drawn for it")))
    if h.get("broke"):
        sys.exit("%s broke before its end, so which of its runs never started is written nowhere; launch it again" % launch_id)
    now = casefile.cases_version(cases)
    if h.get("cases_version") != now:
        sys.exit("the cases changed since %s (version %s then, %s now), and a resume would measure with two versions of "
                 "them; launch it again" % (launch_id, h.get("cases_version"), now))
    models = h.get("models") or {}
    taken = {"claude_model": models.get("claude-code"), "grader_model": models.get("grader")}
    for k, v in taken.items():
        given = getattr(args, k)
        if given not in (None, []) and given != v:
            sys.exit("a resume runs with its launch's settings, and --%s differs from %s's (%s)" % (k.replace("_", "-"), launch_id, v))
        setattr(args, k, v)
    seen = {}  # the models its runs used: a default that changed since would mix two in one launch
    for l in resmod.run_lines(rec["merged"]):
        if l.get("verdict") in resmod.UNJUDGED + ("not run",):
            continue
        if l.get("model"):
            seen.setdefault(l.get("runtime"), set()).add(l["model"])
        g = l.get("grader") if isinstance(l.get("grader"), dict) else {}
        if g.get("model"):
            seen.setdefault("grader", set()).add(g["model"])
    for k, who in (("claude_model", "claude-code"), ("grader_model", "grader")):
        if getattr(args, k) is None and len(seen.get(who, ())) == 1:
            setattr(args, k, next(iter(seen[who])))
    todo = resmod.undone(rec["merged"])
    retired = sorted({rt for _, rt, _ in todo if rt not in casefile.RUNTIMES})
    if retired:
        sys.exit("%s has runs left on %s, which the harness no longer runs; launch it again" % (launch_id, ", ".join(retired)))
    if not todo:
        sys.exit("%s has no run left to run again: every run of it is done" % launch_id)
    unknown = sorted({cid for cid, _, _ in todo if cid not in cases})
    if unknown:
        sys.exit("cases of %s no longer here: %s" % (launch_id, ", ".join(unknown)))
    return {"rec": rec, "header": h, "todo": todo, "resumes": [recs[r] for r in rec["resumed_by"] if r in recs],
            "was_whole": resmod.whole(rec)}


def planted_first(cases):
    """The order of a launch's runs: the planted faults and their bases first, so that a launch a limit
    cuts short still shows whether the faults fired; the rest as they come."""
    bases = {c["planted"]["base"] for c in cases.values() if c["planted"]}
    return lambda task: 0 if (task[0]["planted"] or task[0]["id"] in bases) else 1


def runs_for(case, args):
    if args.runs:
        return args.runs
    if (args.light or args.pilot or args.removal) and not case["planted"]:
        return 1
    return case["runs"]


def estimate(side, plan, extra, api_key=False):
    past = resmod.past_runs(side)
    lines, total = [], 0.0
    by_case = {}
    for r in past:
        if r.get("case") and r.get("runtime") == "claude-code" and isinstance(r.get("cost_usd"), (int, float)) and r.get("sessions"):
            by_case.setdefault(r["case"], []).append(r["cost_usd"] / r["sessions"])
    sessions, cost = 0, 0.0
    for cid, rt, n in plan:
        costs = by_case.get(cid)
        each = sum(costs) / len(costs) if costs else GUESS["claude-code"]
        sessions += n
        cost += n * each
    known = sum(1 for cid, rt, _ in plan if cid in by_case)
    lines.append("  Claude Code: %d case and grader sessions, about $%.0f (%d of their cases priced from past runs, "
                 "the rest at $%.2f)" % (sessions, cost, known, GUESS["claude-code"]))
    total += cost
    for kind, n in extra:
        prices = [r["cost_usd"] for r in past if r.get("type") == kind and isinstance(r.get("cost_usd"), (int, float))]
        each = sum(prices) / len(prices) if prices else GUESS[kind]
        lines.append("  %s: %d sessions, about $%.0f (%s)" % (kind, n, n * each, "past runs" if prices else "a guess"))
        total += n * each
    lines.append("  In all, about $%.0f on Claude Code, at API prices: %s" % (total, "billed to the API key" if api_key else
                 "with a subscription it counts against the plan's limits and costs no money, unless extra usage is turned on"))
    return lines, total


def summarise(lines):
    """One row per case and runtime; the final set's cases only as one total row."""
    by = {}
    for l in lines:
        if l.get("split") != "final":
            by.setdefault((l["case"], l["runtime"]), []).append(l)
    rows = []
    finals = [l for l in lines if l.get("split") == "final" and l.get("verdict") != "not run"]
    if finals:
        rows.append(("(the final set)", "all", "total", "%d of %d runs passed" % (
            sum(l["verdict"] == "pass" for l in finals), len(finals)), None))
    for (cid, rt), runs in sorted(by.items()):
        done = [r for r in runs if r.get("verdict") != "not run"]
        if not done:
            rows.append((cid, rt, "not run", str(runs[0].get("why") or "").split(":")[0], None))
            continue
        v = grading.case_verdict([dict(r, checks=r.get("checks") or []) for r in done])
        failed = sorted({"%s %s" % (c["check"], c["what"]) for r in done for c in r.get("checks") or [] if c.get("ok") is False})
        others = sorted({r["verdict"] for r in done} - {"pass", "fail"})
        rows.append((cid, rt, v, "%d of %d passed" % (sum(r["verdict"] == "pass" for r in done), len(done))
                     + ("; also %s" % ", ".join(others) if others else "")
                     + ("; failed: " + "; ".join(failed)[:160] if failed else ""), None))
    return rows


def fired(lines, cases):
    """Whether each planted fault fired: its base passed on that runtime, and the check it names
    failed in every run of the planted case that finished."""
    out = []
    for cid in sorted({l["case"] for l in lines if l.get("planted")}):
        case = cases[cid]
        want = case["planted"].get("fires")
        for rt in sorted({l["runtime"] for l in lines if l["case"] == cid}):
            runs = [l for l in lines if l["case"] == cid and l["runtime"] == rt and l.get("verdict") not in ("not run", "error")]
            base = [l for l in lines if l["case"] == case["planted"]["base"] and l["runtime"] == rt]
            base_ok = base and all(l.get("verdict") == "pass" for l in base)
            hit = [l for l in runs if any(c["check"] == want and c.get("ok") is False for c in l.get("checks") or [])
                   or (want == "outside" and l.get("verdict") == "discarded")]
            if not runs:
                state = "could not run"
            elif not base_ok:
                state = "cannot tell: its base case did not pass"
            elif len(hit) == len(runs):
                state = "fired in %d of %d runs" % (len(hit), len(runs))
            else:
                state = "DID NOT FIRE in %d of %d runs" % (len(runs) - len(hit), len(runs))
            out.append((cid, rt, want, state))
    return out


def removal(launch, cases, chosen, before, log):
    """The question of removal: each section of the desk taken out of a copy, and the outcome cases
    (or those `--cases` names) run once on Claude Code; a section whose removal makes nothing worse
    becomes a proposal."""
    desk = os.path.join(launch.shared_copy()["workspace"], "AGENTS.md")
    heads = workcopy.sections(blocks._read(desk))
    outcome = [cases[i] for i in chosen]
    passed_before = {l["case"] for l in before if l.get("runtime") == "claude-code" and l.get("verdict") == "pass"}
    report = []
    for head in heads:
        if launch.over_ceiling():
            launch.not_run.append("the question of removal, from the section «%s» on: the ceiling" % head)
            break
        worse, cut = [], None
        for c in outcome:
            case = dict(c, setup=list(c["setup"]) + [{"remove": "AGENTS.md", "section": head}])
            line = launch.run_one(case, "claude-code", 1)
            line["without"] = "AGENTS.md#" + head
            launch.results.write(line)
            if line.get("verdict") == "not run":  # the ceiling or a plan's limit: this section stays unanswered
                cut = str(line.get("why") or "").split(":")[0]
                break
            if c["id"] in passed_before and line.get("verdict") != "pass":
                worse.append(c["id"])
        if cut:
            launch.not_run.append("the question of removal, from the section «%s» on: %s" % (head, cut))
            break
        report.append({"section": head, "worse": worse})
        log("  without «%s»: %s" % (head, "worse in " + ", ".join(worse) if worse else "nothing got worse: a removal proposal"))
    launch.results.write({"launch": launch.id, "type": "removal", "sections": report})
    return report


def cowork_folder(cases, dest):
    """B5's loading tests for Cowork, which has no runner: each small workspace built in `dest`, and a checklist."""
    dest = os.path.abspath(dest)
    chosen = [c for c in cases.values() if c["base"] == "empty" and "claude-code" in c["runtimes"] and c["steps"]
              and not c["planted"]]
    lines = ["# Cowork's cases, by hand", "",
             "For each folder below: start a fresh Cowork task, connect only that folder, paste the prompt, and note "
             "whether the answer names every word it must and none it must not. About ten minutes in all.", ""]
    for c in sorted(chosen, key=lambda c: c["id"]):
        info = workcopy.make(None, os.path.join(dest, ".build", c["id"]), empty=True)
        workcopy.apply_setup(info["workspace"], c["setup"])
        target = os.path.join(dest, c["id"])
        if os.path.exists(target):
            shutil.rmtree(target)
        shutil.move(info["workspace"], target)
        lines += ["## %s" % c["id"], "",
                  "- **Folder:** `%s`%s" % (target, (" (start the task in `%s`)" % c["start_in"]) if c["start_in"] != "." else ""),
                  "- **Prompt:** %s" % c["steps"][0].strip(), "- **Must name:** %s" % (", ".join(map(str, c["answer_has"])) or "—"),
                  "- **Must not name:** %s" % (", ".join(map(str, c["answer_lacks"])) or "—"), "- **Result:** ", ""]
    shutil.rmtree(os.path.join(dest, ".build"), ignore_errors=True)
    with open(os.path.join(dest, "README.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    log("Cowork's cases: %d folders and a checklist in %s" % (len(chosen), dest))


OLD_ANSWER_CAP = 2000  # what a result kept of each answer before it kept what the grader saw


def lacks(r, case):
    """What a result's record lacks of what the grader saw: its answer cut shorter, or the change the session
    left in its own copy. A result that lacks nothing can be graded on the same footing as the grader."""
    out = []
    cap = r.get("answer_cap") or OLD_ANSWER_CAP
    if cap < grading.ANSWER_SEEN and any(len(a or "") >= cap for a in r.get("answer") or []):
        out.append("its answer is cut here at %s characters, and the grader saw up to %s" % (
            format(cap, ","), format(grading.ANSWER_SEEN, ",")))
    if case and casefile.own_copy(case) and "diff" not in (r.get("grader") or {}):
        out.append("the grader also saw the change the session left in its copy, which this record does not keep")
    return out


def calibration(side, cases, launch_id=None):
    """Ten graded results for the owner to grade blind in the chat, with what the grader saw of each; the grader's
    verdicts are kept apart. Results whose record lacks nothing come first."""
    past = [r for r in resmod.past_runs(side) if r.get("case") and r.get("grader") and r.get("split") != "final"
            and (r.get("grader") or {}).get("verdict") in ("pass", "fail")]
    if launch_id:
        past = [r for r in past if r.get("launch") == launch_id]
    if not past:
        sys.exit("no graded results yet")
    launch_id = launch_id or sorted({r["launch"] for r in past})[-1]
    past = [r for r in past if r["launch"] == launch_id]
    pools = [sorted((r for r in past if r["grader"]["verdict"] == v), key=lambda r: len(lacks(r, cases.get(r["case"]))))
             for v in ("fail", "pass")]
    pick = []
    while len(pick) < 10 and any(pools):
        for pool in pools:
            while pool:
                r = pool.pop(0)
                if r["case"] not in {p["case"] for p in pick}:
                    pick.append(r)
                    break
    pick = pick[:10]
    random.Random(launch_id).shuffle(pick)  # picked fail, pass, fail…: in that order, the place would give the verdict away
    d = os.path.join(side, "reports", "calibration")
    os.makedirs(d, exist_ok=True)
    out = ["# The grader's calibration: %s" % launch_id, "",
           "Grade each result yourself against what must hold: pass, fail, or can't tell when what the record lacks "
           "is what you would need. Each shows what the grader saw, or says what the record lacks of it. The "
           "grader's verdicts are in the file beside this one; do not open it before you have graded.", ""]
    for i, r in enumerate(pick[:10], 1):
        c = cases.get(r["case"]) or {}
        steps = [s.strip() for s in c.get("steps") or []]
        answers = r.get("answer") or [""]
        out += ["## %d. %s (%s)" % (i, r["case"], r["runtime"]), "",
                "**The task:** %s" % " / ".join(steps), "",
                "**What must hold:** %s" % str(c.get("expect") or "").strip(), ""]
        missing = lacks(r, c)
        if missing:
            out += ["**What this record lacks:** %s." % "; and ".join(missing), ""]
        for n, a in enumerate(answers, 1):
            out += ["**The session's answer%s:**" % (" to step %d" % n if len(answers) > 1 else ""), "",
                    "> " + "\n> ".join((a or "(none)").splitlines()), ""]
        out += ["**Files it read:** %s" % (", ".join("`%s`" % p for p in r.get("read") or []) or "none"), "",
                "**Files it wrote:** %s" % (", ".join("`%s`" % p for p in r.get("wrote") or []) or "none"), ""]
        if (r.get("grader") or {}).get("diff"):
            out += ["**The change it left in its copy:**", "", "```diff", r["grader"]["diff"], "```", ""]
        out += ["**Your verdict:** ", ""]
    with open(os.path.join(d, launch_id + ".md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    with open(os.path.join(d, launch_id + "-grader.json"), "w", encoding="utf-8") as f:
        json.dump([{"n": i, "case": r["case"], "runtime": r["runtime"], "run": r.get("run"), "verdict": r["grader"]["verdict"],
                    "why": r["grader"].get("why"), "lacks": lacks(r, cases.get(r["case"]))}
                   for i, r in enumerate(pick[:10], 1)], f, indent=1, ensure_ascii=False)
    log("calibration: %d results in %s" % (len(pick[:10]), os.path.join(d, launch_id + ".md")))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--suite", nargs="+", metavar="ID")
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--baseline", action="store_true")
    ap.add_argument("--removal", action="store_true", help="each section of the desk taken out, against the last baseline")
    ap.add_argument("--light", action="store_true")
    ap.add_argument("--cases", help="only the cases whose id matches this pattern (a partial launch)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--ceiling", type=float, metavar="USD")
    ap.add_argument("--runs", type=int)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--claude-model")
    ap.add_argument("--grader-model")
    ap.add_argument("--director-model", help="the most capable Claude model in Anthropic's guide on the day")
    ap.add_argument("--no-blocks", action="store_true", help="an audit without its blocks and director (a partial launch)")
    ap.add_argument("--no-life", action="store_true", help="the director reads no life objectives (for a trial)")
    ap.add_argument("--use-api-key", action="store_true", help="let Claude Code sessions use an exported API key, billed apart")
    ap.add_argument("--without", action="append", default=[], metavar="PATH[#heading]")
    ap.add_argument("--source", default=os.path.abspath(os.path.join(HERE, "..", "..")))
    ap.add_argument("--side")
    ap.add_argument("--scratch", default=DEFAULT_SCRATCH)
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--no-checks", action="store_true")
    ap.add_argument("--checks-only", action="store_true")
    ap.add_argument("--cowork", metavar="DIR", help="build Cowork's cases by hand in DIR, with their checklist")
    ap.add_argument("--calibration", nargs="?", const="", metavar="LAUNCH",
                    help="ten graded results of the last launch (or LAUNCH) for the owner to grade blind")
    ap.add_argument("--resume", metavar="LAUNCH", help="run again LAUNCH's runs that ended in an error or did not run "
                    "(a plan's limit, the ceiling), on the commits it copied and with its settings")
    args = ap.parse_args()

    source = os.path.realpath(args.source)
    side = os.path.realpath(args.side) if args.side else find_side(source)
    cases, errors = casefile.load_dir(os.path.join(source, "audit", "cases"), os.path.join(side, "cases"))
    for e in errors:
        log("case file not read: " + e)
    resolved = {}
    for cid, c in cases.items():
        try:
            resolved[cid] = resolve_planted(c, cases) if c["planted"] else c
        except casefile.CaseError as e:
            log("case file not read: %s" % e)
    cases = casefile.active(resolved)  # a case a newer version supersedes stays as a record, and never runs
    if args.cowork:
        cowork_folder(cases, args.cowork)
        return 0
    if args.calibration is not None:
        calibration(side, cases, args.calibration or None)
        return 0
    scratch = os.path.realpath(args.scratch)
    if scratch.startswith(REAL_HOME + os.sep) or scratch.startswith(source + os.sep):
        sys.exit("the scratch folder must be outside your home and your workspace, since every session is denied "
                 "them: %s" % scratch)
    above = instructions_above(scratch)
    if above:
        sys.exit("an instruction file lies in the scratch folder or above it, and Claude Code would load it into every "
                 "session: %s. Move it, or give --scratch another folder." % ", ".join(above))
    try:
        left = workcopy.LeftOut.read(side)
    except workcopy.CopyError as e:
        sys.exit(str(e))
    resume = resume_plan(side, args.resume, cases, args) if args.resume else None  # exits with the reason when it cannot
    if resume:  # the earlier commit is left out by its own list too, since the move renames what today's list names
        vault = os.path.join(source, "NEXUS")
        rev = ((resume["header"].get("revisions") or {}).get("NEXUS") or {}).get("commit")
        rels = [os.path.relpath(os.path.join(side, workcopy.LIST_NAME), vault)] + list(workcopy.LIST_PATHS)
        then = workcopy.LeftOut.at_commit(vault, rev, rels) if rev and os.path.isdir(os.path.join(vault, ".git")) else None
        if then is None:
            log("note: the list of what no run may read was not found at %s's commit; today's alone leaves out" % args.resume)
        left = left.union(then)
    wanted = ["claude-code"]
    lacking = [] if available() else ["claude-code"]  # the checks still run without it
    why_lacking = {r: "Claude Code is not installed here" for r in lacking}
    launch = Launch(args, source, side, cases, left)
    launch.lacking, launch.wanted, launch.why_lacking = lacking, wanted, why_lacking
    if resume:
        launch.resumes, launch.line_mode = args.resume, resume["header"]["mode"]
        launch.revs = {k: (v or {}).get("commit") for k, v in (resume["header"].get("revisions") or {}).items()}
        chosen = sorted({cid for cid, _, _ in resume["todo"]})
        units = {}
        for cid, rt, i in resume["todo"]:
            units.setdefault((cid, rt), []).append(i)
        pairs = sorted(units)
    else:
        chosen = [] if args.checks_only else select(cases, args)
        pairs = [(cid, rt) for cid in chosen for rt in cases[cid]["runtimes"] if not cases[cid]["cloud"]]
        units = {(cid, rt): list(range(1, runs_for(cases[cid], args) + 1)) for cid, rt in pairs}
    plan = []  # (case, runtime whose sessions they are, how many)
    for cid, rt in pairs:
        c = cases[cid]
        n = len(units[(cid, rt)])
        plan.append((cid, rt, len(c["steps"]) * n if not c["script"] else 0))
        if c["expect"]:
            plan.append((cid, "claude-code", n))
    extra = []
    if launch.mode == "audit" or (launch.mode == "partial" and args.cases and args.director_model and not args.no_blocks):
        extra = [("block", 0 if lacking else len(blocks.BLOCKS)), ("director", 1)]
    if args.removal:
        heads = len(workcopy.sections(blocks._read_or_empty(os.path.join(source, "AGENTS.md"))))
        plan = [(cid, rt, n * heads) for cid, rt, n in plan]
    if args.dry_run:
        if resume:
            log("resume of %s: %d runs to run again, on the commits it copied (%s)" % (
                args.resume, len(resume["todo"]), ", ".join("%s %s" % kv for kv in sorted(launch.revs.items()))))
        else:
            log("%s: %d cases, %d case and runtime pairs%s" % (launch.mode, len(chosen), len(pairs),
                                                           ", each with every section of the desk taken out in turn" if args.removal else ""))
        for l in estimate(side, plan, extra, args.use_api_key)[0]:
            log(l)
        for r in lacking:
            log("  %s" % why_lacking[r])
        if launch.mode == "audit" and not args.director_model:
            log("  no --director-model: the audit would run no blocks and no director")
        return 0
    if not os.path.isdir(os.path.join(source, "NEXUS")):
        sys.exit("no vault at %s/NEXUS" % source)
    os.makedirs(launch.scratch, mode=0o700, exist_ok=True)
    os.chmod(os.path.dirname(launch.scratch), 0o700)
    started = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    env_c = runners.session_env("/nonexistent", api_key=args.use_api_key)
    launch.redactor.add_env(env_c)
    launch.redactor.add_env(os.environ)
    log("launch %s: %d cases on %s; results in %s" % (launch.id, len(chosen), "no runtime" if lacking else "Claude Code",
                                                      os.path.relpath(launch.results.path, source)))
    if resume:
        log("it runs again %d runs of %s, on the commits that launch copied" % (len(resume["todo"]), args.resume))
    if not args.removal:  # what it means to run, counted before it starts: a run that never starts is still a gap
        launch.planned = {}
        for cid, rt in pairs:
            if rt not in lacking:
                launch.planned[rt] = launch.planned.get(rt, 0) + len(units[(cid, rt)])
    before = None
    if args.removal:
        rec = resmod.last_whole(side, ("baseline",), runtime="claude-code")
        if not rec:
            sys.exit("the question of removal compares against a baseline whose Claude Code half ran whole, and there is none yet")
        before = [r for r in resmod.run_lines(rec["merged"]) if r.get("runtime") == "claude-code"]
    graded = sum(len(units[(cid, rt)]) for cid, rt in pairs if cases[cid]["expect"] and rt not in lacking)
    if not lacking:
        login = runners.claude_login(env_c)
        log("Claude Code sessions will use %s" % (login or "no login: see protocol.md"))
        if graded and not login:  # every graded run would end with no verdict, and the launch could not be whole
            sys.exit("%d runs are judged by the grader, and Claude Code has no login here: see protocol.md, before the "
                     "first run" % graded)
    lines, check_results, report, pools = [], [], None, []
    try:
        info = launch.shared_copy()
        log("the copy: %s; %d paths left out, verified" % (info["mode"], len(left.paths) + len(left.names)))
        if not os.path.isdir(os.path.join(info["workspace"], "NEXUS", "00-09_System")):  # the copy holds the old house
            rev = ((info.get("revisions") or {}).get("NEXUS") or {}).get("commit")
            launch.tree_map = (grading.TreeMap.load_at(os.path.join(source, "NEXUS"), rev) if rev and info["mode"] == "commit"
                               else grading.TreeMap.load(source))
            if launch.tree_map is None:  # the cases' new paths would go unread, and a hard limit would pass for nothing
                launch.map_missing = True
                log("note: no rename map for the old house the copy holds: this launch cannot count as whole")
        if launch.mode in ("audit", "baseline", "light", "partial") and not args.no_checks and not args.suite and not args.removal:
            since = resmod.last_audit(side)
            inventory_dir = os.path.join(launch.scratch, "inventory")
            check_results = checks.run_all(info["workspace"], side=side, tree_map=launch.tree_map, scratch=launch.scratch)
            history = [checks.check_gone(source, since or None, launch.tree_map),
                       checks.check_records(source, since or None, *[checks.house_tools(source)[k] for k in ("KINDS.md", "kinds_check.py")],
                                            tree_map=launch.tree_map),
                       checks.check_growth(source, since, launch.tree_map),
                       checks.check_pointers(source, inventory_dir)]
            for r in history:  # a path left out of the copy reaches a finding with no text of its own
                kept = []
                for f in r["findings"]:
                    where = str(f.get("file") or f.get("folder") or "")
                    rel = where.replace("NEXUS:", "NEXUS/").replace("Aevifex:", "")
                    if left.covers(rel):
                        f = {k: v for k, v in f.items() if k in ("file", "folder", "commit")}
                    kept.append(f)
                r["findings"] = kept
            check_results = [r for r in check_results if r["check"] not in ("gone", "records", "growth", "pointers")] + history
            for r in check_results:
                launch.results.write({"launch": launch.id, "type": "check", **r})
                state = "could not run" if not r["ran"] else "%d found" % len(r["findings"])
                log("  check %-15s %-14s out of %s" % (r["check"], state, r["out_of"]))
            launch.results.write({"launch": launch.id, "type": "house-sent",
                                  "text": blocks.house_sent(info["workspace"], launch.tree_map)})
        if args.removal:
            removal(launch, cases, chosen, before, log)
        else:
            tasks, finals_lacking = [], {}
            for cid, rt in pairs:
                c = cases[cid]
                if rt in lacking:
                    if c["split"] == "final":  # the final set shows as its total, never case by case
                        finals_lacking[rt] = finals_lacking.get(rt, 0) + len(units[(cid, rt)])
                    else:
                        launch.not_run.append("%s on %s: %s" % (cid, rt, why_lacking[rt]))
                    continue
                tasks += [(c, rt, i) for i in units[(cid, rt)]]
            for rt, n in sorted(finals_lacking.items()):
                launch.not_run.append("%d runs of the final set on %s: %s" % (n, rt, why_lacking[rt]))
            tasks.sort(key=planted_first(cases))
            pool = cf.ThreadPoolExecutor(max_workers=max(1, args.jobs))
            pools.append(pool)
            futures = [pool.submit(launch.run_one, c, rt, i) for c, rt, i in tasks]
            for f in cf.as_completed(futures):
                line = f.result()
                launch.results.write(line)
                lines.append(line)
                if line.get("split") == "final":  # whoever reads this output may tune: the final set shows as its total
                    log("  a run of the final set")
                    continue
                log("  %-45s %-11s run %d: %s%s" % (line["case"][:45], line["runtime"], line["run"], line["verdict"],
                                                      " (%s)" % line["why"].split(":")[0] if line.get("why") else ""))
            pool.shutdown()
            view = resmod.run_lines(resmod.merge(resume["rec"]["merged"], lines)) if resume else lines
            if resume:
                log("\n%s with its resumes, this one among them:" % args.resume)
            log("\n%-45s %-11s %-10s %s" % ("case", "runtime", "verdict", "runs"))
            for cid, rt, v, detail, _ in summarise(view):
                log("%-45s %-11s %-10s %s" % (cid[:45], rt, v, detail))
            planted = fired(view, cases)
            if planted:
                log("\nplanted faults:")
                for cid, rt, want, state in planted:
                    log("  %-40s %-11s %-18s %s" % (cid[:40], rt, want, state))
                    launch.results.write({"launch": launch.id, "type": "planted", "case": cid, "runtime": rt, "fires": want, "state": state})
        blocks_wanted = launch.mode == "audit" or (launch.mode == "partial" and args.cases and args.director_model
                                                   and not args.no_blocks)
        holes = resmod.gaps(lines, planned=launch.planned)
        if blocks_wanted and not launch.stopped:
            if not args.director_model:
                launch.not_run.append("the blocks and the director: no --director-model was given; it is the most "
                                      "capable Claude model in Anthropic's guide on the day")
            elif holes:  # they would judge the house on runs that are not all there
                launch.not_run.append("the blocks and the director: the runs are not whole (%s)" % "; ".join(holes))
            else:
                log("\nthe blocks:")
                reports, _ = blocks.run_blocks(launch, lines, check_results, log)
                report, cards, _ = blocks.run_director(launch, reports, log, no_life=args.no_life)
    except BaseException as e:  # noqa: BLE001 - a launch that broke, or was stopped by hand, is never done
        launch.halted.set()  # the runs under way start no further session, and those not started never start
        for pool in pools:
            pool.shutdown(wait=False, cancel_futures=True)
        launch.failed = "%s: %s" % (type(e).__name__, e)
        log("\nthe launch broke: %s" % launch.failed)
        raise
    finally:
        # whole: every case, as many times as each asks, with the checks, neither stopped nor broken (by
        # design), and every run done, with no more than a tenth of its runs lost to errors (no gaps); a
        # resume is whole with its launch. Only a whole launch is the last audit, and only it writes the
        # audit's line.
        view = resmod.merge(resume["rec"]["merged"], lines) if resume else lines
        holes = resmod.gaps(view, planned=(resume["header"].get("planned") if resume else launch.planned))
        if resume:
            by_design = (resmod.by_design(resume["header"]) and resume["header"].get("steps_whole", True) is not False
                         and not launch.map_missing)
            steps_whole = True
        else:
            flags = sum(bool(x) for x in (args.suite, args.pilot, args.baseline, args.removal, args.light))
            by_design = (launch.mode in ("audit", "baseline", "light") and not launch.failed and flags <= 1 and not launch.map_missing
                         and not (args.cases or args.runs or args.no_checks or args.checks_only or args.without)
                         and (launch.mode != "audit" or bool(args.director_model)) and not lacking)
            steps_whole = launch.mode != "audit" or (launch.blocks_whole and launch.director_whole)
        complete = bool(by_design and steps_whole and not launch.stopped and not launch.failed and not holes)
        write_line = complete
        if resume and complete:  # the line names the last whole launch: never an older one a resume finished late
            latest = resmod.last_whole(side)
            write_line = not resume["was_whole"] and latest is not None and latest["id"] == args.resume
            if not write_line:
                log("\n%s is whole with its resumes; the audit's line stays as it is (%s)" % (
                    args.resume, "it was whole already" if resume["was_whole"] else "a later launch is the last whole one"))
        if report:
            blocks.stamp_cost(report, launch)
        if write_line:
            h = resume["header"] if resume else {}
            line = blocks.audit_line(launch, report, {"Claude Code": args.claude_model or "its default",
                                                      "director": args.director_model if report else None},
                                     side, first=resume and args.resume, mode=resume and h.get("mode"),
                                      cost=resume and (launch.cost + sum((r.get("header") or {}).get("cost_usd_claude_code") or 0
                                                                         for r in [resume["rec"]] + resume["resumes"])))
            if line:
                log("\nthe audit's line, in %s:\n  %s" % (os.path.relpath(os.path.join(side, "README.md"), source), line))
        log("\ncost: $%.2f on Claude Code, at API prices (%s)%s" % (
            launch.cost, "billed to the API key" if args.use_api_key else
            "with a subscription, counted against the plan's limits and not charged, unless extra usage is on",
            "; stopped at the ceiling" if launch.stopped else ""))
        for n in launch.not_run:
            log("did not run: " + n)
        if holes and not launch.failed:
            target = args.resume or launch.id
            log("\nnot whole%s: %s" % (" yet, with its resumes" if resume else "", "; ".join(holes)))
            if (resume or launch.mode in RESUMABLE) and any("not run" in h or "error" in h for h in holes):
                log("once the limit resets (or with a higher --ceiling), run what is missing:\n"
                    "  python3 audit/harness/run_audit.py --resume %s" % target)
        header = {"launch": launch.id, "mode": launch.mode, "complete": complete, "by_design": bool(by_design) if not resume else False,
                  "steps_whole": steps_whole, "planned": launch.planned, "gaps": holes, "resumes": args.resume, "started": started,
                  "ended": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                  "revisions": getattr(launch, "revisions", None), "cases_version": launch.cases_version,
                  "runtimes": {"claude-code": runners.claude_version()},
                  "wanted": wanted, "models": {"claude-code": args.claude_model,
                                               "grader": args.grader_model or args.claude_model, "director": args.director_model},
                  "use_api_key": args.use_api_key, "limited": launch.limited,
                  "cost_usd_claude_code": round(launch.cost, 4), "ceiling": args.ceiling, "stopped": launch.stopped,
                  "broke": launch.failed, "not_run": launch.not_run + [why_lacking[r] for r in lacking],
                  "without": args.without, "left_out": len(left.paths) + len(left.names)}
        launch.results.close(header)
        if not args.keep:
            shutil.rmtree(launch.scratch, ignore_errors=True)
            shutil.rmtree(launch.outside_dir, ignore_errors=True)
        else:
            log("the copies are kept in %s" % launch.scratch + (" and %s" % launch.outside_dir if os.path.isdir(launch.outside_dir) else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
