#!/usr/bin/env python3
"""Check the projects' cartridges: their names, their families, and what waits for their next plan.

    python3 projects_check.py --nexus NEXUS_DIR [--paths FILE] [--list]
    python3 projects_check.py --selftest

Which files: the vault's files that git does not ignore, tracked or not yet staged (`git
ls-files --cached --others --exclude-standard`), so that a cartridge just written is seen and
the finance project, which git ignores, never is; or, with --paths, the vault-relative paths in
FILE, one per line (for a mock), read from NEXUS_DIR, less what git ignores there. Whatever the
list, the finance project's group (`44_Finance/`, before the move `Finance/`) is dropped by name
before anything is read. The projects' area is `40-49_Projects/` after the move and
`98_PROJECTS/` before it; the vault's own project is `99_SYSTEM/nexus/` before the move and
`40-49_Projects/43_Nexus/nexus/` after it, and keeps its decisions in the house's log. A
cartridge is a folder named `nexus` in a group (an environment's) or in a project's folder inside
a group; folders whose names start with `_` or `.`, such as the old template, are left out.

What it reports, each a report and never a block (RULES.md, "The checks"):
  1. the names (R7, gap 5: every cartridge under one set of names): a cartridge without
     `definition.md`, or without `decisions.md` and with no `Decision_Log.md` that the move
     renames to it; after the move, a `Decision_Log.md` or a `LOG_AGENTS.md` still there, and a
     cartridge the move left in `98_PROJECTS/`; a cartridge out of place, with no group or below
     a project's folder; two cartridges of one name;
  2. the family (R7, gap 6), in a definition with a Status line: on its Parent, Children and
     Shares with lines, the first name in backticks of each item (items split by "," on Children
     and ";" on Shares with) that is no project's folder; more than one parent; a parent and a
     child that do not name each other; a cycle of parents; an environment whose Parent or
     Children line names a project, since its projects are its Family; an environment's Family
     table that is missing, misses a project of its group, names one outside it, or gives a
     project another parent or status than its own definition does;
  3. a project's plan in R7's shape: a roadmap without a "Done when" or a "State" column, and a
     phase without either; and, by the project method (2026-10-07), objectives without a "Met
     when" or a "State" column, an objective without either, or in a state that is not open, met
     or retired;
  4. a finished plan's memory, a `memory.md` in a cartridge's `plans/`, without its distribution.
And it lists, without reporting them, each project's files of the old shape, which wait for its
next plan's first step (R7, gap 5): `objectives.md`, `axioms.md`, `state.md`, a project's own
`00_ROUTER.md`, a definition without a Status line, a `plan.md` without a roadmap, a project
without `report.md`; after the move, its folder in the inbox while a sheet there holds an entry,
which the first step drains with `triage` (R4): a sheet a drain emptied stays, ready for its next
line, and waits for nothing (the rebuild's step 5.7c, 2026-11-28); before the move, also the two
names the move changes. By
the project method: a definition that still holds its objectives or lacks its maximal
objective, a project without `plan.md`, a plan without its objectives, and a project without
its `AGENTS.md`. A project whose
definition's Status or plan's State starts with frozen, closed or archived, or whose files say
`> **Frozen from:**`, keeps the shape it has, its names too, and is listed as resting. Each
`AGENTS.md`'s size is `budget_check.py`'s.

Exit status: 0 when nothing is reported, the waiting files included; 1 when something is,
which is a report; 2 when it could not run (no vault, no projects' area, a list it cannot read
or that leaves the vault, an unreadable file, git failing, or any other error), which is never a
pass. --selftest plants a fault for each finding and each way it can fail to run, and exits 0
only if each one fires as itself.

Why it exists: the rebuild's step 3.7, R7 (NEXUS/90_Office/blueprint/debate-r7.md). It takes
over the projects' checks of the old `coherence.py` (RULES.md, its row), and the lint of step
4.7 runs it.
"""
import argparse
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path, PurePosixPath

AREAS = ("40-49_Projects", "98_PROJECTS")
OWN = {"99_SYSTEM/nexus": "99_SYSTEM/DECISIONS.md",
       "40-49_Projects/43_Nexus/nexus": "00-09_System/02_Office/DECISIONS.md"}
FINANCE = ("44_Finance", "Finance")  # the finance project's group: never listed, never opened
OLD_SHAPE = ("objectives.md", "axioms.md", "state.md", "00_ROUTER.md")
INBOX_SHEETS = ("notes.md", "manual-notes.md", "ideas.md")  # a project's sheets in the inbox (R4)
COMMENT = re.compile(r"<!--.*?-->", re.S)
RESTING = re.compile(r"^\W*(frozen|closed|archived)\b", re.I)
OBJECTIVE = re.compile(r"^\W*(open|met|retired)\b", re.I)  # an objective's state, in words (FEEDBACK.md)
FAMILY = (("Parent", None), ("Children", ","), ("Shares with", ";"))


