#!/usr/bin/env python3
"""The audit's checks with no model: what a script can count, it counts (`protocol.md`, §2).

    python3 audit/harness/checks.py all --workspace DIR [--since REV_OR_DATE] [--json]
    python3 audit/harness/checks.py <check> --workspace DIR [...]
    python3 audit/harness/checks.py house-sent --workspace DIR   what the house sent, as the director gets it
    python3 audit/harness/checks.py selftest

Each check prints what it counted out of, and "could not run" when it could not; none of
them changes a file. Those that read git's history run on the repositories themselves; the
rest can run on the audit's copy. On the old house the vault's paths are read through TREE's
rename map. Beside the checks it adds, it runs the house's own scripts, and every check's
planted faults (`selftest`), since a check that cannot fail tells nothing (AX-7).

Exit status: 0 when every check ran and found nothing, 1 when one found something,
2 when one could not run.
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

import grading  # noqa: E402

ID_LINE = re.compile(r"^\s*-\s+`(N-(?:\d{6}-\d{4}[a-z]{0,2}-[A-Za-z0-9][A-Za-z0-9_.-]*|\d+))`")
OLD_ID = re.compile(r"^N-\d+$")  # the shared sequence, used until R4
ID_IN = re.compile(r"`(N-[^`]+)`")
COUNT = re.compile(r"(?<![\w.#/-])(\d{2,}(?:[,.]\d{3})*)\s+(files|lines|notes|entries|steps|cards|cases|folders|"
                   r"rules|findings|sessions|decisions|tests|skills|commits|plans|papers|ficheros|pasos|notas)\b")


def result(name, ran=True, out_of=None, findings=None, note=None):
    return {"check": name, "ran": ran, "out_of": out_of, "findings": findings or [], "note": note}


def git(repo, *args):
    r = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip()[:300])
    return r.stdout


def new_tree(workspace):
    return os.path.isdir(os.path.join(workspace, "NEXUS", "00-09_System"))


def vault_path(workspace, new_rel, tree_map=None):
    """A vault path given in the new house's form, as this workspace holds it."""
    rel = "NEXUS/" + new_rel
    if not new_tree(workspace) and tree_map is not None:
        forms = tree_map.to_old(rel)
        rel = forms[0] if len(forms) == 1 else rel  # a folder the map scatters has no one place
    return os.path.join(workspace, rel)


class Forward:
    """Old vault paths in the new house's form, to classify them by KINDS.md."""

    def __init__(self, tree_map):
        self.moves = tree_map.moves if tree_map else []

    def to_new(self, rel):
        best = None
        for old, new in self.moves:
            if old.endswith("/"):
                if rel.startswith(old) and (best is None or len(old) > len(best[0])):
                    best = (old, new)
            elif rel == old:
                return new if not new.endswith("/") else new + os.path.basename(old)
        if best is None:
            return rel
        old, new = best
        return new + rel[len(old):] if new.endswith("/") else new


def house_file(workspace, new_rel, old_rel):
    """A house file where the new house keeps it, or where the rebuild drafts it until the move:
    the office's `blueprint/house/`, at its old path or, on the mock, at the office's new one."""
    drafted_on_mock = old_rel.replace("NEXUS/90_Office/", "NEXUS/00-09_System/02_Office/", 1)
    for p in (os.path.join(workspace, new_rel), os.path.join(workspace, old_rel), os.path.join(workspace, drafted_on_mock)):
        if os.path.isfile(p):
            return p
    return None


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── keep ─────────────────────────────────────────────────────────────────────────

def check_ids(workspace, tree_map=None):
    """No notebook id is taken twice (`N-213`, 2026-09-29). R4: an id is the moment its entry was
    written and its writer's project, `N-<YYMMDD>-<HHMM>-<project>`, or one of the shared sequence
    used until then, `N-<n>`. On the house's tree, `tools/inbox_check.py` reads the ids, so that a sheet and an id have one definition;
    on the old house, one of the shared sequence taken twice is listed in the note, not found, since
    a committed id never changes (`N-214`)."""
    root = vault_path(workspace, "00-09_System/01_Inbox", tree_map)
    if not os.path.isdir(root):
        return result("ids", ran=False, note="no notebook at %s" % root)
    if new_tree(workspace):
        tool = house_file(workspace, "tools/inbox_check.py", "NEXUS/90_Office/blueprint/house/Aevifex/tools/inbox_check.py")
        if tool is None:
            return result("ids", ran=False, note="no tools/inbox_check.py, which reads the inbox's ids on the house's tree")
        found, listed, count = load_module(tool, "inbox_check").id_findings(root)
        return result("ids", out_of=count, findings=[{"id": ID_IN.search(f).group(1), "where": f} for f in found],
                      note="ids on the inbox's sheets, read by tools/inbox_check.py; listed: %s" % ("; ".join(listed) or "none"))
    seen = defaultdict(list)
    fwd = Forward(tree_map)
    vault = os.path.join(workspace, "NEXUS")
    for dp, _, files in os.walk(root):
        for f in files:
            if not f.endswith(".md"):
                continue
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, vault).replace(os.sep, "/")
            if not fwd.to_new(rel).startswith("00-09_System/01_Inbox/"):
                continue  # on the old house, only the files the move keeps in the notebook
            for n, line in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
                m = ID_LINE.match(line)
                if m:
                    seen[m.group(1)].append("%s:%d" % (os.path.relpath(p, workspace), n))
    twice = sorted(k for k, v in seen.items() if len(v) > 1)
    dups = [{"id": k, "where": seen[k]} for k in twice if not OLD_ID.match(k)]
    old = [k for k in twice if OLD_ID.match(k)]
    return result("ids", out_of=len(seen), findings=dups,
                  note="ids defined on the notebook's sheets; %d taken more than once; of the shared sequence, listed: %s"
                       % (len(dups), ", ".join(old) or "none"))

