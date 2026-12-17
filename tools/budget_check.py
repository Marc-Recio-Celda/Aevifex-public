#!/usr/bin/env python3
"""Measure the entry files against their budgets in POINTING.md, and report each one over.

    python3 budget_check.py POINTING.md --workspace DIR [--list]
    python3 budget_check.py POINTING.md --selftest

Where it looks, in the workspace (the owner's `~/Documents/Aevifex`): its own repository and
the vault, `NEXUS/`, with any repository nested in the vault. It leaves out the other
repositories inside the workspace, hidden folders (`.git`, `.claude` and its worktrees),
the archive, and a plan's papers in the office, where drafts of entry files are records. It never
walks into, nor lists, a folder the catalogue never reads (a security, `Config` or finance folder,
his life's) or the audit's final set, wherever they sit (`catalogue.py`; the lint, 4.7).

What it measures:
  - every `AGENTS.md` and `CLAUDE.md`;
  - the router, `NEXUS/PINNED.md`, and every plan's pointer, `now.md`, in the vault, but for the
    archive and a project's finished plans (`plans/`), which are records (R3);
  - the entry cards' sources, `tools/entry/*.md`: the budget is on the text the owner writes;
  - the skills' list: each skill's name and description, `skills/*/SKILL.md`; and, since a
    skill listed twice fires as either, two skills with one name, or a name that differs from
    its folder (R10, 2026-10-02: B5's test that no skill is listed twice, within one folder).

The budgets come from POINTING.md's table under "The budgets" (its columns Files, Lines
and Bytes), so the rule has one source: change the table, and the check changes with it.
A cell holds a number, or "—" for no budget; anything else is an error. A file takes the
first row whose pattern fits it. Sizes are raw bytes, HTML comments included, since
Cowork reads them raw; the report adds an estimate of what Claude Code loads, which
strips block-level comments outside code blocks (card 8).

Exit status: 0 when everything is within budget; 1 when something is over, which is a
report, not a block (RULES.md); 2 when it could not run (a missing input, table, row or
skills folder, a cell that is not a number, a file it cannot read, no entry files, or
any other error), which is never a pass. --selftest plants a fault for each budget in
the table and each way the check can fail to run, and exits 0 only if each one fires as
itself.

Why it exists: the rebuild's step 2.6, B5 (NEXUS/90_Office/blueprint/debate-b5.md). It is
the standing kind's check in KINDS.md, and PHILOSOPHY.md's "every entry file passes its
size check". The lint of step 4.7 runs it.
"""
import argparse
import fnmatch
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalogue  # noqa: E402  one source for the folders no check walks: what the catalogue never reads

HEADING = "The budgets"
SKILLS = "The skills' list"
SKIP = {"91_ARCHIVE", "09_Archive", "node_modules", "__pycache__"}
PROJECTS = ("40-49_Projects", "98_PROJECTS")  # a finished plan waits in its project's plans/
OFFICES = (("90_Office",), ("00-09_System", "02_Office"))  # a plan's papers sit one level below
NAMES = ("AGENTS.md", "CLAUDE.md")
BLOCK_COMMENT = re.compile(r"^[ \t]*<!--.*?-->[ \t]*(?:\n|\Z)", re.S | re.M)
FENCED = re.compile(r"(^(?:```|~~~).*?^(?:```|~~~)[^\n]*$)", re.S | re.M)


class CouldNotRun(Exception):
    pass


def number(cell, where):
    if cell in ("—", "-", ""):
        return None
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+|\d+", cell):
        return int(cell.replace(",", ""))
    raise CouldNotRun(f"the budgets table has '{cell}' under {where}: only a number or — is read")


