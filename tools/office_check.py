#!/usr/bin/env python3
"""Check the office against the router, and every plan the router names against the plan's shape.

    python3 office_check.py --nexus NEXUS_DIR [--staged] [--list]
    python3 office_check.py --selftest

The router is `PINNED.md` at the vault's root: one table row per open plan, with the work, its
project, its mode, its plan and its pointer. The office is `00-09_System/02_Office/` after the move (`90_Office/` before
it). A path in the router is read from the office, unless its first folder sits at the vault's
root, as a project's cartridge does.

What it reports, each a report and never a block (RULES.md, "The checks"):
  1. a file at the office's top that no plan on the router names, such as a project's definition
     written there instead of in its cartridge (N-202), and a folder there that holds no named
     plan's papers;
  2. a row of the router whose plan or pointer does not exist, whose pointer is not the plan's
     `now.md`, whose mode names none of the three, or that names a plan another row names; a draft
     whose row does not say "a draft", or a row that says so for a live plan;
  3. a plan at the office's top without a line of the plan's shape (Mode, State, Pointer, Done when)
     or without a steps table, and a step without its "done when" or its state (KINDS.md); a plan
     its row calls an export of a live doc keeps its state in its pointer, and a project's plan in its
     cartridge has the shape R7 draws: both are left alone;
  4. a pointer older than the last commit that touched its plan (KINDS.md), from git, unless it
     was rewritten since its own last commit; with --staged, a plan staged for the commit without
     its pointer;
  5. a pointer whose Rewritten line gives no time, `*Rewritten on YYYY-MM-DD HH:MM UTC by …*`, which
     the resume weighs the record's last entry against (the pointer template; R3's close);
  6. a paused plan whose memory, `memory.md` in its folder, is noted up to a time before its
     record's last entry: the note-taker runs at the pause (the project method, 2026-10-07);
  7. a time written ahead of this machine's clock, by more than five minutes, in a pointer's
     Rewritten line, a record's heading or a memory's «Noted up to» line: typed by hand before
     its moment, it misleads the resume, and a note-taker that takes it for its cursor skips
     what comes before it (the rebuild's step 5.7c: on 2026-10-09 two corrections headed 19:40
     UTC were read at 18:49). A record takes a correction entry at its end; a pointer is rewritten.
And it lists, without reporting them, the plans with no memory yet, which open one at their next
session.
The router's size and each pointer's are budget_check.py's (POINTING.md).

Exit status: 0 when nothing is found; 1 when something is, which is a report; 2 when it could
not run (no vault, no router, no office, or any other error), which
is never a pass. --selftest plants a fault for each finding and each way it can fail to run, and
exits 0 only if each one fires as itself.

Why it exists: the rebuild's step 3.3, R3 (NEXUS/00-09_System/02_Office/blueprint/debate-r3.md):
the check at commit that reports a file out of place, the box's second half, and the pointer's
and the plan's checks of KINDS.md.
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

OFFICES = ("00-09_System/02_Office", "90_Office")
ALLOWED_TOP = {"DECISIONS.md", "README.md", "AGENTS.md", "CLAUDE.md"}
MODES = ("normal", "hiperfocus", "autonomous")
SHAPE = ("Mode", "State", "Pointer", "Done when")
NONE = {"", "—", "-", "none", "nothing", "tbd", "todo", "?", "…", "..."}
REWRITTEN = re.compile(r"^\*Rewritten on \d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC\b", re.M)
REWRITTEN_AT = re.compile(r"^\*Rewritten on (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) UTC\b", re.M)
AHEAD = 5  # minutes a written time may run ahead of this machine's clock: two machines' clocks differ a little
NOTED = re.compile(r"^\*Noted up to (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) UTC", re.M)  # the note-taker's cursor
ENTRY = re.compile(r"^## (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) UTC\b", re.M)  # a record's entry (session_record.py)


class CouldNotRun(Exception):
    pass


def office_of(nexus):
    for rel in OFFICES:
        if (nexus / rel).is_dir():
            return nexus / rel, rel
    raise CouldNotRun(f"no office in {nexus} (looked for {' and '.join(OFFICES)})")


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def ticked(cell):
    """The first backticked path in a cell, or the cell itself when it has none."""
    m = re.search(r"`([^`]+)`", cell)
    return (m.group(1) if m else cell).strip()


def parse_router(router):
    """[(row number, name, mode, plan path, pointer path, is an export)] from the router's table. A plan
    cell that says "export" names a plan exported from a live doc, whose state lives in its pointer."""
    try:
        text = router.read_text("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise CouldNotRun(f"cannot read {router}: {e}")
    rows, cols, header_seen = [], None, False
    for n, line in enumerate(text.splitlines(), 1):
        if not line.startswith("|"):
            if cols is not None and line.strip():
                cols = None  # the table has ended
            continue
        c = cells(line)
        low = [x.lower() for x in c]
        if cols is None:
            if not header_seen and "plan" in low and "mode" in low and "pointer" in low:
                header_seen = True
                # The first column names the work; the one called Plan is its file.
                cols = {"name": 0, "file": len(low) - 1 - low[::-1].index("plan"),
                        "mode": low.index("mode"), "pointer": low.index("pointer")}
            continue
        if set("".join(c)) <= set("-: "):
            continue
        if len(c) <= max(cols.values()):
            rows.append((n, c[0], "", "", "", False))
            continue
        rows.append((n, c[cols["name"]], c[cols["mode"]], ticked(c[cols["file"]]), ticked(c[cols["pointer"]]),
                     "export" in re.sub(r"`[^`]*`", "", c[cols["file"]]).lower()))
    return rows, header_seen


def resolve(nexus, office, path):
    """A router path: from the vault's root when its first folder sits there, else from the office."""
    first = path.split("/")[0]
    if first and (nexus / first).is_dir() and first not in (".", ".."):
        return nexus / path
    return office / path