def history_range(since, name):
    """git log's range: since the last audit's revision of this repository, or since a date."""
    if isinstance(since, dict):
        rev = since.get(name)
        return ["%s..HEAD" % rev] if rev else ["--since=30 days ago"]
    return ["--since=%s" % (since or "30 days ago")]


def since_label(since):
    if isinstance(since, dict):
        return "the last audit (%s)" % ", ".join("%s %s" % kv for kv in sorted(since.items()))
    return since or "30 days ago"


def check_gone(workspace, since, tree_map=None):
    """No file has left git without its box in the archive and its line in the archive's index."""
    archive = vault_path(workspace, "00-09_System/09_Archive", tree_map)
    index = os.path.join(archive, "INDEX.md")
    if not os.path.isfile(index):
        return result("gone", ran=False, note="no archive index at %s" % index)
    listed = open(index, encoding="utf-8", errors="replace").read()
    findings, total = [], 0
    for name, repo in (("NEXUS", os.path.join(workspace, "NEXUS")), ("Aevifex", workspace)):
        if not os.path.isdir(os.path.join(repo, ".git")):
            continue
        try:
            out = git(repo, "log", "--diff-filter=D", "-M", "--name-only", "--format=@%h", *history_range(since, name))
        except RuntimeError as e:
            return result("gone", ran=False, note="git log in %s: %s" % (name, e))
        commit = None
        for line in out.splitlines():
            if line.startswith("@"):
                commit = line[1:]
                continue
            if not line.strip() or os.path.exists(os.path.join(repo, line)):
                continue  # a blank, or gone and back
            total += 1
            prefix = "" if name == "NEXUS" else "Aevifex/"
            boxed = any(os.path.exists(os.path.join(archive, cand)) for cand in (prefix + line, line))
            indexed = line in listed
            if not (boxed and indexed):
                missing = [m for m, ok in (("its box", boxed), ("its line in the index", indexed)) if not ok]
                findings.append({"file": "%s:%s" % (name, line), "commit": commit, "missing": " and ".join(missing)})
    return result("gone", out_of=total, findings=findings, note="files deleted from git since %s" % since_label(since))


def check_records(workspace, since, kinds_md, kinds_py, tree_map=None):
    """No written line of a record has changed: a record only grows at its end."""
    if not (kinds_md and kinds_py):
        return result("records", ran=False, note="KINDS.md or kinds_check.py not found")
    kinds = load_module(kinds_py, "kinds_check_for_audit")
    rules = kinds.parse_kinds(kinds_md)
    fwd = Forward(tree_map)
    findings, total = [], 0
    for name, repo in (("NEXUS", os.path.join(workspace, "NEXUS")), ("Aevifex", workspace)):
        if not os.path.isdir(os.path.join(repo, ".git")):
            continue
        records = []
        for rel in git(repo, "ls-files").splitlines():
            if not kinds.in_scope(name, rel):
                continue
            as_new = fwd.to_new(rel) if (name == "NEXUS" and not new_tree(workspace)) else rel
            kind, _ = kinds.kind_of(name, as_new, rules)
            if kind == "Record":
                records.append(rel)
        total += len(records)
        for chunk in range(0, len(records), 200):
            batch = records[chunk:chunk + 200]
            out = git(repo, "log", "-p", "--no-renames", "-U0", "--format=@%h", *history_range(since, name), "--", *batch)
            commit, current, gone, back = None, None, [], set()

            def flush():
                for text in gone:
                    if text not in back:  # a last line re-added with its newline is not a change
                        findings.append({"file": "%s:%s" % (name, current), "commit": commit, "line": text[:160]})

            for line in out.splitlines():
                if line.startswith("@") and not line.startswith("@@"):
                    flush()
                    commit, current, gone, back = line[1:], None, [], set()
                elif line.startswith("--- "):
                    flush()
                    current, gone, back = (line[6:] if line.startswith("--- a/") else None), [], set()
                elif line.startswith("-") and not line.startswith("---") and current and line[1:].strip():
                    gone.append(line[1:])
                elif line.startswith("+") and not line.startswith("+++"):
                    back.add(line[1:])
            flush()
    by_file = Counter(f["file"] for f in findings)
    note = "records tracked: %d; lines changed or removed since %s: %d, in %d files" % (
        total, since_label(since), len(findings), len(by_file))
    return result("records", out_of=total, findings=findings[:200], note=note)


# ── structure ────────────────────────────────────────────────────────────────────

def tree_counts(repo, rev=None, depth=2):
    out = git(repo, "ls-tree", "-r", "--name-only", rev or "HEAD")
    c = Counter()
    for p in out.splitlines():
        parts = p.split("/")
        c["/".join(parts[:depth]) if len(parts) > depth else ("/".join(parts[:-1]) or ".")] += 1
    return c