def parse_budgets(path):
    """Return {piece: (patterns, lines or None, bytes or None)}, in the table's order."""
    try:
        text = Path(path).read_text("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise CouldNotRun(f"cannot read {path}: {e}")
    rows, inside, cols = {}, False, None
    for line in text.splitlines():
        heading = re.match(r"^#{2,4}\s+(.*?)\s*$", line)
        if heading:
            inside = heading.group(1).startswith(HEADING)
            continue
        if not inside or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cols is None:
            cols = {name: i for i, name in enumerate(cells)}
            if not {"Files", "Lines", "Bytes"} <= set(cols):
                raise CouldNotRun("the budgets table lacks a Files, Lines or Bytes column")
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        piece = cells[0].strip("*")
        rows[piece] = (re.findall(r"`([^`]+)`", cells[cols["Files"]]),
                       number(cells[cols["Lines"]], f"'{piece}', Lines"),
                       number(cells[cols["Bytes"]], f"'{piece}', Bytes"))
    if not rows:
        raise CouldNotRun(f"no table under a heading '{HEADING}' in {path}")
    if SKILLS not in rows:
        raise CouldNotRun(f"the budgets table has no row '{SKILLS}'")
    return rows


def never_walked(name, parent):
    """A folder no walk enters, nor lists: a security, `Config` or finance folder, his life's, and
    the audit's final set (`catalogue.py`'s never-read rule), wherever they sit."""
    return catalogue.private_folder(name) or catalogue.final_set(tuple(parent.parts) + (name,))


def papers(rel):
    """True for a folder inside a plan's papers, below the office."""
    parts = rel.parts
    return parts[:1] == ("NEXUS",) and any(
        parts[1:1 + len(o)] == o and len(parts) > 1 + len(o) for o in OFFICES)


def entry_files(workspace):
    """Every AGENTS.md and CLAUDE.md measured, relative to the workspace."""
    found = []
    for root, dirs, files in os.walk(workspace):
        rel = Path(root).relative_to(workspace)
        in_vault = rel.parts[:1] == ("NEXUS",)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP
                         and not never_walked(d, rel) and not papers(rel / d)
                         and (in_vault or d == "NEXUS" or not (Path(root) / d / ".git").exists()))
        found += [rel / f for f in sorted(files) if f in NAMES]
    return found


def pointer_files(workspace):
    """The router and every open plan's pointer, relative to the workspace (R3)."""
    vault = workspace / "NEXUS"
    found = [Path("NEXUS/PINNED.md")] if (vault / "PINNED.md").is_file() else []
    for root, dirs, files in os.walk(vault):
        rel = Path(root).relative_to(workspace)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP and not never_walked(d, rel)
                         and not (d == "plans" and any(a in rel.parts for a in PROJECTS)))
        found += [rel / f for f in sorted(files) if f == "now.md"]
    return found