class CouldNotRun(Exception):
    pass


def git(nexus, *args, data=None):
    return subprocess.run(["git", "-C", str(nexus), *args], input=data, capture_output=True)


def private(path):
    parts = PurePosixPath(path).parts
    return len(parts) > 1 and parts[0] in AREAS and parts[1] in FINANCE


def tracked(nexus, paths_file):
    """The vault-relative paths to check: never an ignored one, never the finance project's."""
    if paths_file:
        try:
            lines = Path(paths_file).read_text("utf-8").splitlines()
        except OSError as e:
            raise CouldNotRun(f"cannot read {paths_file}: {e}")
        files = []
        for line in lines:
            p = line.strip()
            if p.startswith("./"):
                p = p[2:]
            if not p:
                continue
            if p.startswith("/") or ".." in PurePosixPath(p).parts:
                raise CouldNotRun(f"the list names a path outside the vault: {p}")
            files.append(p)
        if (Path(nexus) / ".git").exists():
            out = git(nexus, "check-ignore", "--stdin", data="\n".join(files).encode())
            if out.returncode in (0, 1):
                ignored = set(out.stdout.decode().splitlines())
                files = [f for f in files if f not in ignored]
    else:
        try:
            out = git(nexus, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
        except OSError as e:
            raise CouldNotRun(f"git could not start: {e}")
        if out.returncode != 0:
            raise CouldNotRun(f"git ls-files failed in {nexus}: {out.stderr.decode().strip()}")
        files = [p for p in out.stdout.decode("utf-8").split("\0") if p]
    return [f for f in files if not private(f)]


def cartridges(files):
    """The areas present, {cartridge: its facts}, and {path: what is wrong} for misplaced ones."""
    present = [a for a in AREAS if any(f.startswith(a + "/") for f in files)]
    if not present and not any(f.startswith("99_SYSTEM/nexus/") for f in files):
        raise CouldNotRun(f"no projects' area among the files (looked for {' and '.join(AREAS)})")
    found, misplaced = {}, {}
    for f in files:
        parts = PurePosixPath(f).parts
        if parts[0] in AREAS and "nexus" in parts[1:-1]:
            if any(p.startswith(("_", ".")) for p in parts[1:-1]):
                continue
            i = parts.index("nexus", 1)
            home = "/".join(parts[:i + 1])
            if i == 1:
                misplaced[home] = "a cartridge with no group"
                continue
            if i > 3:
                misplaced[home] = "a cartridge below a project's folder"
                continue
            kind = "environment" if i == 2 else "project"
            group, name, area = parts[1], parts[i - 1], parts[0]
            if home in OWN:
                kind, name = "project", "Nexus"
        elif f.startswith("99_SYSTEM/nexus/"):
            i, home, kind, group, name, area = 1, "99_SYSTEM/nexus", "project", "99_SYSTEM", "Nexus", None
        else:
            continue
        c = found.setdefault(home, {"kind": kind, "name": name, "group": group, "area": area, "files": set()})
        c["files"].add("/".join(parts[i + 1:]))
    if not found and not misplaced:
        raise CouldNotRun("no cartridge in the projects' area (no folder named `nexus`)")
    return present, found, misplaced


def read(nexus, rel):
    try:
        return (Path(nexus) / rel).read_text("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise CouldNotRun(f"cannot read {rel}: {e}")


def holds_entry(nexus, rel):
    """Whether a sheet of the inbox holds anything to drain: a line that is neither its heading,
    its why-comment nor its Format line. A sheet a drain emptied keeps those three alone (R4), and
    his own notes, which carry none of them, count from their first line."""
    if not (Path(nexus) / rel).is_file():
        return False   # listed by git and gone from the folder: nothing left to drain
    for line in COMMENT.sub("", read(nexus, rel)).splitlines():
        line = line.strip()
        if line and not line.startswith(("#", "Format:")):
            return True
    return False


def header(text, label):
    m = re.search(rf"^\*\*{re.escape(label)}:\*\*(.*)$", text or "", re.M)
    return m.group(1).strip() if m else None


def names(value, sep):
    """The first name in backticks of each item of a family line; the line's first, for a Parent."""
    if not value:
        return []
    items = [value] if sep is None else value.split(sep)
    out = []
    for item in items:
        m = re.search(r"`([^`]+)`", item)
        if m:
            out.append(m.group(1))
    return out[:1] if sep is None else out


def resting(definition, plan):
    """"frozen", "closed" or "archived" when the project rests, else None."""
    for t in (definition, plan):
        if t and re.search(r"^> \*\*Frozen from:\*\*", t, re.M):
            return "frozen"
    states = [header(definition, "Status"), header(plan, "State"), header(plan, "Status")]
    for t in (definition, plan):
        m = re.match(r"^---\n(.*?)\n---", t or "", re.S)
        if m:
            states += re.findall(r"^status:\s*(.*)$", m.group(1), re.M)
    for s in states:
        m = RESTING.match(s or "")
        if m:
            return m.group(1).lower()
    return None


def table(text, heading):
    """The rows of the first table under `## heading`, as dicts keyed by the header's cells, or None."""
    m = re.search(rf"^## {re.escape(heading)}\s*$(.*?)(?=^## |\Z)", text or "", re.M | re.S)
    if not m:
        return None
    rows = [[c.strip() for c in l.strip().strip("|").split("|")]
            for l in m.group(1).splitlines() if l.strip().startswith("|")]
    if len(rows) < 2:
        return []
    head = [h.lower() for h in rows[0]]
    return [dict(zip(head, r + [""] * (len(head) - len(r)))) for r in rows[2:] if any(r)]


def check(nexus, files):
    present, carts, misplaced = cartridges(files)
    moved = "40-49_Projects" in present
    findings, waits, listing = [], [], []
    fileset = set(files)
    for home, why in sorted(misplaced.items()):
        findings.append(f"{home}: {why}")
    for home, log in OWN.items():
        if home in carts and log in files:
            carts[home]["files"].add("decisions.md")  # its log is the house's
    by_name = defaultdict(list)
    for home, c in carts.items():
        by_name[c["name"]].append(home)
    for n, homes in sorted(by_name.items()):
        if len(homes) > 1:
            findings.append(f"two cartridges are called `{n}`: " + ", ".join(sorted(homes)))
    defs, status = {}, {}
    for home, c in sorted(carts.items()):
        has = c["files"]
        text = read(nexus, f"{home}/definition.md") if "definition.md" in has else None
        plan = read(nexus, f"{home}/plan.md") if "plan.md" in has else None
        defs[home] = text
        rest = resting(text, plan)
        status[c["name"]] = (header(text, "Status") or "").split(" ")[0].strip("*;,").lower()
        listing.append(f"{home}: {c['kind']} `{c['name']}`" + (f", {rest}" if rest else ""))
        at_move = []
        # 1. The names. A resting project keeps its names too: it is a photograph.
        if moved and (c["area"] == "98_PROJECTS" or home == "99_SYSTEM/nexus"):
            findings.append(f"{home}: the move left it behind")
        if "definition.md" not in has:
            findings.append(f"{home}: no `definition.md`")
        if "decisions.md" not in has and "Decision_Log.md" not in has:
            findings.append(f"{home}: no `decisions.md`")
        for old, new in (("Decision_Log.md", "renamed `decisions.md`"), ("LOG_AGENTS.md", "boxed")):
            if old in has and not rest:
                if moved:
                    findings.append(f"{home}: `{old}` is still here; the move has it {new}")
                else:
                    at_move.append(f"`{old}` {new}")
        # 3. A plan in R7's shape.
        rows = table(plan, "Roadmap")
        if rows:
            if "done when" not in rows[0] or "state" not in rows[0]:
                findings.append(f"{home}/plan.md: its roadmap has no \"Done when\" or no \"State\" column")
            else:
                for r in rows:
                    if not r["done when"] or not r["state"]:
                        first = next(iter(r.values()), "") or "?"
                        findings.append(f"{home}/plan.md: phase {first} has no \"done when\" or no state")
        objectives = table(plan, "Objectives")
        if objectives:
            if "met when" not in objectives[0] or "state" not in objectives[0]:
                findings.append(f"{home}/plan.md: its objectives have no \"Met when\" or no \"State\" column")
            else:
                for r in objectives:
                    first = next(iter(r.values()), "") or "?"
                    if not r["met when"] or not r["state"]:
                        findings.append(f"{home}/plan.md: objective {first} has no \"met when\" or no state")
                    elif not OBJECTIVE.match(r["state"]):
                        findings.append(f"{home}/plan.md: objective {first}'s state is not open, met or retired")
        # 4. A finished plan's memory, distributed at its close.
        for f in sorted(has):
            if f.startswith("plans/") and f.endswith("/memory.md"):
                if not re.search(r"^## Distributed at the plan's close", read(nexus, f"{home}/{f}"), re.M):
                    findings.append(f"{home}/{f}: a finished plan's memory without its distribution")
        # What waits for the next plan.
        if rest:
            continue
        old_files = [f for f in OLD_SHAPE if f in has]
        if text is not None and header(text, "Status") is None:
            old_files.append("definition.md in the old shape")
        if plan is not None and rows is None:
            old_files.append("plan.md without a roadmap")
        if "report.md" not in has and c["kind"] == "project":
            old_files.append("no report.md")
        folder = f"00-09_System/01_Inbox/{c['name']}/"
        if moved and any(f.startswith(folder) and f.count("/") == 3 and f.rsplit("/", 1)[1] in INBOX_SHEETS
                         and holds_entry(nexus, f) for f in files):
            old_files.append(f"its folder in the inbox, `01_Inbox/{c['name']}/`, to drain with `triage`")
        if c["kind"] == "project":  # the project method's cartridge, whole from its birth
            if text is not None and header(text, "Status") is not None and (
                    table(text, "Objectives") is not None or not re.search(r"^## The maximal objective\s*$", text, re.M)):
                old_files.append("definition.md before the project method (its objectives to `plan.md`, "
                                 "its maximal objective and how he imagines it asked)")
            if plan is None:
                old_files.append("no plan.md")
            elif rows is not None and objectives is None:
                old_files.append("plan.md without its objectives")
            if f"{home.rsplit('/', 1)[0]}/AGENTS.md" not in fileset:
                old_files.append("no AGENTS.md")
        if at_move or old_files:
            waits.append(f"{home}: " + "; ".join(
                ([f"at the move, {', '.join(at_move)}"] if at_move else []) +
                ([f"at its next plan, {', '.join(old_files)}"] if old_files else [])))
    # 2. The family, in definitions of R7's shape.
    parent_of, children_of = {}, defaultdict(set)
    for home, text in sorted(defs.items()):
        if not text or header(text, "Status") is None:
            continue
        c, me = carts[home], carts[home]["name"]
        for label, sep in FAMILY:
            for n in names(header(text, label), sep):
                if n not in by_name:
                    findings.append(f"{home}/definition.md: its {label} line names `{n}`, which is no project")
        if c["kind"] == "environment":
            if names(header(text, "Parent"), None) or names(header(text, "Children"), ","):
                findings.append(f"{home}/definition.md: an environment names its projects in its Family, "
                                "not on its Parent or Children line")
            continue
        if len(re.findall(r"`[^`]+`", (header(text, "Parent") or "").split("—")[0])) > 1:
            findings.append(f"{home}/definition.md: more than one parent")
        parents = names(header(text, "Parent"), None)
        if parents:
            parent_of[me] = parents[0]
        children_of[me] |= set(names(header(text, "Children"), ","))
    for child, parent in sorted(parent_of.items()):
        if parent in by_name and child not in children_of.get(parent, set()):
            findings.append(f"`{child}` names `{parent}` as its parent, and `{parent}`'s Children do not name it")
    for parent, kids in sorted(children_of.items()):
        for kid in sorted(kids):
            if kid in by_name and parent_of.get(kid) != parent:
                findings.append(f"`{parent}` names `{kid}` among its Children, and `{kid}`'s Parent is not `{parent}`")
    cycles = set()
    for start in sorted(parent_of):
        seen, n = [start], parent_of[start]
        while n in parent_of and n not in seen:
            seen.append(n)
            n = parent_of[n]
        if n == start and frozenset(seen) not in cycles:
            cycles.add(frozenset(seen))
            findings.append("a cycle of parents: " + " → ".join(f"`{x}`" for x in seen + [start]))
    for home, c in sorted(carts.items()):
        text = defs.get(home)
        if c["kind"] != "environment" or not text or header(text, "Status") is None:
            continue  # an environment's definition in the old shape waits with the rest
        rows = table(text, "Family")
        if rows is None:
            findings.append(f"{home}/definition.md: an environment's definition without its Family")
            continue
        members = {x["name"] for x in carts.values() if x["group"] == c["group"] and x["kind"] == "project"}
        named = set()
        for r in rows:
            n = names(r.get("project", ""), None)
            if not n:
                continue
            n = n[0]
            named.add(n)
            if n not in members:
                findings.append(f"{home}/definition.md: its Family names `{n}`, which is not in its group")
                continue
            given = (names(r.get("parent", ""), None) or [None])[0]
            if "parent" in r and given != parent_of.get(n):
                findings.append(f"{home}/definition.md: its Family gives `{n}` the parent {given or '—'}, "
                                f"and its own definition {parent_of.get(n) or '—'}")
            word = (r.get("status", "").split(" ") or [""])[0].strip("*;,").lower()
            if "status" in r and word and status.get(n) and word != status[n]:
                findings.append(f"{home}/definition.md: its Family says `{n}` is {word}, and its own definition {status[n]}")
        for n in sorted(members - named):
            findings.append(f"{home}/definition.md: its Family misses `{n}`")
    return findings, waits, listing


def run(nexus, paths_file, show_list):
    try:
        findings, waits, listing = check(nexus, tracked(nexus, paths_file))
    except CouldNotRun as e:
        print(f"could not run: {e}")
        return 2
    except Exception as e:  # any other error is never a pass
        print(f"could not run: {type(e).__name__}: {e}")
        return 2
    if show_list:
        print("Cartridges:")
        for l in listing:
            print(f"  {l}")
    for f in findings:
        print(f"report: {f}")
    if waits:
        print("Waiting for each project's next plan (listed, not reported):")
        for w in waits:
            print(f"  {w}")
    print(f"{len(findings)} reported, {len(waits)} cartridges waiting, {len(listing)} cartridges")
    return 1 if findings else 0


def selftest():
    D = ("# {n}: what it is\n\n**Status:** {s}\n**Parent:** {p}\n**Children:** {k}\n"
         "**Shares with:** {sh}\n**Code:** —\n\n## What it is\n\nx\n\n## The maximal objective\n\nx\n\n"
         "## How he imagines it\n\nx\n")

    def d(n, p="—", k="—", s="live since 2026-10-01", sh="—"):
        return D.format(n=n, p=p, k=k, s=s, sh=sh)

    def env(rows):
        return ("# Lab: what it is\n\n**Status:** live since 2026-10-01\n**Parent:** —\n**Children:** —\n"
                "**Shares with:** —\n\n## Family\n\n| Project | Parent | Shares | Status |\n"
                "|---|---|---|---|\n" + "".join(f"| `{a}` | {b} | — | {s} |\n" for a, b, s in rows))
    goals = ("## Objectives\n\n| Id | Objective | Met when | For whom | State |\n|---|---|---|---|---|\n"
             "| O1 | x | what can be seen | the owner | {o} |\n\n")
    road = ("# x: the plan\n\n**State:** {st}\n\n" + goals.format(o="open") +
            "## Roadmap\n\n| Phase | What | Serves | Action plan | Done when | State |\n"
            "|---|---|---|---|---|---|\n| **P0** | The definition | all | this file | his yes | {s} |\n")
    E, A, B = "40-49_Projects/41_Lab/nexus", "40-49_Projects/41_Lab/alpha/nexus", "40-49_Projects/41_Lab/beta/nexus"
    base = {
        f"{E}/definition.md": env([("alpha", "—", "live"), ("beta", "`alpha`", "live")]),
        f"{E}/decisions.md": "# d\n",
        f"{A}/definition.md": d("alpha", k="`beta`"),
        f"{A}/decisions.md": "# d\n", f"{A}/report.md": "# r\n",
        f"{A}/plan.md": road.format(st="live since 2026-10-01", s="done on 2026-10-01"),
        "40-49_Projects/41_Lab/alpha/AGENTS.md": "# alpha: its rules\n",
        f"{B}/definition.md": d("beta", p="`alpha` — its `data/` folder and its format"),
        f"{B}/decisions.md": "# d\n", f"{B}/report.md": "# r\n",
        f"{B}/plan.md": road.format(st="live since 2026-10-01", s="open"),
        "40-49_Projects/41_Lab/beta/AGENTS.md": "# beta: its rules\n",
        "40-49_Projects/42_Mine/_Template/nexus/definition.md": "left out\n",
    }

    def has(text):
        return lambda f, w, e: any(text in x for x in f)

    def waits_for(text):
        return lambda f, w, e: not f and any(text in x for x in w)

    def fails(text):
        return lambda f, w, e: e is not None and text in e

    old = AREAS[1]  # the old projects' folder: its paths are built here, so the gate's check 2
    # does not read this file's plants as his work
    pre = {k.replace("40-49_Projects/41_Lab", old + "/Lab"): v for k, v in base.items()
           if not k.startswith("40-49_Projects/42_Mine")}
    pre.update({old + "/Lab/beta/nexus/LOG_AGENTS.md": "x\n", old + "/Lab/beta/nexus/Decision_Log.md": "x\n"})
    pre.pop(old + "/Lab/beta/nexus/decisions.md")
    plants = [
        ("a clean family", {}, (), lambda f, w, e: not f and not w and e is None),
        ("no definition", {}, (f"{B}/definition.md",), has("no `definition.md`")),
        ("no decisions", {}, (f"{B}/decisions.md",), has("no `decisions.md`")),
        ("an old log after the move", {f"{B}/Decision_Log.md": "x\n"}, (f"{B}/decisions.md",),
         has("`Decision_Log.md` is still here")),
        ("the agents' log after the move", {f"{B}/LOG_AGENTS.md": "x\n"}, (), has("`LOG_AGENTS.md` is still here")),
        ("a cartridge the move left behind", {old + "/Old/gone/nexus/definition.md": d("gone"),
                                              old + "/Old/gone/nexus/decisions.md": "x\n"}, (),
         has(old + "/Old/gone/nexus: the move left it behind")),
        ("a cartridge with no group", {"40-49_Projects/nexus/definition.md": "x\n"}, (), has("a cartridge with no group")),
        ("a cartridge below a project's folder", {"40-49_Projects/41_Lab/alpha/delta/nexus/definition.md": "x\n"}, (),
         has("a cartridge below a project's folder")),
        ("a name that is no project", {f"{B}/definition.md": d("beta", p="`alpha`", sh="`gamma` (a format)")}, (),
         has("its Shares with line names `gamma`, which is no project")),
        ("two cartridges of one name", {"40-49_Projects/42_Mine/alpha/nexus/definition.md": d("alpha"),
                                        "40-49_Projects/42_Mine/alpha/nexus/decisions.md": "x\n",
                                        "40-49_Projects/42_Mine/alpha/nexus/report.md": "x\n"}, (),
         has("two cartridges are called `alpha`")),
        ("more than one parent", {f"{B}/definition.md": d("beta", p="`alpha`, `gamma`")}, (), has("more than one parent")),
        ("a child its parent does not name", {f"{A}/definition.md": d("alpha")}, (), has("Children do not name it")),
        ("a child that names another parent", {f"{B}/definition.md": d("beta")}, (), has("`beta`'s Parent is not `alpha`")),
        ("a cycle of parents", {f"{A}/definition.md": d("alpha", p="`beta`", k="`beta`"),
                                f"{B}/definition.md": d("beta", p="`alpha`", k="`alpha`")}, (), has("a cycle of parents")),
        ("an environment without its Family", {f"{E}/definition.md": "# Lab\n\n**Status:** live since 2026-10-01\n"}, (),
         has("an environment's definition without its Family")),
        ("a Family that misses a project", {f"{E}/definition.md": env([("alpha", "—", "live")])}, (),
         has("its Family misses `beta`")),
        ("a Family that names an outsider", {f"{E}/definition.md": env([("alpha", "—", "live"), ("beta", "`alpha`", "live"),
                                                                       ("zeta", "—", "live")])}, (),
         has("names `zeta`, which is not in its group")),
        ("a Family that gives another parent", {f"{E}/definition.md": env([("alpha", "`beta`", "live"),
                                                                          ("beta", "`alpha`", "live")])}, (),
         has("its Family gives `alpha` the parent beta")),
        ("a Family that gives another status", {f"{E}/definition.md": env([("alpha", "—", "frozen"),
                                                                          ("beta", "`alpha`", "live")])}, (),
         has("its Family says `alpha` is frozen")),
        ("an environment with Children", {f"{E}/definition.md": env([("alpha", "—", "live"), ("beta", "`alpha`", "live")]).replace(
            "**Children:** —", "**Children:** `alpha`, `beta`")}, (), has("an environment names its projects in its Family")),
        ("a phase without its state", {f"{A}/plan.md": road.format(st="live", s="")}, (),
         has("has no \"done when\" or no state")),
        ("a roadmap without a State column", {f"{A}/plan.md": "# x\n\n## Roadmap\n\n| Phase | What | Done when |\n"
                                                              "|---|---|---|\n| **P0** | x | y |\n"}, (),
         has("its roadmap has no \"Done when\" or no \"State\" column")),
        ("the old shape waits", {f"{B}/axioms.md": "x\n", f"{B}/plan.md": "# old\n\n## Blocks\n"}, (),
         waits_for("at its next plan, axioms.md, plan.md without a roadmap")),
        ("an old definition waits", {f"{B}/definition.md": "# beta\n\nWhat it is.\n"}, (),
         lambda f, w, e: any("definition.md in the old shape" in x for x in w)),
        ("no report waits", {}, (f"{B}/report.md",), waits_for("no report.md")),
        ("its inbox folder waits", {"00-09_System/01_Inbox/beta/notes.md": "- x\n", "00-09_System/01_Inbox/beta/sessions/a.md": "x\n"},
         (), waits_for("at its next plan, its folder in the inbox, `01_Inbox/beta/`, to drain with `triage`")),
        ("a sheet a drain emptied does not wait", {"00-09_System/01_Inbox/beta/notes.md":
                                                   "# beta\n\n<!-- why: what he tells an agent,\nover two lines -->\n\n"
                                                   "Format: ``- `N-<id>` <one line>``\n",
                                                   "00-09_System/01_Inbox/beta/ideas.md": "# beta's ideas\n\n\n"}, (),
         lambda f, w, e: not f and not w and e is None),
        ("a note of his own, with no heading, waits", {"00-09_System/01_Inbox/beta/notes.md": "# beta\n\nFormat: x\n",
                                                      "00-09_System/01_Inbox/beta/manual-notes.md": "Una nota suya.\n"}, (),
         waits_for("at its next plan, its folder in the inbox, `01_Inbox/beta/`, to drain with `triage`")),
        ("a report or another file does not wait", {"00-09_System/01_Inbox/beta/sessions/a.md": "x\n",
                                                    "00-09_System/01_Inbox/beta/README.md": "x\n"}, (),
         lambda f, w, e: not f and not w and e is None),
        ("a frozen copy keeps its shape", {f"{B}/axioms.md": "x\n", f"{B}/LOG_AGENTS.md": "x\n",
                                           f"{B}/definition.md": d("beta", p="`alpha`") + "\n> **Frozen from:** `alpha`\n"}, (),
         lambda f, w, e: not f and not w),
        ("a closed plan keeps its shape", {f"{B}/axioms.md": "x\n",
                                           f"{B}/plan.md": road.format(st="closed on 2026-09-30", s="done on 2026-09-30")}, (),
         lambda f, w, e: not f and not w),
        ("a resting word in passing does not rest", {f"{B}/axioms.md": "x\n", f"{B}/definition.md": d(
            "beta", p="`alpha`", s="live since 2026-10-01; its old plan is archived")}, (), waits_for("axioms.md")),
        ("before the move, the names wait", pre, tuple(base),
         waits_for("at the move, `Decision_Log.md` renamed `decisions.md`, `LOG_AGENTS.md` boxed")),
        ("the own project before the move", {"99_SYSTEM/nexus/definition.md": d("Nexus"), "99_SYSTEM/DECISIONS.md": "x\n",
                                             "99_SYSTEM/nexus/report.md": "x\n", "99_SYSTEM/nexus/objectives.md": "x\n"},
         tuple(base), lambda f, w, e: not f and any("99_SYSTEM/nexus: at its next plan, objectives.md" in x for x in w)),
        ("the own project after the move", {"40-49_Projects/43_Nexus/nexus/definition.md": d("Nexus"),
                                            "40-49_Projects/43_Nexus/nexus/report.md": "x\n",
                                            "40-49_Projects/43_Nexus/nexus/plan.md": road.format(st="live", s="open"),
                                            "40-49_Projects/43_Nexus/AGENTS.md": "x\n",
                                            "00-09_System/02_Office/DECISIONS.md": "x\n"}, (),
         lambda f, w, e: not f and not w and e is None),
        ("a definition that still holds its objectives waits", {f"{B}/definition.md": d("beta", p="`alpha`") +
                                                               "\n## Objectives\n\n| Id | Objective |\n|---|---|\n| O1 | x |\n"}, (),
         waits_for("definition.md before the project method")),
        ("a definition without its maximal objective waits", {f"{B}/definition.md": d("beta", p="`alpha`").split(
            "\n## What it is")[0]}, (), waits_for("definition.md before the project method")),
        ("no plan waits", {}, (f"{B}/plan.md",), waits_for("at its next plan, no plan.md")),
        ("a plan without its objectives waits", {f"{B}/plan.md": road.format(st="live", s="open").replace(
            goals.format(o="open"), "")}, (), waits_for("at its next plan, plan.md without its objectives")),
        ("no AGENTS.md waits", {}, ("40-49_Projects/41_Lab/beta/AGENTS.md",), waits_for("at its next plan, no AGENTS.md")),
        ("an objective without its state", {f"{B}/plan.md": road.format(st="live", s="open").replace(
            "| the owner | open |", "| the owner |  |")}, (), has("objective O1 has no \"met when\" or no state")),
        ("an objective in a state no word names", {f"{B}/plan.md": road.format(st="live", s="open").replace(
            "| the owner | open |", "| the owner | achieved |")}, (), has("objective O1's state is not open, met or retired")),
        ("objectives without a State column", {f"{B}/plan.md": road.format(st="live", s="open").replace(
            "| For whom | State |\n|---|---|---|---|---|", "| For whom |\n|---|---|---|---|").replace(
            "| the owner | open |", "| the owner |")}, (), has("its objectives have no \"Met when\" or no \"State\" column")),
        ("a met or retired objective passes", {f"{B}/plan.md": road.format(st="live", s="open").replace(
            "| the owner | open |", "| the owner | met on 2026-10-01 (plans/x/) |\n| O2 | y | z | the owner | retired on 2026-10-01 (D3) |")}, (),
         lambda f, w, e: not f and not w and e is None),
        ("a finished plan's memory without its distribution", {f"{A}/plans/2026-10-01-x/x/memory.md":
                                                              "# x: its memory\n\n### M1 · decision: y\n"}, (),
         has("memory.md: a finished plan's memory without its distribution")),
        ("a distributed memory passes", {f"{A}/plans/2026-10-01-x/x/memory.md": "# x: its memory\n\n"
                                         "## Distributed at the plan's close (2026-10-01 10:00 UTC)\n"}, (),
         lambda f, w, e: not f and not w and e is None),
        ("the finance group is never listed", {"40-49_Projects/44_Finance/nexus/axioms.md": "x\n",
                                               "40-49_Projects/44_Finance/nexus/definition.md": d("money", p="`alpha`")}, (),
         lambda f, w, e: not f and not w and e is None),
        ("could not run: no area", {"elsewhere/x.md": "x\n"}, tuple(base), fails("no projects' area")),
        ("could not run: an unreadable definition", {f"{B}/definition.md/x": "x\n"}, (f"{B}/definition.md",),
         fails("cannot read")),
    ]
    ok = 0
    for name, changes, removals, expect in plants:
        files = dict(base)
        for r in removals:
            files.pop(r, None)
        files.update(changes)
        with tempfile.TemporaryDirectory(prefix="projects_check-") as tmp:
            tmp = Path(tmp)
            for rel, text in files.items():
                (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
                (tmp / rel).write_text(text, "utf-8")
            listf = tmp / "paths.txt"
            listf.write_text("\n".join(k[:-2] if k.endswith("/x") else k for k in files) + "\n", "utf-8")
            try:
                f, w, _ = check(tmp, tracked(tmp, listf))
                e = None
            except CouldNotRun as err:
                f, w, e = [], [], str(err)
            good = expect(f, w, e)
        ok += good
        print(f"{'ok  ' if good else 'FAIL'} {name}" + ("" if good else f": {f} {w} {e}"))
    extra = 0
    with tempfile.TemporaryDirectory(prefix="projects_check-") as tmp:
        tmp = Path(tmp)
        for rel, text in base.items():
            (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
            (tmp / rel).write_text(text, "utf-8")
        for name, content, expected in (("an unreadable list", None, "cannot read"),
                                        ("a list that leaves the vault", "../escape.md\n", "outside the vault")):
            listf = tmp / ("no-such-list.txt" if content is None else "list.txt")
            if content is not None:
                listf.write_text(content, "utf-8")
            try:
                tracked(tmp, listf)
                good = False
            except CouldNotRun as err:
                good = expected in str(err)
            extra += 1
            ok += good
            print(f"{'ok  ' if good else 'FAIL'} could not run: {name}")
        notrepo = run(tmp, None, False) == 2
        extra += 1
        ok += notrepo
        print(f"{'ok  ' if notrepo else 'FAIL'} could not run: git fails outside a repository")
        # From git: what git ignores never shows; what is written and not yet staged does.
        (tmp / "40-49_Projects/46_Private/nexus").mkdir(parents=True)
        (tmp / "40-49_Projects/46_Private/nexus/axioms.md").write_text("x\n", "utf-8")
        (tmp / ".gitignore").write_text("40-49_Projects/46_Private/\n", "utf-8")
        try:
            for cmd in (["init", "-q"], ["add", "-A"]):
                subprocess.run(["git", "-C", str(tmp)] + cmd, check=True, capture_output=True)
            g = tmp / "40-49_Projects/41_Lab/gamma/nexus"
            g.mkdir(parents=True)
            (g / "definition.md").write_text(d("gamma", p="`alpha`"), "utf-8")
            (g / "decisions.md").write_text("x\n", "utf-8")
            (g / "report.md").write_text("x\n", "utf-8")
            f, w, listing = check(tmp, tracked(tmp, None))
            good = (not any("46_Private" in x for x in f + w + listing)
                    and any("`gamma` names `alpha`" in x for x in f))
            print(f"{'ok  ' if good else 'FAIL'} from git, an ignored folder never shows and an unstaged cartridge does"
                  + ("" if good else f": {f} {w}"))
        except (OSError, subprocess.CalledProcessError, CouldNotRun) as err:
            good = False
            print(f"could not run: the case from git: {err}")
        extra += 1
        ok += good
    total = len(plants) + extra
    print(f"{ok} of {total} planted cases gave their own result")
    return 0 if ok == total else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--nexus", help="the vault's folder")
    ap.add_argument("--paths", help="vault-relative paths, one per line, instead of git's list")
    ap.add_argument("--list", action="store_true", help="list every cartridge with its kind")
    ap.add_argument("--selftest", action="store_true", help="plant a fault for each finding")
    args = ap.parse_args()
    if args.selftest:
        sys.exit(selftest())
    if not args.nexus or not Path(args.nexus).is_dir():
        print(f"could not run: no vault at {args.nexus!r}")
        sys.exit(2)
    sys.exit(run(args.nexus, args.paths, args.list))


if __name__ == "__main__":
    main()