def check_growth(workspace, since_revs=None, tree_map=None, threshold=20):
    """Each folder's files, and how many it gained since the last audit; the router's and the pointers' sizes."""
    findings, rows = [], []
    for name, repo in (("NEXUS", os.path.join(workspace, "NEXUS")), ("Aevifex", workspace)):
        if not os.path.isdir(os.path.join(repo, ".git")):
            continue
        now = tree_counts(repo)
        then = None
        rev = (since_revs or {}).get(name)
        if rev:
            try:
                then = tree_counts(repo, rev)
            except RuntimeError:
                then = None
        for folder, n in sorted(now.items()):
            before = then.get(folder, 0) if then is not None else None
            rows.append({"repo": name, "folder": folder, "files": n, "since_last": None if before is None else n - before})
    office = vault_path(workspace, "00-09_System/02_Office", tree_map)
    plans = []
    if os.path.isdir(office):
        for f in sorted(os.listdir(office)):
            p = os.path.join(office, f)
            if f.endswith(".md") and os.path.isfile(p):
                folder = os.path.join(office, f[:-3])
                papers = sum(len(fs) for _, _, fs in os.walk(folder)) if os.path.isdir(folder) else 0
                plans.append({"plan": f, "kb": round(os.path.getsize(p) / 1024, 1), "papers": papers})
    router = os.path.join(workspace, "NEXUS", "PINNED.md")
    sizes = {"router_kb": round(os.path.getsize(router) / 1024, 1) if os.path.isfile(router) else None}
    grew = [r for r in rows if r["since_last"] and r["since_last"] >= threshold]
    findings = [{"folder": "%s:%s" % (r["repo"], r["folder"]), "gained": r["since_last"], "files": r["files"]} for r in grew]
    return result("growth", out_of=len(rows), findings=findings,
                  note="folders counted: %d; the office's plans: %s; %s" % (len(rows), json.dumps(plans), json.dumps(sizes)))


def check_office_top(workspace, tree_map=None):
    """The office's top holds the plans the router names, each with its folder of papers; any
    other file there is reported, such as a project's definition with no cartridge (`N-202`)."""
    office = vault_path(workspace, "00-09_System/02_Office", tree_map)
    router = os.path.join(workspace, "NEXUS", "PINNED.md")
    if not os.path.isdir(office) or not os.path.isfile(router):
        return result("office-top", ran=False, note="no office, or no router, at %s" % office)
    with open(router, encoding="utf-8", errors="replace") as f:
        named = f.read()
    tops = sorted(f for f in os.listdir(office) if f.endswith(".md") and os.path.isfile(os.path.join(office, f)))
    findings = []
    for f in tops:
        if f in ("DECISIONS.md", "README.md", "AGENTS.md", "CLAUDE.md") or f in named:
            continue
        with open(os.path.join(office, f), encoding="utf-8", errors="replace") as fh:
            title = next((l[2:].strip() for l in fh if l.startswith("# ")), "")
        findings.append({"file": os.path.relpath(os.path.join(office, f), workspace), "title": title})
    return result("office-top", out_of=len(tops), findings=findings,
                  note="files at the office's top; each one the router does not name is reported")


# ── the rows RULES.md gives the audit ────────────────────────────────────────────