def read(path):
    try:
        return Path(path).read_text("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise CouldNotRun(f"cannot read {path}: {e}")


def loaded_size(text):
    """Bytes left once block-level comments outside code blocks are stripped (card 8)."""
    parts = FENCED.split(text)
    return sum(len((p if i % 2 else BLOCK_COMMENT.sub("", p)).encode()) for i, p in enumerate(parts))


def skills_list(workspace):
    """[(name, characters of its name and description, characters of its description, its folder)]."""
    folder = workspace / "skills"
    if not folder.is_dir():
        raise CouldNotRun(f"no skills folder at {folder}")
    out = []
    for skill in sorted(folder.glob("*/SKILL.md")):
        head = re.match(r"^---\n(.*?)\n---", read(skill), re.S)
        fields = head.group(1) if head else ""
        name = re.search(r"^name:\s*(.*)$", fields, re.M)
        desc = re.search(r"^description:\s*(.*?)(?=^[\w-]+:|\Z)", fields, re.M | re.S)
        name = name.group(1).strip() if name else skill.parent.name
        desc = re.sub(r"\s+", " ", desc.group(1).lstrip(">|-").strip()).strip("\"'") if desc else ""
        out.append((name, len(name) + len(desc), len(desc), skill.parent.name))
    if not out:
        raise CouldNotRun(f"no skill in {folder}")
    return out


def first_row(rows, key):
    return next((p for p, r in rows.items() if p != SKILLS
                 and any(fnmatch.fnmatchcase(key, pat) for pat in r[0])), None)


def check(pointing, workspace):
    """Return (findings over budget, every measure), each a (piece, text) pair."""
    try:
        return _check(pointing, Path(workspace).resolve())
    except CouldNotRun:
        raise
    except Exception as e:  # anything unforeseen is "could not run", never a pass
        raise CouldNotRun(f"unexpected {type(e).__name__}: {e}")


def _check(pointing, workspace):
    if not workspace.is_dir():
        raise CouldNotRun(f"no workspace at {workspace}")
    rows = parse_budgets(pointing)
    files = entry_files(workspace)
    if not files:
        raise CouldNotRun(f"no AGENTS.md or CLAUDE.md in {workspace}")
    over, measures = [], []

    def measure(piece, what, value, budget, unit):
        text = f"{what}: {value:,} {unit}" + (f" (budget {budget:,})" if budget is not None else "")
        measures.append((piece, text))
        if budget is not None and value > budget:
            over.append((piece, text))

    cards = [p.relative_to(workspace) for p in sorted((workspace / "tools" / "entry").glob("*.md"))]
    for rel in cards + files + pointer_files(workspace):
        text = read(workspace / rel)
        piece = first_row(rows, str(rel))
        if piece is None:
            continue
        measure(piece, f"{rel} ({loaded_size(text):,} as Claude Code loads it)",
                len(text.encode()), rows[piece][2], "bytes")
        measure(piece, str(rel), len(text.splitlines()), rows[piece][1], "lines")

    skills = skills_list(workspace)
    for name, _, desc, folder in skills:
        if not 1 <= desc <= 1024:
            over.append((SKILLS, f"{name}'s description: {desc:,} characters (1 to 1,024)"))
        if name != folder:
            over.append((SKILLS, f"skills/{folder}/SKILL.md is named {name}: a skill's name is its folder's"))
    for name in sorted({s[0] for s in skills if sum(t[0] == s[0] for t in skills) > 1}):
        folders = ", ".join(f"skills/{s[3]}" for s in skills if s[0] == name)
        over.append((SKILLS, f"two skills named {name}: {folders}"))
    measure(SKILLS, f"{len(skills)} skills' names and descriptions",
            sum(s[1] for s in skills), rows[SKILLS][2], "characters")
    return over, measures


def selftest(pointing):
    """Plant a fault for each budget and each way the check can fail to run."""
    rows = parse_budgets(pointing)
    plain = {p: r for p, r in rows.items() if p != SKILLS}
    failures, count = [], 0

    def expect(label, piece, ws, point=pointing):
        nonlocal count
        count += 1
        try:
            over, _ = check(point, ws)
        except CouldNotRun as e:
            if piece is not None:
                failures.append(f"{label}: could not run ({e})")
            return
        if piece is None:
            failures.append(f"{label}: expected 'could not run', got {len(over)} finding(s)")
        elif not over or any(o[0] != piece for o in over):
            failures.append(f"{label}: expected '{piece}' alone, got {[o[0] for o in over]}")

    def plant(label, piece, ws, files, point=pointing):
        before = {p: p.read_bytes() if p.exists() else None for p in files}
        for p, content in files.items():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(content.encode() if isinstance(content, str) else content)
        expect(label, piece, ws, point)
        for p, content in before.items():
            p.write_bytes(content) if content is not None else p.unlink()

    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "ws"
        clean = {
            ".git/HEAD": "", "NEXUS/.git/HEAD": "",
            "tools/entry/claude.md": "A card.\n", "tools/entry/cowork.md": "A card.\n",
            "AGENTS.md": "A rule.\n", "CLAUDE.md": "@AGENTS.md\n",
            "NEXUS/AGENTS.md": "The desk governs.\n", "NEXUS/CLAUDE.md": "@AGENTS.md\n",
            "NEXUS/40/AGENTS.md": "A place's rule.\n", "NEXUS/40/CLAUDE.md": "@AGENTS.md\n",
            "NEXUS/90_Office/plan/draft/AGENTS.md": "x" * 100000,  # a plan's papers: not measured
            "NEXUS/40-49_Projects/p/nexus/plans/2026-10-01-a/now.md": "x" * 100000,  # finished: not measured
            "NEXUS/00-09_System/09_Archive/old/now.md": "x" * 100000,  # boxed: not measured
            "NEXUS/00-09_System/00_Index/Config/AGENTS.md": "x" * 100000,  # never walked, nor these
            "NEXUS/00-09_System/06_Security/now.md": "x" * 100000,
            "NEXUS/40-49_Projects/" + "44" + "_Finance/AGENTS.md": "x" * 100000,  # built so the gate does not read a group
            "NEXUS/50-59_Life/now.md": "x" * 100000,
            "NEXUS/00-09_System/05_AI/cases/final/AGENTS.md": "x" * 100000,
            "skills/one/SKILL.md": "---\nname: one\ndescription: Use it.\n---\n",
        }
        for rel, content in clean.items():
            (ws / rel).parent.mkdir(parents=True, exist_ok=True)
            (ws / rel).write_text(content)
        count += 1
        over, measures = check(pointing, ws)
        if over:
            failures.append(f"a clean workspace reported {over}")

        for piece, (patterns, lines, size) in plain.items():
            target = None
            for pat in patterns:
                key = pat.replace("**/", "q/").replace("*", "x").replace("?", "x")
                if first_row(rows, key) == piece:
                    target = ws / key
                    break
            if target is None:
                failures.append(f"'{piece}': no file can be planted that this row alone measures")
                continue
            if lines is not None:
                plant(f"'{piece}' one line over", piece, ws, {target: "r\n" * (lines + 1)})
            if size is not None:
                plant(f"'{piece}' one byte over", piece, ws, {target: "x" * (size + 1)})

        many = rows[SKILLS][2] // 1000 + 1
        plant("the skills' list over", SKILLS, ws,
              {ws / f"skills/s{i}/SKILL.md": f"---\nname: s{i}\ndescription: {'d' * 1000}\n---\n"
               for i in range(many)})
        plant("a description over 1,024", SKILLS, ws,
              {ws / "skills/one/SKILL.md": f"---\nname: one\ndescription: {'d' * 1025}\n---\n"})
        plant("an empty description", SKILLS, ws, {ws / "skills/one/SKILL.md": "---\nname: one\n---\n"})
        plant("a name that differs from its folder", SKILLS, ws,
              {ws / "skills/one/SKILL.md": "---\nname: uno\ndescription: Use it.\n---\n"})
        plant("two skills with one name", SKILLS, ws,
              {ws / "skills/two/SKILL.md": "---\nname: one\ndescription: Use it too.\n---\n"})

        expect("a missing workspace", None, Path(tmp) / "missing")
        bad = Path(tmp) / "bad.md"
        table = "## The budgets\n\n| Piece | Files | Lines | Bytes |\n|---|---|---|---|\n"
        for label, text in [
            ("no budgets table", "# Nothing here\n"),
            ("no row for the skills' list", table + "| The desk | `AGENTS.md` | 200 | 10,000 |\n"),
            ("a budget that is not a number", table + "| The desk | `AGENTS.md` | 200 | 10 KB |\n"
             "| The skills' list | `skills/*/SKILL.md` | — | 8,000 |\n"),
        ]:
            bad.write_text(text)
            expect(label, None, ws, bad)
        plant("a file that is not UTF-8", None, ws, {ws / "NEXUS/40/AGENTS.md": b"\xff\xfe rules"})
        (ws / "skills").rename(ws / "skills-away")
        expect("no skills folder", None, ws)
        (ws / "skills-away").rename(ws / "skills")

    print("\n".join(failures) if failures else f"Self-test: all {count} planted faults fired as themselves.")
    return not failures


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pointing", help="POINTING.md, which holds the budgets")
    parser.add_argument("--workspace", help="the workspace folder (Aevifex)")
    parser.add_argument("--list", action="store_true", help="show every measure, not only those over")
    parser.add_argument("--selftest", action="store_true", help="plant the faults and check each fires")
    args = parser.parse_args()
    try:
        if args.selftest:
            sys.exit(0 if selftest(args.pointing) else 1)
        if not args.workspace:
            raise CouldNotRun("no --workspace given")
        over, measures = check(args.pointing, args.workspace)
    except CouldNotRun as e:
        print(f"could not run: {e}")
        sys.exit(2)
    except Exception as e:  # never a pass
        print(f"could not run: unexpected {type(e).__name__}: {e}")
        sys.exit(2)
    shown = measures + [o for o in over if o not in measures] if args.list else over
    for piece, text in shown:
        print(f"{'over' if (piece, text) in over else 'ok':5} {piece} · {text}")
    print(f"{len(over)} over budget." if over else "Every entry file is within its budget.")
    sys.exit(1 if over else 0)


if __name__ == "__main__":
    main()