def git(nexus, *args):
    r = subprocess.run(["git", "-C", str(nexus), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or f"git {' '.join(args)} failed")
    return r.stdout


def last_commit(nexus, path):
    out = git(nexus, "log", "-1", "--format=%ct", "--", str(path.relative_to(nexus))).strip()
    return int(out) if out else None


def has_line(text, field):
    """A bold label of the plan's shape at a line's start, or after a sentence on the same line."""
    return re.search(r"(?m)(?:^|\.\s)\*\*" + re.escape(field) + r"\b", text) is not None


def is_draft(plan):
    try:
        m = re.search(r"(?m)^\*\*State:?\*\*:?\s*(\w+)", plan.read_text("utf-8"))
    except (OSError, UnicodeDecodeError):
        return False
    return bool(m) and m.group(1).lower() == "draft"


def shape_findings(plan, label, hiperfocus=False):
    """The plan's shape: its four lines, a steps table, and each step's "done when" and state. A Hiperfocus
    plan has a shape of its own (R6): only its Mode, State and Pointer lines are asked of it."""
    try:
        text = plan.read_text("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return [f"{label}: cannot read it ({e})"]
    found = []
    asked = SHAPE[:3] if hiperfocus else SHAPE
    missing = [f for f in asked if not has_line(text, f)]
    if len(missing) == len(asked):
        return [f"{label}: not a plan in the house's shape, with no line for {', '.join(missing)}: a project's "
                "definition, or an export of a live doc that its router row does not call one"]
    if missing:
        found.append(f"{label}: not in the plan's shape, no line for {', '.join(missing)}")
    if hiperfocus:
        return found
    tables = 0
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        head = lines[i]
        low = [x.lower() for x in cells(head)] if head.startswith("|") else []
        if "done when" in low and i + 1 < len(lines) and set(lines[i + 1].replace("|", "")) <= set("-: "):
            tables += 1
            dw = low.index("done when")
            st = low.index("state") if "state" in low else None
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                row = cells(lines[i])
                step = row[0] or f"line {i + 1}"
                if dw < len(row) and row[dw].lower().strip("*_ ") in NONE:
                    found.append(f"{label}: step {step} has no \"done when\"")
                if st is not None and st < len(row) and row[st].lower().strip("*_ ") in NONE:
                    found.append(f"{label}: step {step} has no state")
                i += 1
            continue
        i += 1
    if not tables:
        found.append(f"{label}: no steps table with a \"Done when\" column")
    return found


def memory_lag(folder):
    """(the memory's cursor, the record's last entry) for a plan's folder: times as text, or None."""
    noted = NOTED.findall((folder / "memory.md").read_text("utf-8", errors="replace"))
    last = None
    for record in sorted((folder / "sessions").glob("*.md")) if (folder / "sessions").is_dir() else ():
        times = ENTRY.findall(record.read_text("utf-8", errors="replace"))
        if times:
            last = max([last] + times) if last else max(times)
    return (max(noted) if noted else None), last


def check(nexus, staged=False, waiting=None, now=None):
    """Return (findings, what was looked at); the plans with no memory yet go to `waiting`, a list, when given.
    `now` is the clock the written times are held against, this machine's unless a test gives one."""
    nexus = Path(nexus)
    if not nexus.is_dir():
        raise CouldNotRun(f"no vault at {nexus}")
    router = nexus / "PINNED.md"
    if not router.is_file():
        raise CouldNotRun(f"no router at {router}")
    office, office_rel = office_of(nexus)
    rows, header_seen = parse_router(router)
    findings, seen = [], []
    if not header_seen:
        findings.append("PINNED.md: no table of plans; its header is Work, Project, Mode, Plan and Pointer, "
                        "with no rows when nothing runs")

    named_files, named_folders, first_row = set(), set(), {}
    plans = []
    for n, name, mode, plan_path, pointer_path, export in rows:
        where = f"PINNED.md, line {n} ({name or 'no name'})"
        if not plan_path or plan_path.lower() in NONE:
            findings.append(f"{where}: names no plan")
            continue
        plan = resolve(nexus, office, plan_path)
        at_top = plan.parent == office
        if at_top:
            named_files.add(plan.name)
            named_folders.add(plan.stem)
        if plan in first_row:
            findings.append(f"{where}: names the same plan as line {first_row[plan]}; keep one row per plan")
            continue
        first_row[plan] = n
        low = mode.lower()
        if not re.search(r"\b(" + "|".join(MODES) + r")\b", low):
            findings.append(f"{where}: its mode is '{mode}', none of normal, Hiperfocus or autonomous")
        if not plan.is_file():
            findings.append(f"{where}: its plan, {plan_path}, does not exist")
            continue
        if is_draft(plan) != ("draft" in low):
            findings.append(f"{where}: its plan's State says {'draft' if is_draft(plan) else 'it is live'}, and its "
                            f"mode cell {'does not' if is_draft(plan) else 'does'} say \"a draft\"")
        pointer = None
        if not pointer_path or pointer_path.lower() in NONE:
            findings.append(f"{where}: names no pointer")
        else:
            pointer = resolve(nexus, office, pointer_path)
            home = (office / plan.stem) if at_top else plan.parent
            if pointer.name != "now.md" or pointer.parent != home:
                place = "the folder named after the plan" if at_top else "the plan's folder"
                findings.append(f"{where}: its pointer, {pointer_path}, is not `now.md` in {place}")
            if not pointer.is_file():
                findings.append(f"{where}: its pointer, {pointer_path}, does not exist")
                pointer = None
        plans.append((where, plan, pointer, "hiperfocus" in low, export, at_top))
        seen.append(str(plan.relative_to(nexus)))

    # 1. The office's top.
    for entry in sorted(office.iterdir()):
        if entry.name.startswith("."):
            continue
        rel = f"{office_rel}/{entry.name}"
        if entry.is_dir():
            if entry.name not in named_folders:
                findings.append(f"{rel}/: papers of no plan the router names")
        elif entry.name not in ALLOWED_TOP and entry.name not in named_files:
            findings.append(f"{rel}: at the office's top, and no plan on the router names it "
                            "(a project's definition goes in its cartridge)")

    # 3. Each plan's shape.
    for where, plan, pointer, hiperfocus, export, at_top in plans:
        # An export's state lives in its pointer; a project's plan in its cartridge has the shape R7 draws.
        if at_top and not export:
            findings += shape_findings(plan, str(plan.relative_to(nexus)), hiperfocus)

    # 6. Each plan's memory: a paused plan's noted to its record's end; a plan with none yet, listed.
    for where, plan, pointer, hiperfocus, export, at_top in plans:
        if not at_top or export:
            continue
        folder, rel = office / plan.stem, str(plan.relative_to(nexus))
        if not (folder / "memory.md").is_file():
            if waiting is not None:
                waiting.append(f"{rel}: no memory.md yet; it opens at the plan's next session")
            continue
        state = re.search(r"(?m)^\*\*State:?\*\*:?\s*(\w+)", plan.read_text("utf-8", errors="replace"))
        paused = (state is not None and state.group(1).lower() == "paused") or \
            any(f"`{plan.name}`" in l and "paused" in l.lower() for l in router.read_text("utf-8").splitlines())
        if paused:
            noted, last = memory_lag(folder)
            if last and (noted is None or noted < last):
                findings.append(f"{rel}: paused, and its memory is noted up to {noted or 'nothing'} while its record "
                                f"runs to {last} UTC: the note-taker runs at the pause")

    # 5. Each pointer's Rewritten line, which the resume weighs the record's last entry against.
    for where, plan, pointer, *_ in plans:
        if pointer is not None and not REWRITTEN.search(pointer.read_text(encoding="utf-8", errors="replace")):
            findings.append(f"{pointer.relative_to(nexus)}: its Rewritten line gives no time "
                            "(*Rewritten on YYYY-MM-DD HH:MM UTC by …*), so the record's last entry cannot be "
                            "weighed against it")

    # 7. A time written ahead of the clock, in a pointer, a record or a memory.
    limit = ((now or datetime.now(timezone.utc)) + timedelta(minutes=AHEAD)).strftime("%Y-%m-%d %H:%M")
    for where, plan, pointer, hiperfocus, export, at_top in plans:
        papers = [(pointer, REWRITTEN_AT, "its Rewritten line")] if pointer is not None else []
        if at_top and not export:
            folder = office / plan.stem
            if (folder / "sessions").is_dir():
                papers += [(record, ENTRY, "an entry's heading") for record in sorted((folder / "sessions").glob("*.md"))]
            if (folder / "memory.md").is_file():
                papers.append((folder / "memory.md", NOTED, "its «Noted up to» line"))
        for path, pattern, what in papers:
            late = sorted(t for t in pattern.findall(path.read_text("utf-8", errors="replace")) if t > limit)
            if late:
                findings.append(f"{path.relative_to(nexus)}: {what} gives a time later than the clock, {late[-1]} UTC: "
                                "typed ahead, it misleads the resume and the note-taker's cursor; a record takes a "
                                "correction entry at its end, and a pointer is rewritten")

    # 4. Each pointer against its plan's last commit.
    if (nexus / ".git").exists():
        try:
            staged_files = set(git(nexus, "diff", "--cached", "--name-only").splitlines()) if staged else set()
            for where, plan, pointer, *_ in plans:
                if pointer is None:
                    continue
                prel, nrel = str(plan.relative_to(nexus)), str(pointer.relative_to(nexus))
                if staged:
                    if prel in staged_files and nrel not in staged_files:
                        findings.append(f"{prel}: staged for this commit without its pointer, {nrel}")
                    continue
                if git(nexus, "status", "--porcelain", "--", nrel).strip():
                    continue  # rewritten since its last commit, or new: newer than any commit of its plan
                tp, tn = last_commit(nexus, plan), last_commit(nexus, pointer)
                if tp is not None and (tn is None or tn < tp):
                    findings.append(f"{nrel}: older than the last commit that touched its plan, {prel}")
        except RuntimeError as e:
            raise CouldNotRun(f"git: {e}")
    elif staged:
        raise CouldNotRun(f"--staged needs a git repository at {nexus}")
    return findings, seen


# ── the self-test ────────────────────────────────────────────────────────────────

PLAN = """# A plan

<!-- why: a planted plan. -->

**Mode:** normal
**State:** live since 2026-09-30
**Pointer:** `a-plan/now.md`
**Serves:** keep
**Done when:** it is done, and the owner says yes

## Steps

| # | Step | Who | Where | Done when | State |
|---|---|---|---|---|---|
| 1 | Do it | Claude | here | it is done | open |
"""
POINTER = "# Where we are\n\n*Rewritten on 2026-09-30 10:00 UTC by Claude, in Cowork, after a planted turn.*\n"
ROUTER = """# PINNED — the router

| Work | Project | Mode | Plan | Pointer |
|---|---|---|---|---|
| A plan | Nexus | normal | `a-plan.md` | `a-plan/now.md` |
"""


def selftest():
    failures, count = [], 0

    def build(root, office="00-09_System/02_Office", router=ROUTER, plan=PLAN, extra=None):
        nexus = Path(root) / "NEXUS"
        (nexus / office / "a-plan").mkdir(parents=True)
        (nexus / "40-49_Projects" / "Game" / "nexus").mkdir(parents=True)
        if router is not None:
            (nexus / "PINNED.md").write_text(router)
        (nexus / office / "a-plan.md").write_text(plan)
        (nexus / office / "a-plan" / "now.md").write_text(POINTER)
        (nexus / office / "DECISIONS.md").write_text("# Decisions\n")
        for rel, text in (extra or {}).items():
            (nexus / rel).parent.mkdir(parents=True, exist_ok=True)
            (nexus / rel).write_text(text)
        return nexus

    def expect(label, want, **kw):
        """want: a text every finding must hold (one finding exactly), None for clean, or 'could not run'."""
        nonlocal count
        count += 1
        staged = kw.pop("staged", False)
        setup = kw.pop("setup", None)
        now = kw.pop("now", None)
        with tempfile.TemporaryDirectory() as tmp:
            try:
                nexus = build(tmp, **kw)
                if setup:
                    setup(nexus)
                found, _ = check(nexus, staged=staged, now=now)
            except CouldNotRun as e:
                if want != "could not run":
                    failures.append(f"{label}: could not run ({e})")
                return
            if want == "could not run":
                failures.append(f"{label}: expected 'could not run', got {found}")
            elif want is None and found:
                failures.append(f"{label}: expected nothing, got {found}")
            elif want is not None and (len(found) != 1 or want not in found[0]):
                failures.append(f"{label}: expected one finding with '{want}', got {found}")

    def gitrepo(nexus, *commits):
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                   GIT_COMMITTER_EMAIL="t@t")
        run = lambda *a, **k: subprocess.run(["git", "-C", str(nexus), *a], check=True, capture_output=True,
                                             env=dict(env, **k))
        run("init", "-q")
        run("add", "-A")
        run("commit", "-q", "-m", "first", GIT_AUTHOR_DATE="2026-09-30T10:00:00", GIT_COMMITTER_DATE="2026-09-30T10:00:00")
        for i, (rel, text, stage_only) in enumerate(commits):
            (nexus / rel).write_text(text)
            run("add", rel)
            if not stage_only:
                t = f"2026-09-30T1{i + 1}:00:00"
                run("commit", "-q", "-m", f"change {i}", GIT_AUTHOR_DATE=t, GIT_COMMITTER_DATE=t)

    office = "00-09_System/02_Office"
    expect("a clean office", None)
    expect("a clean office before the move", None, office="90_Office")
    expect("a project's definition at the office's top (N-202)", "mobile-puzzles.md",
           extra={f"{office}/mobile-puzzles.md": "# Mobile puzzles\n\nWhat the game is.\n"})
    expect("a folder of papers with no plan", "pile/",
           extra={f"{office}/pile/paper.md": "A paper.\n"})
    expect("a router row whose plan is missing", "does not exist",
           router=ROUTER + "| Gone | Nexus | normal | `gone.md` | `gone/now.md` |\n")
    expect("a router row with no pointer", "names no pointer",
           router=ROUTER.replace("`a-plan/now.md` |", "— |"))
    expect("a router row whose pointer is missing", "does not exist",
           setup=lambda n: (n / office / "a-plan" / "now.md").unlink())
    expect("a router row with no mode", "none of normal",
           router=ROUTER.replace("| normal |", "| someday |"))
    expect("a plan in a cartridge, read from the vault's root", None,
           router=ROUTER + "| Game | Game | normal | `40-49_Projects/Game/nexus/plan.md` | "
                           "`40-49_Projects/Game/nexus/now.md` |\n",
           extra={"40-49_Projects/Game/nexus/plan.md": PLAN,
                  "40-49_Projects/Game/nexus/now.md": POINTER})
    expect("a plan without its Mode line", "no line for Mode", plan=PLAN.replace("**Mode:** normal\n", ""))
    expect("a file on the router with none of the plan's lines", "not a plan in the house's shape",
           plan="# Our plan\n\nWhat we will do, as a live doc exported.\n")
    expect("an export its router row calls one, whose state lives in its pointer", None,
           router=ROUTER.replace("| `a-plan.md` |", "| `a-plan.md`, an export of its live doc |"),
           plan="# Our plan\n\nWhat we will do, as a live doc exported.\n")
    expect("a Hiperfocus plan, whose shape is R6's", None,
           router=ROUTER.replace("| normal |", "| Hiperfocus, paused |"), plan=PLAN.split("**Done when:**")[0])
    expect("a plan without a steps table", "no steps table",
           plan=PLAN.split("## Steps")[0])
    expect("a step without its done when", "no \"done when\"",
           plan=PLAN.replace("| here | it is done | open |", "| here |  | open |"))
    expect("a step without its state", "no state",
           plan=PLAN.replace("| it is done | open |", "| it is done | — |"))
    expect("a pointer older than its plan's last commit", "older than the last commit",
           setup=lambda n: gitrepo(n, (f"{office}/a-plan.md", PLAN + "\nA change.\n", False)))
    expect("a pointer rewritten after its plan", None,
           setup=lambda n: gitrepo(n, (f"{office}/a-plan.md", PLAN + "\nA change.\n", False),
                                   (f"{office}/a-plan/now.md", POINTER.replace("10:00", "12:00"), False)))
    expect("a pointer rewritten and not yet committed", None,
           setup=lambda n: (gitrepo(n, (f"{office}/a-plan.md", PLAN + "\nA change.\n", False)),
                            (n / office / "a-plan" / "now.md").write_text(POINTER.replace("10:00", "13:00"))))
    expect("a plan staged without its pointer", "without its pointer", staged=True,
           setup=lambda n: gitrepo(n, (f"{office}/a-plan.md", PLAN + "\nA change.\n", True)))
    expect("a plan staged with its pointer", None, staged=True,
           setup=lambda n: gitrepo(n, (f"{office}/a-plan.md", PLAN + "\nA change.\n", True),
                                   (f"{office}/a-plan/now.md", POINTER.replace("10:00", "12:00"), True)))
    expect("no router", "could not run", router=None)
    expect("a router with no table of plans", "no table of plans", router="# PINNED\n\nNothing runs.\n",
           extra=None, setup=lambda n: (n / office / "a-plan.md").unlink() or __import__("shutil").rmtree(n / office / "a-plan"))
    expect("a router with its table and no rows, and an empty office", None,
           router=ROUTER.split("| A plan |")[0],
           setup=lambda n: (n / office / "a-plan.md").unlink() or __import__("shutil").rmtree(n / office / "a-plan"))
    expect("two rows naming one plan", "names the same plan",
           router=ROUTER + "| A plan again | Nexus | autonomous | `a-plan.md` | `a-plan/now.md` |\n")
    expect("a mode named inside the cell, after its pause", None,
           router=ROUTER.replace("| normal |", "| paused since 2026-09-27 (normal) |"))
    expect("a draft whose row does not say so", "does not say \"a draft\"",
           plan=PLAN.replace("**State:** live since 2026-09-30", "**State:** draft, which nobody executes"))
    expect("a draft whose row says so", None,
           router=ROUTER.replace("| normal |", "| normal, a draft |"),
           plan=PLAN.replace("**State:** live since 2026-09-30", "**State:** draft, which nobody executes"))
    expect("a live plan whose row says it is a draft", "does say \"a draft\"",
           router=ROUTER.replace("| normal |", "| normal, a draft |"))
    expect("a pointer not named now.md", "is not `now.md`",
           router=ROUTER.replace("`a-plan/now.md`", "`a-plan/where.md`"),
           extra={f"{office}/a-plan/where.md": POINTER})
    expect("a pointer outside the plan's folder", "is not `now.md`",
           router=ROUTER.replace("`a-plan/now.md`", "`a-plan/old/now.md`"),
           extra={f"{office}/a-plan/old/now.md": POINTER})
    def only_export(n):
        (n / office / "a-plan.md").unlink()
        __import__("shutil").rmtree(n / office / "a-plan")
    expect("the word export inside the plan's name, with no plan lines", "not a plan in the house's shape",
           router=ROUTER.replace("a-plan", "export-plan"),
           extra={f"{office}/export-plan.md": "# Export catalogue\n\nNotes.\n",
                  f"{office}/export-plan/now.md": POINTER}, setup=only_export)
    expect("a step whose done when is TBD", "no \"done when\"",
           plan=PLAN.replace("| here | it is done | open |", "| here | TBD | open |"))
    expect("a bold Mode inside a step, and no Mode line", "no line for Mode",
           plan=PLAN.replace("**Mode:** normal\n", "").replace("| Do it |", "| Set the **Mode** |"))
    expect("a project's plan in its cartridge, whose shape is R7's", None,
           router=ROUTER + "| Game | Game | normal | `40-49_Projects/Game/nexus/plan.md` | "
                           "`40-49_Projects/Game/nexus/now.md` |\n",
           extra={"40-49_Projects/Game/nexus/plan.md": "# Game's plan\n\nBlocks.\n",
                  "40-49_Projects/Game/nexus/now.md": POINTER})
    expect("a pointer whose Rewritten line has no time", "gives no time",
           setup=lambda n: (n / office / "a-plan" / "now.md").write_text(POINTER.replace("10:00 UTC", "HH:MM UTC")))
    expect("a pointer with no Rewritten line", "gives no time",
           setup=lambda n: (n / office / "a-plan" / "now.md").write_text("# Where we are\n"))
    paused = PLAN.replace("**State:** live since 2026-09-30", "**State:** paused on 2026-09-30, at his word")
    memory = "# A plan: its memory\n\n### M1 · decision: x\n\n*Noted up to 2026-09-30 {t} UTC, the record's last entry read.*\n"
    record = {f"{office}/a-plan/sessions/2026-09-30-cowork.md": "# the record\n\n## 2026-09-30 10:00 UTC · the owner · step 1\n\nx\n"}
    expect("a paused plan whose memory lags its record", "the note-taker runs at the pause", plan=paused,
           extra=dict(record, **{f"{office}/a-plan/memory.md": memory.format(t="09:00")}))
    expect("a paused plan whose memory reaches its record's end", None, plan=paused,
           extra=dict(record, **{f"{office}/a-plan/memory.md": memory.format(t="10:00")}))
    expect("a paused plan whose memory was never noted", "noted up to nothing", plan=paused,
           extra=dict(record, **{f"{office}/a-plan/memory.md": "# A plan: its memory\n"}))
    expect("a plan paused on its router row", "the note-taker runs at the pause",
           router=ROUTER.replace("| normal |", "| normal, paused since 2026-09-30 |"),
           extra=dict(record, **{f"{office}/a-plan/memory.md": memory.format(t="09:00")}))
    expect("a live plan whose memory lags is no report", None,
           extra=dict(record, **{f"{office}/a-plan/memory.md": memory.format(t="09:00")}))
    # A time typed ahead of the clock (step 5.7c): the planted pointer says 10:00, the record 10:00.
    clock = lambda hhmm: datetime(2026, 9, 30, int(hhmm[:2]), int(hhmm[3:]), tzinfo=timezone.utc)
    ahead = {f"{office}/a-plan/sessions/2026-09-30-cowork.md": "# the record\n\n## 2026-09-30 10:00 UTC · the owner · step 1\n\nx\n\n"
                                                              "## 2026-09-30 10:20 UTC · Claude, a correction\n\ny\n"}
    expect("a record's heading later than the clock", "an entry's heading gives a time later than the clock, 2026-09-30 10:20",
           extra=ahead, now=clock("10:00"))
    expect("the same record once the clock has passed it", None, extra=ahead, now=clock("10:20"))
    expect("a heading four minutes ahead is within two clocks' slack", None, extra=ahead, now=clock("10:16"))
    expect("a pointer rewritten later than the clock", "its Rewritten line gives a time later than the clock", now=clock("09:00"))
    expect("a memory noted up to a time later than the clock", "its «Noted up to» line gives a time later than the clock",
           extra=dict(record, **{f"{office}/a-plan/memory.md": memory.format(t="10:30")}), now=clock("10:00"))
    for label, extra, listed in (("a plan with no memory yet is listed, not reported", None, True),
                                 ("a plan with its memory is not listed", {f"{office}/a-plan/memory.md": memory.format(t="10:00")}, False)):
        count += 1
        with tempfile.TemporaryDirectory() as tmp:
            waiting = []
            found, _ = check(build(tmp, extra=extra), waiting=waiting)
            if found or any("no memory.md yet" in w for w in waiting) != listed:
                failures.append(f"{label}: got {found} {waiting}")
    expect("--staged outside git", "could not run", staged=True)
    count += 1
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "NEXUS").mkdir()
        (Path(tmp) / "NEXUS" / "PINNED.md").write_text(ROUTER)
        try:
            check(Path(tmp) / "NEXUS")
            failures.append("no office: expected 'could not run'")
        except CouldNotRun:
            pass
    count += 1
    try:
        check(Path("/nonexistent-vault-for-the-selftest"))
        failures.append("no vault: expected 'could not run'")
    except CouldNotRun:
        pass

    print("\n".join(failures) if failures else f"Self-test: all {count} planted cases gave their own result.")
    return not failures


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--nexus", help="the vault's folder")
    ap.add_argument("--staged", action="store_true", help="at a commit: a plan staged without its pointer")
    ap.add_argument("--list", action="store_true", help="also print the plans looked at")
    ap.add_argument("--selftest", action="store_true", help="plant the faults and check each fires")
    args = ap.parse_args()
    try:
        if args.selftest:
            sys.exit(0 if selftest() else 1)
        if not args.nexus:
            raise CouldNotRun("no --nexus given")
        waiting = []
        findings, seen = check(args.nexus, staged=args.staged, waiting=waiting)
    except CouldNotRun as e:
        print(f"could not run: {e}")
        sys.exit(2)
    except Exception as e:  # never a pass
        print(f"could not run: unexpected {type(e).__name__}: {e}")
        sys.exit(2)
    if args.list:
        for s in seen:
            print(f"plan  {s}")
    for f in findings:
        print(f"report  {f}")
    for w in waiting:
        print(f"waits  {w}")
    print((f"{len(findings)} to look at in the office." if findings else "The office matches the router.")
          + (f" {len(waiting)} plans have no memory yet (listed, not reported)." if waiting else ""))
    sys.exit(1 if findings else 0)


if __name__ == "__main__":
    main()