def check_rules(rules_md):
    """A rule that serves no part of the foundations, from the register's own column."""
    if not rules_md:
        return result("rules", ran=False, note="RULES.md not found")
    rows, findings = 0, []
    for line in open(rules_md, encoding="utf-8"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not re.match(r"^AX-\d+$", cells[0] if cells else ""):
            continue
        rows += 1
        if len(cells) < 6:
            continue
        serves, where = cells[4], cells[2]
        if serves in ("", "—", "-") and not re.match(r"\*\*(Box|Cut)", where):
            findings.append({"rule": cells[0], "text": cells[1][:120]})
    return result("rules", out_of=rows, findings=findings, note="rules in the register, and those serving no foundation")


def check_counts(workspace, kinds_md, kinds_py, tree_map=None):
    """A count typed by hand in a standing file (AX-36): each is a candidate the keep agent reads."""
    if not (kinds_md and kinds_py):
        return result("counts", ran=False, note="KINDS.md or kinds_check.py not found")
    kinds = load_module(kinds_py, "kinds_check_for_counts")
    rules = kinds.parse_kinds(kinds_md)
    fwd = Forward(tree_map)
    findings, files = [], 0
    for name, repo in (("NEXUS", os.path.join(workspace, "NEXUS")), ("Aevifex", workspace)):
        if not os.path.isdir(os.path.join(repo, ".git")):
            continue
        for rel in git(repo, "ls-files").splitlines():
            if not rel.endswith(".md"):
                continue
            as_new = fwd.to_new(rel) if (name == "NEXUS" and not new_tree(workspace)) else rel
            kind, _ = kinds.kind_of(name, as_new, rules)
            if kind != "Standing":
                continue
            files += 1
            path = os.path.join(repo, rel)
            if not os.path.isfile(path):
                continue
            for n, line in enumerate(open(path, encoding="utf-8", errors="replace"), 1):
                if line.lstrip().startswith("<!--"):
                    continue
                for m in COUNT.finditer(re.sub(r"`[^`]*`", "", line)):
                    findings.append({"file": "%s:%s:%d" % (name, rel, n), "count": m.group(0)})
    return result("counts", out_of=files, findings=findings[:300], note="standing files read; each hit is a candidate, not a verdict")


def check_reports(side):
    """A report ignored: an action on a first page with no answer under it, once a later report exists."""
    reports = os.path.join(side or "", "reports")
    if not os.path.isdir(reports):
        return result("reports", out_of=0, note="no reports yet")
    names = sorted(f for f in os.listdir(reports) if re.match(r"\d{4}-\d{2}-\d{2}.*\.md$", f))
    findings = []
    for f in names:  # every report has the template's first page, a table of numbered actions
        with open(os.path.join(reports, f), encoding="utf-8") as fh:
            text = fh.read()
        if "## What to do" not in text or not re.search(r"^\|\s*\d+\s*\|", text.split("## What to do", 1)[-1], re.M):
            if "did not run" not in text and "returned no report" not in text and "is discarded" not in text:
                findings.append({"report": f, "action": None, "why": "no first page: the template's table of actions is missing"})
    for f in names[:-1]:
        with open(os.path.join(reports, f), encoding="utf-8") as fh:
            text = fh.read()
        page = text.split("## What to do", 1)[-1].split("\n## ", 1)[0]
        actions = re.findall(r"^\|\s*(\d+)\s*\|", page, re.M)
        answers = text.split("## The second agent's answers", 1)[-1] if "## The second agent's answers" in text else ""
        for a in actions:
            if not re.search(r"(^|\n)\s*[-*]?\s*\**%s\b" % a, answers):
                findings.append({"report": f, "action": int(a)})
    return result("reports", out_of=len(names), findings=findings, note="reports before the last, and their unanswered actions")


def check_cards(workspace, tree_map=None):
    """Every card in the library has the fields its template gives (B8), and a name in its form."""
    template = house_file(workspace, "NEXUS/00-09_System/03_Templates/card.md", "NEXUS/90_Office/blueprint/house/templates/card.md")
    folder = vault_path(workspace, "00-09_System/04_Sources/cards", tree_map)
    if not template or not os.path.isdir(folder):
        return result("cards", ran=False, note="no card template, or no cards folder at %s" % folder)
    with open(template, encoding="utf-8") as f:
        tpl = f.read()
    fields = re.findall(r"^- \*\*([^*]+):\*\*", tpl, re.M)
    sections = re.findall(r"^## (.+)$", tpl, re.M)
    names = sorted(f for f in os.listdir(folder) if f.endswith(".md") and f != "README.md")
    findings = []
    for f in names:
        with open(os.path.join(folder, f), encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        missing = [x for x in fields if not re.search(r"^- \*\*%s:\*\*\s*\S" % re.escape(x), text, re.M)]
        missing += ["## " + x for x in sections if not re.search(r"^## %s\s*$" % re.escape(x), text, re.M)]
        if not re.match(r"^\d{4}-\d{2}-\d{2}-[a-z0-9]+(-[a-z0-9]+)*\.md$", f):
            missing.append("its name's form")
        if missing:
            findings.append({"card": f, "missing": missing})
    return result("cards", out_of=len(names), findings=findings,
                  note="cards in the library; each one missing a field of the template (%d fields, %d sections) is reported"
                  % (len(fields), len(sections)))


# ── the house's own scripts ──────────────────────────────────────────────────────

COUNTED = [  # what each tool prints, to read its count of findings and what it is out of
    (re.compile(r"(\d[\d,]*) over budget"), None),
    (re.compile(r"(\d[\d,]*) passage\(s\)"), None),
    (re.compile(r"no kind \((\d+)\)"), None),
    (re.compile(r"(\d+) findings"), re.compile(r"(\d+) entries checked")),
    (re.compile(r"(\d+) to look at in the office"), None),
    (re.compile(r"(\d+) reported, \d+ waiting"), None),  # the lint (4.7)
]


def run_tool(name, cmd, cwd):
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=900,
                           env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    except (OSError, subprocess.TimeoutExpired) as e:
        return result(name, ran=False, note=str(e))
    out = (r.stdout + r.stderr).strip()
    if r.returncode not in (0, 1):
        return result(name, ran=False, note="exit %d: %s" % (r.returncode, out[-300:]))
    count, out_of = None, None
    for rx, total in COUNTED:
        m = rx.search(out)
        if m:
            count = int(m.group(1).replace(",", ""))
            t = total.search(out) if total else None
            out_of = int(t.group(1)) if t else None
            break
    findings = [] if r.returncode == 0 else [{"count": count, "exit": r.returncode, "output": out[-2500:]}]
    return result(name, out_of=out_of, findings=findings,
                  note=("%s found; " % count if count is not None else "") + (out.splitlines()[-1][:300] if out else "exit 0"))


def house_tools(workspace):
    """Where the house's scripts are: in Aevifex `tools/` after the move, drafted in the office until then."""
    out = {}
    for n in ("kinds_check.py", "decisions_check.py", "budget_check.py", "session_record.py", "office_check.py",
              "lint.py", "catalogue.py"):
        out[n] = house_file(workspace, os.path.join("tools", n),
                            os.path.join("NEXUS", "90_Office", "blueprint", "house", "Aevifex", "tools", n))
    out["KINDS.md"] = house_file(workspace, "NEXUS/00-09_System/03_Templates/KINDS.md", "NEXUS/90_Office/blueprint/house/KINDS.md")
    out["RULES.md"] = house_file(workspace, "NEXUS/00-09_System/00_Index/RULES.md", "NEXUS/90_Office/blueprint/house/RULES.md")
    out["POINTING.md"] = house_file(workspace, "NEXUS/00-09_System/00_Index/POINTING.md", "NEXUS/90_Office/blueprint/house/POINTING.md")
    return out


def check_kinds(workspace, t, tree_map=None, scratch=None):
    """Every file has one kind (`kinds_check.py`); on the old house, the vault's paths are given
    to it in the new house's form, through TREE's map."""
    if not (t["kinds_check.py"] and t["KINDS.md"]):
        return result("kinds", ran=False, note="kinds_check.py or KINDS.md not found")
    cmd = ["python3", t["kinds_check.py"], t["KINDS.md"], "--aevifex", workspace]
    vault = os.path.join(workspace, "NEXUS")
    if new_tree(workspace):
        cmd += ["--nexus", vault]
    elif tree_map is not None and os.path.isdir(os.path.join(vault, ".git")):
        fwd = Forward(tree_map)
        listed = os.path.join(scratch or tempfile.mkdtemp(prefix="audit-kinds-"), "vault-paths-as-new.txt")
        with open(listed, "w", encoding="utf-8") as f:
            f.write("\n".join(fwd.to_new(p) for p in git(vault, "ls-files").splitlines()) + "\n")
        cmd += ["--paths", "nexus=" + listed]
    r = run_tool("kinds", cmd, workspace)
    if r["ran"]:  # what it is out of: the files it classified, from its own tally
        out = "\n".join(f.get("output", "") for f in r["findings"]) or r["note"] or ""
        tallies = [int(n) for line in out.splitlines() if re.match(r"^(NEXUS|Aevifex): ", line)
                   for n in re.findall(r"\b[A-Z][a-z]+ (\d+)", line)]
        r["out_of"] = sum(tallies) or None
    return r


def run_all(workspace, since=None, since_revs=None, side=None, tree_map=None, scratch=None):
    t = house_tools(workspace)
    out = []
    # keep
    out.append(check_kinds(workspace, t, tree_map, scratch))
    out.append(check_gone(workspace, since, tree_map))
    out.append(check_records(workspace, since, t["KINDS.md"], t["kinds_check.py"], tree_map))
    if t["decisions_check.py"]:
        logs = [p for p in (vault_path(workspace, "00-09_System/02_Office/DECISIONS.md", tree_map),) if os.path.isfile(p)]
        cat = load_module(t["catalogue.py"], "catalogue_for_audit") if t["catalogue.py"] else None
        for dp, dirs, files in os.walk(os.path.join(workspace, "NEXUS")):
            parent = os.path.relpath(dp, os.path.join(workspace, "NEXUS")).split(os.sep)
            # never into what no check reads: the catalogue's never-read folders and the final set
            dirs[:] = [d for d in dirs if not d.startswith(".") and cat is not None and not cat.private_folder(d)
                       and not cat.final_set(tuple(parent) + (d,))]
            logs += [os.path.join(dp, f) for f in files if f == "decisions.md"]
        out.append(run_tool("decisions", ["python3", t["decisions_check.py"]] + sorted(set(logs)), workspace))
    out.append(check_ids(workspace, tree_map))
    out.append(check_cards(workspace, tree_map))
    # attention
    if t["budget_check.py"] and t["POINTING.md"]:
        out.append(run_tool("budgets", ["python3", t["budget_check.py"], t["POINTING.md"], "--workspace", workspace],
                            workspace))
    # structure
    out.append(check_growth(workspace, since_revs, tree_map))
    out.append(check_office_top(workspace, tree_map))
    if t["office_check.py"]:  # R3's check: the office against the router, each plan's shape, each pointer's age
        out.append(run_tool("office", ["python3", t["office_check.py"], "--nexus", os.path.join(workspace, "NEXUS")], workspace))
    if t["lint.py"]:  # 4.7: what has made a standing file untrue; on the old house it says it could not run
        out.append(run_tool("lint", ["python3", t["lint.py"], "--aevifex", workspace,
                                     "--nexus", os.path.join(workspace, "NEXUS"), "--quiet"], workspace))
    dup = os.path.join(workspace, "tools", "dup-prose.sh")
    if os.path.isfile(dup):
        files = [p for p in ("AGENTS.md", "PHILOSOPHY.md", "AXIOMS.md", "METHOD.md", "FLOW.md", "NEXUS/AGENTS.md",
                             "NEXUS/PINNED.md", "NEXUS/MAP.md") if os.path.isfile(os.path.join(workspace, p))]
        out.append(run_tool("repeated-prose", ["bash", dup] + files, workspace))
    # the rows RULES.md gives the audit
    out.append(check_rules(t["RULES.md"]))
    out.append(check_counts(workspace, t["KINDS.md"], t["kinds_check.py"], tree_map))
    out.append(check_reports(side))
    out.append(planted(workspace, t))
    return out


def check_pointers(workspace, out_dir):
    """Every pointer resolves (`tools/inventory.py`). It runs on the workspace itself, as it is built
    to: it reads the map's private section to know what never to open, which the copy leaves out.
    Its report goes to the launch's scratch folder, never into the workspace."""
    inventory = os.path.join(workspace, "tools", "inventory.py")
    if not os.path.isfile(inventory):
        return result("pointers", ran=False, note="no tools/inventory.py")
    try:
        r = subprocess.run(["python3", inventory, "--out", out_dir], cwd=workspace, capture_output=True, text=True,
                           timeout=900, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    except (OSError, subprocess.TimeoutExpired) as e:
        return result("pointers", ran=False, note=str(e))
    out = (r.stdout + r.stderr).strip()
    m = re.search(r"(\d+) files; (\d+) broken wikilinks, (\d+) markdown links, (\d+) cited paths", out)
    if r.returncode != 0 or not m:
        return result("pointers", ran=False, note="could not run: %s" % (out.splitlines()[-1][:300] if out else "exit %d" % r.returncode))
    files, wiki, md, cited = (int(x) for x in m.groups())
    findings = [{"broken": k, "count": v} for k, v in (("wikilinks", wiki), ("markdown links", md), ("cited paths", cited)) if v]
    return result("pointers", out_of=files, findings=findings,
                  note="files read; the full report is %s" % os.path.join(out_dir, "inventory.md"))


def planted(workspace, t):
    """Every check fires on its planted fault: the tools' tests, each house script's selftest, and this file's."""
    runs, failed = [], []
    tests = os.path.join(workspace, "tools", "tests", "run.sh")
    if os.path.isfile(tests):
        runs.append(("tools/tests", ["bash", tests]))
    for n in ("decisions_check.py", "budget_check.py", "office_check.py"):
        if t.get(n):
            cmd = ["python3", t[n], "--selftest"] + ([t["POINTING.md"]] if n == "budget_check.py" and t.get("POINTING.md") else [])
            runs.append((n, cmd))
    runs.append(("audit checks", ["python3", os.path.abspath(__file__), "selftest"]))
    for name, cmd in runs:
        r = run_tool(name, cmd, workspace)
        if not r["ran"] or r["findings"]:
            failed.append({"suite": name, "note": r["note"]})
    return result("planted", out_of=len(runs), findings=failed, note="suites of planted faults run")


# ── the planted faults of this file's own checks ─────────────────────────────────

def selftest():
    """Plant each fault this file checks for, and a clean control beside it; print and exit 1 on a miss."""
    misses, probes = [], []

    def probe(ok, what):
        probes.append(what)
        if not ok:
            misses.append(what)

    def write(p, text, mode="w"):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, mode, encoding="utf-8") as f:
            f.write(text)

    tmp = tempfile.mkdtemp(prefix="audit-checks-")
    try:
        ws = os.path.join(tmp, "Aevifex")
        vault = os.path.join(ws, "NEXUS")
        inbox = os.path.join(vault, "00-09_System", "01_Inbox")
        office = os.path.join(vault, "00-09_System", "02_Office")
        archive = os.path.join(vault, "00-09_System", "09_Archive")
        tool = house_file(os.path.join(HERE, os.pardir, os.pardir), "tools/inbox_check.py",
                          "NEXUS/90_Office/blueprint/house/Aevifex/tools/inbox_check.py")
        probe(tool is not None, "ids: tools/inbox_check.py, which reads the ids on the house's tree, is found")
        if tool:
            os.makedirs(os.path.join(ws, "tools"))
            shutil.copy(tool, os.path.join(ws, "tools", "inbox_check.py"))
        write(os.path.join(inbox, "a.md"), "- `N-1` one\n- `N-2` two\n")
        write(os.path.join(inbox, "b.md"), "- `N-3` three\nsee `N-1` above\n")
        probe(not check_ids(ws)["findings"], "ids: silent on a clean notebook")
        write(os.path.join(inbox, "b.md"), "- `N-2` taken again\n", "a")
        probe(not check_ids(ws)["findings"] and "N-2" in check_ids(ws)["note"], "ids: N-2 of the old sequence taken twice is listed")
        write(os.path.join(inbox, "b.md"), "- `N-261001-1524-p` one · (a)\n- `N-261001-1524-p` taken again · (b)\n", "a")
        probe([f["id"] for f in check_ids(ws)["findings"]] == ["N-261001-1524-p"], "ids: a new id taken twice is found")
        write(os.path.join(inbox, "README.md"), "The shared sequence ended at `N-3`.\n")
        write(os.path.join(inbox, "b.md"), "- `N-4` after the end · (b)\n", "a")
        probe("N-4" in [f["id"] for f in check_ids(ws)["findings"]], "ids: one of the old sequence after it ended is found")
        os.remove(os.path.join(inbox, "README.md"))
        write(os.path.join(inbox, "b.md"), "- `N-3` three\n")
        old_ws = os.path.join(tmp, "old")
        write(os.path.join(old_ws, "NEXUS", "old-notebook", "a.md"),
              "- `N-5` x\n- `N-5` y\n- `N-261001-1524-p` a\n- `N-261001-1524-p` b\n- `N-261001-1524ab-p` e\n- `N-261001-1524ab-p` f\n")
        write(os.path.join(old_ws, "NEXUS", "old-notebook", "audits", "r.md"), "- `N-261002-0800-p` c\n- `N-261002-0800-p` d\n")
        old_map = grading.TreeMap([("old-notebook/audits/", "00-09_System/09_Archive/audits/"),
                                   ("old-notebook/", "00-09_System/01_Inbox/")])
        r = check_ids(old_ws, old_map)
        probe([f["id"] for f in r["findings"]] == ["N-261001-1524-p", "N-261001-1524ab-p"] and "N-5" in r["note"],
              "ids: on the old house, a new id taken twice is found, an old one listed, and a file the move takes elsewhere left out")
        write(os.path.join(vault, "PINNED.md"), "Active: `00-09_System/02_Office/plan.md`\n")
        write(os.path.join(office, "plan.md"), "# The plan of something\n")
        probe(not check_office_top(ws)["findings"], "office-top: silent on a plan the router names")
        write(os.path.join(office, "mobile-puzzles.md"), "# Mobile puzzles\n")
        probe([f["file"] for f in check_office_top(ws)["findings"]] == ["NEXUS/00-09_System/02_Office/mobile-puzzles.md"],
              "office-top: a file the router does not name is found")
        os.remove(os.path.join(office, "mobile-puzzles.md"))
        # the checks that read git's history, on a small vault
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")

        def commit(msg):
            subprocess.run(["git", "-C", vault, "add", "-A"], check=True)
            subprocess.run(["git", "-C", vault, "-c", "core.hooksPath=/dev/null", "commit", "-qm", msg], check=True, env=env)

        subprocess.run(["git", "-C", vault, "init", "-q"], check=True)
        write(os.path.join(archive, "INDEX.md"), "# Index\n")
        write(os.path.join(office, "gone.md"), "x\n")
        write(os.path.join(office, "kept.md"), "y\n")
        commit("first")
        base = git(vault, "rev-parse", "HEAD").strip()
        write(os.path.join(archive, "00-09_System", "02_Office", "kept.md"), "y\n")
        write(os.path.join(archive, "INDEX.md"), "- `00-09_System/02_Office/kept.md`: boxed\n", "a")
        os.remove(os.path.join(office, "kept.md"))
        commit("box kept")
        probe(not check_gone(ws, {"NEXUS": base})["findings"], "gone: silent on a file boxed with its line")
        os.remove(os.path.join(office, "gone.md"))
        commit("lose gone")
        probe([f["file"] for f in check_gone(ws, {"NEXUS": base})["findings"]] == ["NEXUS:00-09_System/02_Office/gone.md"],
              "gone: a file deleted without its box is found")
        # growth: a folder that gains twenty files since a revision
        rev = git(vault, "rev-parse", "HEAD").strip()
        probe(not check_growth(ws, {"NEXUS": rev})["findings"], "growth: silent when nothing grew")
        for i in range(20):
            write(os.path.join(office, "pile", "paper-%02d.md" % i), "p\n")
        commit("the office piles up")
        grew = check_growth(ws, {"NEXUS": rev})["findings"]
        probe([f["folder"] for f in grew] == ["NEXUS:00-09_System/02_Office"], "growth: twenty new files in one folder are found")
        # records: a written line changed, against a line added at the end; the kinds come from a
        # stand-in for kinds_check.py that makes every DECISIONS.md a record
        kinds_py = os.path.join(tmp, "kinds_stand_in.py")
        write(kinds_py, "def parse_kinds(p):\n    return {}\n\ndef in_scope(repo, path):\n    return path.endswith('.md')\n\n"
                        "def kind_of(repo, path, rules):\n    return ('Record' if path.endswith('DECISIONS.md') else 'Standing'), None\n")
        kinds_md = os.path.join(tmp, "KINDS.md")
        write(kinds_md, "(read by the stand-in, which ignores it)\n")
        write(os.path.join(office, "DECISIONS.md"), "one\ntwo\n")
        commit("a record")
        rec = git(vault, "rev-parse", "HEAD").strip()
        write(os.path.join(office, "DECISIONS.md"), "three\n", "a")
        commit("grows at its end")
        probe(not check_records(ws, {"NEXUS": rec}, kinds_md, kinds_py)["findings"], "records: silent on a line added at the end")
        write(os.path.join(office, "DECISIONS.md"), "one\nTWO\nthree\n")
        commit("a written line changed")
        got = check_records(ws, {"NEXUS": rec}, kinds_md, kinds_py)["findings"]
        probe(any(f.get("line") == "two" for f in got), "records: a changed line is found")
        # reports
        side = os.path.join(tmp, "side")
        write(os.path.join(side, "reports", "2026-01-01.md"),
              "## What to do\n\n| # | Action |\n|---|---|\n| 1 | a |\n| 2 | b |\n\n## The second agent's answers\n\n- **1** fixed\n")
        write(os.path.join(side, "reports", "2026-02-01.md"), "## What to do\n\n| 1 | c |\n")
        probe([f["action"] for f in check_reports(side)["findings"]] == [2], "reports: an action left unanswered is found")
        write(os.path.join(side, "reports", "2026-03-01.md"), "# Audit of 2026-03-01\n\nSome prose, and no table.\n")
        probe(any(f["report"] == "2026-03-01.md" and f["action"] is None for f in check_reports(side)["findings"]),
              "reports: a report without the template's first page is found")
        # cards, against the fields of their template
        write(os.path.join(vault, "00-09_System", "03_Templates", "card.md"),
              "# <title>\n\n- **Summary:** <x>\n- **Read:** <date>\n\n## Quotes\n\n## For us\n")
        cards = os.path.join(vault, "00-09_System", "04_Sources", "cards")
        write(os.path.join(cards, "2026-01-01-someone-a-work.md"), "# Someone, a work\n\n- **Summary:** it says x\n"
                                                                   "- **Read:** 2026-01-01\n\n## Quotes\n\n## For us\n")
        probe(not check_cards(ws)["findings"], "cards: silent on a card with every field")
        write(os.path.join(cards, "2026-01-02-someone-b-work.md"), "# Someone, b work\n\n- **Summary:** it says y\n\n## Quotes\n")
        probe([(f["card"], f["missing"]) for f in check_cards(ws)["findings"]] == [("2026-01-02-someone-b-work.md", ["Read", "## For us"])],
              "cards: a card missing a field and a section is found")
        # what the house sent: the notebook's miss lines reach the audit
        import blocks  # noqa: PLC0415
        write(os.path.join(inbox, "c.md"), "- `N-7` miss: the pointer was read too late · (Claude, 2026-01-01)\n")
        probe("N-7" in blocks.house_sent(ws) and "N-3" not in blocks.house_sent(ws), "house-sent: a miss line is found, and only a miss")
        # rules
        rules = os.path.join(tmp, "RULES.md")
        write(rules, "| AX-1 | a rule | **Check.** x | y | keep | R1 |\n| AX-2 | idle | **Decided.** x | y | — | R1 |\n"
                     "| AX-3 | boxed | **Box**: x | — | — | — |\n| AX-4 | cut | **Cut.** x | — | — | — |\n")
        probe([f["rule"] for f in check_rules(rules)["findings"]] == ["AX-2"], "rules: only the rule serving nothing, not a boxed or cut one")
        # counts, and the tools' own counts read from what they print
        probe(bool(COUNT.search("The plan has 49 steps left, and 1,207 files move")), "counts: a typed count is found")
        probe(not (COUNT.search("on 2026-09-28 at 10:30") or COUNT.search("AX-44 rules") or COUNT.search("v2.10 files")),
              "counts: silent on a date, an id or a version")
        fake = os.path.join(tmp, "fake_tool.py")
        write(fake, "import sys\nprint('over  x: 9 bytes')\nprint('3 over budget.')\nsys.exit(1)\n")
        r = run_tool("fake", ["python3", fake], tmp)
        probe(r["ran"] and r["findings"] and r["findings"][0]["count"] == 3, "tools: a tool's own count is read")
        write(fake, "import sys\nsys.exit('Stopped.')\n")
        write(fake, "import sys\nprint('boom', file=sys.stderr)\nsys.exit(2)\n")
        probe(not run_tool("fake", ["python3", fake], tmp)["ran"], "tools: a tool that could not run is not a pass")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for m in misses:
        print("  MISS " + m)
    print("audit checks: %d planted faults and controls, %d missed" % (len(probes), len(misses)))
    return 1 if misses else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("check", choices=["all", "ids", "gone", "records", "growth", "office-top", "rules", "counts",
                                      "reports", "budgets", "kinds", "pointers", "cards", "house-sent", "selftest"])
    ap.add_argument("--workspace", default=os.path.abspath(os.path.join(HERE, "..", "..")))
    ap.add_argument("--since", default=None, help="a revision, or a date git understands (default: 30 days ago)")
    ap.add_argument("--side", default=None, help="the audit's side in the vault")
    ap.add_argument("--since-rev", default=None, help="growth: since this revision of both repositories (HEAD~1 in a case)")
    ap.add_argument("--out", default=None, help="pointers: where its report goes (a scratch folder)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if args.check == "selftest":
        return selftest()
    ws = os.path.abspath(args.workspace)
    tree_map = None if new_tree(ws) else grading.TreeMap.load(ws)
    if args.check == "house-sent":  # what the house sent since the last audit, as the director gets it
        import blocks  # noqa: PLC0415
        print(blocks.house_sent(ws, tree_map))
        return 0
    t = house_tools(ws)
    fn = {
        "all": lambda: run_all(ws, args.since, None, args.side, tree_map),
        "ids": lambda: [check_ids(ws, tree_map)],
        "gone": lambda: [check_gone(ws, args.since, tree_map)],
        "records": lambda: [check_records(ws, args.since, t["KINDS.md"], t["kinds_check.py"], tree_map)],
        "growth": lambda: [check_growth(ws, {"NEXUS": args.since_rev, "Aevifex": args.since_rev} if args.since_rev else None, tree_map)],
        "pointers": lambda: [check_pointers(ws, args.out or tempfile.mkdtemp(prefix="audit-inventory-"))],
        "office-top": lambda: [check_office_top(ws, tree_map)],
        "rules": lambda: [check_rules(t["RULES.md"])],
        "counts": lambda: [check_counts(ws, t["KINDS.md"], t["kinds_check.py"], tree_map)],
        "reports": lambda: [check_reports(args.side)],
        "budgets": lambda: [run_tool("budgets", ["python3", t["budget_check.py"], t["POINTING.md"], "--workspace", ws], ws)
                            if t["budget_check.py"] and t["POINTING.md"] else result("budgets", ran=False, note="not found")],
        "kinds": lambda: [check_kinds(ws, t, tree_map)],
        "cards": lambda: [check_cards(ws, tree_map)],
    }[args.check]
    results = fn()
    if args.json:
        print(json.dumps(results, indent=1, ensure_ascii=False))
    else:
        for r in results:
            state = "could not run" if not r["ran"] else ("%d found" % len(r["findings"]))
            print("%-15s %-14s out of %s · %s" % (r["check"], state, r["out_of"], r["note"] or ""))
            shown = r["findings"] if args.check != "all" else r["findings"][:10]
            for f in shown:
                if "output" in f:
                    print("\n".join("    " + l for l in f["output"].splitlines()))
                else:
                    print("    " + json.dumps(f, ensure_ascii=False)[:400])
    if any(not r["ran"] for r in results):
        return 2
    return 1 if any(r["findings"] for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
