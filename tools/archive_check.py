#!/usr/bin/env python3
"""Report a file of the archive that no line of its index names, and a line whose box is missing
(KINDS.md, "Boxed is a state": the index is the archive's door, kept true, and the boxes are
records; the line's form is the index's head).

    python3 tools/archive_check.py --nexus NEXUS_DIR [--aevifex AEVIFEX_DIR] [--archive REL] [--index FILE]
    python3 tools/archive_check.py --paths FILE --index FILE [--archive REL] [--aevifex AEVIFEX_DIR]
    python3 tools/archive_check.py --selftest

The archive is `00-09_System/09_Archive` unless --archive names another folder of the vault
(`91_ARCHIVE` before the move). Its files are the ones git has there, tracked or new but not
ignored (`git ls-files --cached --others --exclude-standard`), or the vault-relative paths
listed one per line in --paths (a mock, or a listing). Its index is `INDEX.md` at the archive's
root unless --index names a file.

A line of the index is a box: it opens with its date, `- YYYY-MM-DD · `, its fields apart by
` · `. Its second field names the box's old path in backticks: `NEXUS/...` for a box of the
vault, `Aevifex/...` for one that left Aevifex. Its last field is its return: a date once the
box came back, «—» until then. A box of the vault is named by its place in the archive, written
whole in backticks, alone or inside the command that brings it back: a backticked span that
starts with the archive's folder is one place, spaces and all, and in a command any argument
that does (a `rev:` before it is read past). A place names a file, or a folder and everything
under it. A box of Aevifex sits at a tag of its history, `pre-move` or `pre-house`, which the
line names; with --aevifex, each of its old paths is looked for at that tag. A thing that lay at
the workspace's root outside both repositories is named `Aevifex/...` too, and sits in the archive
under `Aevifex/`, keeping its old place: that place is looked for as a box of the vault's, and no
tag is asked of it (R12).

It reports:
  - a file of the archive that no line names (the index itself aside);
  - a line whose box is missing: a place with nothing there; a box of the vault named by no
    place; with --aevifex, an old path of Aevifex absent at the line's tag, or a line that names
    no tag. A box that came back is not looked for.
A place or a file through a folder the house keeps shut (the catalogue's never-list, read from
`catalogue.py` beside it: the finance project, the security folder, a Config folder) is never
looked for, and is only counted: those boxes stay out of git. Names are compared in Unicode's
composed form.

A report, never a block: it runs in the vault's hook at every commit. Exit 0 clean · 1
something reported · 2 could not run (no index, no list, git failing, no file under the
archive, no `catalogue.py`, anything unforeseen), which is NOT a pass. --selftest plants each
fault and a control, and checks the exit status and the output of real runs.

Why it exists: the rebuild's step 3.11, R11 (2026-10-03,
NEXUS/00-09_System/02_Office/blueprint/debate-r11.md): every box findable from the index.
"""
import argparse
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import PurePosixPath

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ARCHIVE = "00-09_System/09_Archive"
LINE = re.compile(r"^- (\d{4}-\d{2}-\d{2}) · ")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}\b")
TICKS = re.compile(r"`([^`\n]+)`")
TAG = re.compile(r"^(pre-[a-z]+)(?::(.*))?$")
TRIM = ",;()[]{}\"'"


class Unrunnable(Exception):
    """The check could not run: never a pass."""


def nfc(s):
    return unicodedata.normalize("NFC", s)


def never_list():
    """The catalogue's never-list, one source for what the house keeps shut."""
    try:
        import catalogue  # noqa: E402  (beside this script)
        catalogue.never, catalogue.private_folder  # noqa: B018  (both are used)
    except Exception as e:  # its absence is a reason not to run, never a pass
        raise Unrunnable(f"no usable catalogue.py beside this script, whose never-list it reads ({e})")
    return catalogue


def shut(rel, cat, folder):
    """True for a path the house keeps shut: a file by the catalogue's own test, and a folder
    also by its own name."""
    p = PurePosixPath(rel.rstrip("/"))
    if cat.never(str(p), True):
        return True
    return folder and any(cat.private_folder(x, True) for x in p.parts)


def spans(line):
    return [nfc(s.strip()) for s in TICKS.findall(line)]


def places_in(line, archive):
    """[(place, written as a folder)] for every place of the archive the line names."""
    out = []

    def add(w):
        folder = w.endswith("/")
        w = w.strip(TRIM).rstrip("/")
        if ":" in w and not w.startswith(archive):
            w = w.split(":", 1)[1]  # a `rev:` before a path
        if w.startswith(archive + "/") and w not in [p for p, _ in out]:
            out.append((w, folder))

    for s in spans(line):
        if s.startswith(archive + "/") or (":" in s.split()[0] and s.split(":", 1)[1].startswith(archive + "/")):
            add(s)  # a place written alone is taken whole, spaces and all
            continue
        try:
            ws = shlex.split(s)
        except ValueError:
            ws = s.split()
        for w in ws:
            add(w)
    return out


def old_paths(field):
    """The old paths the line's second field names, in backticks: (repository, path)."""
    out = []
    for s in spans(field):
        for repo in ("NEXUS", "Aevifex"):
            if s.startswith(repo + "/"):
                out.append((repo, s[len(repo) + 1:].rstrip("/")))
    return out


def tags_in(line):
    tags = []
    for s in spans(line):
        try:
            ws = shlex.split(s)
        except ValueError:
            ws = s.split()
        for w in ws:
            m = TAG.match(w.strip(TRIM))
            if m and m.group(1) not in tags:
                tags.append(m.group(1))
    return tags


def parse(index_text, archive):
    """[(line number, date, fields, places, came back, old paths, tags)] for each dated line."""
    boxes = []
    for n, raw in enumerate(nfc(index_text).splitlines(), 1):
        m = LINE.match(raw)
        if not m:
            continue
        fields = raw.split(" · ")
        back = len(fields) >= 3 and bool(DATE.match(fields[-1].strip()))
        boxes.append((n, m.group(1), fields, places_in(raw, archive), back,
                      old_paths(fields[1] if len(fields) > 1 else ""), tags_in(raw)))
    return boxes


def at_tag(aevifex, tag, path):
    p = subprocess.run(["git", "-C", aevifex, "cat-file", "-e", f"{tag}:{path}"],
                       capture_output=True, timeout=60)
    return p.returncode == 0


def check(files, index_text, archive, cat, aevifex=None):
    """Return (boxes, files under the archive but the index, reports, shut, Aevifex lines unchecked)."""
    archive = archive.strip("/")
    index_rel = archive + "/INDEX.md"
    under = sorted({nfc(f) for f in files if nfc(f).startswith(archive + "/")})
    if not under:
        raise Unrunnable(f"no file under {archive}/")
    present = set(under)
    folders = set()
    for f in under:
        q = PurePosixPath(f).parent
        while len(q.parts) > 1:
            folders.add(str(q))
            q = q.parent
    boxes = parse(index_text, archive)
    reports, named, closed, unchecked = [], [], 0, 0
    for n, date, fields, places, back, olds, tags in boxes:
        seen = []
        for p, written_folder in places:
            folder = written_folder or p in folders or (p not in present and "." not in PurePosixPath(p).name)
            if shut(p, cat, folder):
                closed += 1
            else:
                seen.append(p)
        named += seen
        if back:
            continue
        vault = [p for r, p in olds if r == "NEXUS"]
        # a thing from the workspace's root sits in the archive under `Aevifex/`, keeping its old
        # place, and its place is looked for above; every other old path of Aevifex is at a tag.
        # The folder `Aevifex/` itself is no thing's place: naming it frees no line from its tag.
        root = f"{archive}/Aevifex"
        aev = [p for r, p in olds if r == "Aevifex"
               and not any(q != root and (f"{root}/{p}" == q or f"{root}/{p}".startswith(q + "/"))
                           for q, _ in places)]
        if vault and not places:
            reports.append(f"line {n} ({date}): its box is missing: it names NEXUS/{vault[0]} and no place in {archive}/")
        for p in seen:
            if p not in present and p not in folders:
                reports.append(f"line {n} ({date}): its box is missing: nothing at {p}")
        if aev:
            if not aevifex:
                unchecked += 1
            elif not tags:
                reports.append(f"line {n} ({date}): its box is missing: it names Aevifex/{aev[0]} and no tag")
            else:
                for p in aev:
                    if not at_tag(aevifex, tags[0], p):
                        reports.append(f"line {n} ({date}): its box is missing: Aevifex/{p} is not at {tags[0]}")
        if not olds and not places:
            reports.append(f"line {n} ({date}): its box is missing: it names no old path and no place")
    files_counted = [f for f in under if f != index_rel]
    for f in files_counted:
        if shut(f, cat, False):
            continue
        if not any(f == p or f.startswith(p + "/") for p in named):
            reports.append(f"{f}: a file of the archive that no line names")
    return boxes, files_counted, reports, closed, unchecked


def listed(nexus, archive):
    """The vault-relative paths git has under the archive, tracked or new but not ignored."""
    try:
        p = subprocess.run(["git", "-C", nexus, "ls-files", "-z", "--cached", "--others",
                            "--exclude-standard", "--", archive],
                           capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        raise Unrunnable(f"git failed: {e}")
    if p.returncode != 0:
        raise Unrunnable("git failed: " + (p.stderr or b"").decode("utf-8", "replace").strip())
    return [x for x in p.stdout.decode("utf-8", "replace").split("\0") if x]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Report a file of the archive that no line of its "
                                             "index names, and a line whose box is missing.")
    ap.add_argument("--nexus", help="the vault's folder; its files come from git")
    ap.add_argument("--paths", help="a file of vault-relative paths, one per line, instead of git")
    ap.add_argument("--archive", default=ARCHIVE, help=f"the archive's folder in the vault ({ARCHIVE})")
    ap.add_argument("--index", help="the index's file (the archive's INDEX.md)")
    ap.add_argument("--aevifex", help="Aevifex's folder, to look for its boxes at their tags")
    ap.add_argument("--selftest", action="store_true", help="plant the faults and check each fires")
    a = ap.parse_args(argv)
    try:
        if a.selftest:
            return selftest()
        archive = a.archive.strip("/")
        cat = never_list()
        if a.paths:
            with open(a.paths, encoding="utf-8") as f:
                files = [x.strip() for x in f if x.strip()]
        elif a.nexus:
            files = listed(a.nexus, archive)
        else:
            raise Unrunnable("give --nexus, or --paths with --index")
        index = a.index or (os.path.join(a.nexus, archive, "INDEX.md") if a.nexus else None)
        if not index or not os.path.isfile(index):
            raise Unrunnable(f"no index at {index}")
        if a.aevifex and not os.path.isdir(a.aevifex):
            raise Unrunnable(f"no Aevifex at {a.aevifex}")
        with open(index, encoding="utf-8") as f:
            text = f.read()
        boxes, counted, reports, closed, unchecked = check(files, text, archive, cat, a.aevifex)
        tail = f"; {unchecked} lines of Aevifex not looked for (no --aevifex)" if unchecked else ""
        print(f"archive check: {len(counted)} files under {archive}/ besides its index, {len(boxes)} lines; "
              f"{len(reports)} reported; {closed} places shut, not looked for{tail}")
        for r in reports:
            print(f"  ! {r}")
        sys.stdout.flush()
    except Unrunnable as e:
        print(f"could not run: {e}")
        return 2
    except BrokenPipeError:  # a reader that stopped early: the report was not read whole
        return 2
    except Exception as e:  # anything unforeseen is never a pass
        print(f"could not run: {type(e).__name__}: {e}")
        return 2
    return 1 if reports else 0


# ---------------------------------------------------------------- the planted faults

def selftest():
    """Plant each fault and a control, in --paths lists and in git repositories, and run the script."""
    never_list()  # without the never-list the plants mean nothing: could not run
    me = os.path.abspath(__file__)
    A = "00-09_System/09_Archive"
    failures, cases = [], []
    head = "# The archive's index\n\nThe head may cite `00-09_System/09_Archive/x.md` freely.\n\n"
    good = [
        "- 2026-09-26 · `NEXUS/99_SYSTEM/old.md`, a register · replaced by the office · "
        f"`{A}/99_SYSTEM/old.md`: `git mv {A}/99_SYSTEM/old.md 00-09_System/02_Office/old.md` · none · —",
        "- 2026-09-27 · `NEXUS/99_SYSTEM/logs/`, the old logs · replaced by the skills · "
        f"`git mv {A}/99_SYSTEM/logs/ 00-09_System/02_Office/logs`, · none · —",
        "- 2026-09-28 · `NEXUS/93_Notebook/Old Audit 5.5/`, an audit · a log of the audit · "
        f"`{A}/93_Notebook/Old Audit 5.5/`, back with `git mv \"{A}/93_Notebook/Old Audit 5.5\" 05_AI/` · none · —",
        "- 2026-09-25 · `Aevifex/OLD.md`, a desk · replaced by the new desk, see `NEXUS/00-09_System/03_Templates/KINDS.md` · "
        "at `pre-move`: `git -C .. show pre-move:OLD.md` · `grep -rln OLD.md NEXUS/` found only records · —",
        f"- 2026-10-05 · `NEXUS/98_X/Finance/`, a project kept shut · waiting for his word · `{A}/Finance/` · none · —",
    ]
    files = [f"{A}/INDEX.md", f"{A}/99_SYSTEM/old.md", f"{A}/99_SYSTEM/logs/a.md",
             f"{A}/99_SYSTEM/logs/deep/b.json", f"{A}/93_Notebook/Old Audit 5.5/README.md"]

    def run(name, lines, paths, want_code, want=(), unwanted=(), archive=A, extra=(), index_text=None):
        cases.append(name)
        with tempfile.TemporaryDirectory() as tmp:
            idx, lst = os.path.join(tmp, "INDEX.md"), os.path.join(tmp, "paths.txt")
            with open(idx, "w", encoding="utf-8") as f:
                f.write(index_text if index_text is not None else head + "\n".join(lines) + "\n")
            with open(lst, "w", encoding="utf-8") as f:
                f.write("\n".join(paths) + "\n")
            p = subprocess.run([sys.executable, me, "--paths", lst, "--index", idx, "--archive", archive] + list(extra),
                               capture_output=True, text=True, timeout=60)
            out = p.stdout + p.stderr
            if p.returncode != want_code:
                failures.append(f"{name}: exit {p.returncode}, expected {want_code}\n{out}")
            for w in want:
                if w not in out:
                    failures.append(f"{name}: no «{w}» in\n{out}")
            for u in unwanted:
                if u in out:
                    failures.append(f"{name}: «{u}» should not be in\n{out}")

    run("control: a file, a folder, a folder with a space, an Aevifex line naming a vault path elsewhere, a shut place, the index aside",
        good, files, 0, want=["0 reported", "1 places shut", "4 files under", "1 lines of Aevifex not looked for"],
        unwanted=["Finance", "INDEX.md: a file", "it names NEXUS/00-09_System"])
    run("a file no line names", good, files + [f"{A}/99_SYSTEM/stray.md"], 1,
        want=[f"{A}/99_SYSTEM/stray.md: a file of the archive that no line names"])
    run("a name that only starts like a named file is not named by it", good,
        files + [f"{A}/99_SYSTEM/old.md.bak", f"{A}/99_SYSTEM/logs-older/c.md", f"{A}/93_Notebook/Old Audit 5.5-b/x.md"], 1,
        want=["old.md.bak: a file of the archive", "logs-older/c.md: a file of the archive", "Old Audit 5.5-b/x.md: a file"])
    run("a line whose box is missing, a file and a folder", good + [
        f"- 2026-09-28 · `NEXUS/90_Office/gone.md`, a plan · replaced by the blueprint · `{A}/90_Office/gone.md` · none · —",
        f"- 2026-09-28 · `NEXUS/90_Office/gone-folder/`, papers · replaced by the blueprint · `{A}/90_Office/gone-folder/` · none · —"],
        files, 1, want=[f"nothing at {A}/90_Office/gone.md", f"nothing at {A}/90_Office/gone-folder"])
    run("a place with a space, quoted in a command only", [l for l in good if "Old Audit" not in l] + [
        "- 2026-09-28 · `NEXUS/93_Notebook/Old Audit 5.5/`, an audit · a log · "
        f"back with `git mv '{A}/93_Notebook/Old Audit 5.5' 05_AI/` · none · —"], files, 0, want=["0 reported"])
    run("a place read past a rev", [l for l in good if "old.md`," not in l] + [
        "- 2026-09-26 · `NEXUS/99_SYSTEM/old.md`, a register · replaced · "
        f"`git show HEAD:{A}/99_SYSTEM/old.md` · none · —"], files, 0, want=["0 reported"])
    run("a line of the vault that names no place", good + [
        "- 2026-09-28 · `NEXUS/90_Office/lost.md`, a plan · replaced · `git mv lost.md back.md` · none · —"],
        files, 1, want=["it names NEXUS/90_Office/lost.md and no place"])
    run("a box that came back is not looked for", good + [
        f"- 2026-09-28 · `NEXUS/90_Office/back.md`, a plan · waiting for a need · `{A}/90_Office/back.md` · none · "
        "2026-10-02, the need came: adapted to the office"], files, 0, want=["0 reported"])
    run("a line missing its return field, or with a note there, is still looked for", good + [
        f"- 2026-09-28 · `NEXUS/90_Office/five.md`, a plan · replaced · `{A}/90_Office/five.md` · `grep` found only records",
        f"- 2026-09-28 · `NEXUS/90_Office/note.md`, a plan · replaced · `{A}/90_Office/note.md` · none · — (not yet)"],
        files, 1, want=[f"nothing at {A}/90_Office/five.md", f"nothing at {A}/90_Office/note.md"])
    run("a shut name is never reported, a near name is", good, files + [
        f"{A}/Finance/ledger.md", f"{A}/99_SYSTEM/plans/refinance-the-lab.md"], 1,
        want=["refinance-the-lab.md: a file of the archive"], unwanted=["ledger"])
    run("names in another Unicode form", [l.replace("old.md", "óld.md") for l in good],
        [f.replace("old.md", "óld.md") for f in files], 0, want=["0 reported"])
    run("before the move, the old folder", [l.replace(A, "91_ARCHIVE") for l in good],
        [f.replace(A, "91_ARCHIVE") for f in files], 0, archive="91_ARCHIVE", want=["0 reported"])
    run("the old index's shorthand names one file of two", [
        "- 2026-09-27 · `NEXUS/99_SYSTEM/C.md` and `NEXUS/99_SYSTEM/P.md` · room 2 · "
        "`git mv 91_ARCHIVE/99_SYSTEM/C.md 99_SYSTEM/C.md`, and the same for `P.md` · —"],
        ["91_ARCHIVE/INDEX.md", "91_ARCHIVE/99_SYSTEM/C.md", "91_ARCHIVE/99_SYSTEM/P.md"], 1,
        archive="91_ARCHIVE", want=["91_ARCHIVE/99_SYSTEM/P.md: a file of the archive that no line names"],
        unwanted=["C.md: a file"])
    root_line = (f"- 2026-10-05 · `Aevifex/apuntes.py`, his first notes, from the workspace's root · a log of his first "
                 f"programming notes · `{A}/Aevifex/apuntes.py`, back with `cp {A}/Aevifex/apuntes.py ../` · none · —")
    root_file = f"{A}/Aevifex/apuntes.py"
    run("a thing from the workspace's root, boxed under Aevifex/ in the archive, needs no tag", good + [root_line],
        files + [root_file], 0, want=["0 reported", "1 lines of Aevifex not looked for"])
    run("a thing from the workspace's root whose place is empty", good + [root_line], files, 1,
        want=[f"nothing at {A}/Aevifex/apuntes.py"])
    run("could not run: no file under the archive", good, ["elsewhere/x.md"], 2, want=["could not run"])
    with tempfile.TemporaryDirectory() as tmp:
        cases.extend(["could not run: a list but no index", "could not run: not a git vault",
                      "could not run: no catalogue.py", "could not run: no Aevifex"])
        lst = os.path.join(tmp, "paths.txt")
        open(lst, "w").write("\n".join(files) + "\n")
        p = subprocess.run([sys.executable, me, "--paths", lst, "--index", os.path.join(tmp, "INDEX.md")],
                           capture_output=True, text=True, timeout=60)
        if p.returncode != 2 or "could not run" not in p.stdout:
            failures.append(f"could not run: a list but no index: exit {p.returncode}\n{p.stdout}")
        p = subprocess.run([sys.executable, me, "--nexus", tmp], capture_output=True, text=True, timeout=60)
        if p.returncode != 2 or "could not run" not in p.stdout:
            failures.append(f"could not run: not a git vault: exit {p.returncode}\n{p.stdout}")
        alone = os.path.join(tmp, "alone")
        os.makedirs(alone)
        shutil.copy(me, alone)
        idx = os.path.join(tmp, "INDEX.md")
        open(idx, "w").write(head + "\n".join(good) + "\n")
        p = subprocess.run([sys.executable, os.path.join(alone, os.path.basename(me)), "--paths", lst, "--index", idx],
                           capture_output=True, text=True, timeout=60)
        if p.returncode != 2 or "could not run" not in p.stdout:
            failures.append(f"could not run: no catalogue.py: exit {p.returncode}\n{p.stdout}")
        p = subprocess.run([sys.executable, me, "--paths", lst, "--index", idx, "--aevifex", os.path.join(tmp, "none")],
                           capture_output=True, text=True, timeout=60)
        if p.returncode != 2 or "could not run" not in p.stdout:
            failures.append(f"could not run: no Aevifex: exit {p.returncode}\n{p.stdout}")
    # Aevifex's boxes at their tags, in a real repository.
    with tempfile.TemporaryDirectory() as aev:
        g = lambda *args: subprocess.run(["git", "-C", aev] + list(args), capture_output=True, timeout=60)  # noqa: E731
        if g("init", "-q").returncode != 0:
            failures.append("could not plant: git init failed")
        else:
            g("config", "user.email", "t@example.invalid"); g("config", "user.name", "t")
            g("config", "commit.gpgsign", "false"); g("config", "tag.gpgsign", "false")
            open(os.path.join(aev, "OLD.md"), "w").write("the old desk\n")
            g("add", "-A"); g("commit", "-qm", "old"); g("tag", "pre-move")
            run("an Aevifex box at its tag", good, files, 0, extra=["--aevifex", aev], want=["0 reported"],
                unwanted=["not looked for (no --aevifex)"])
            run("a thing from the workspace's root, in the archive, is not looked for at a tag", good + [root_line],
                files + [root_file], 0, extra=["--aevifex", aev], want=["0 reported"],
                unwanted=["apuntes.py and no tag", "apuntes.py is not at"])
            run("a place that only looks like a root thing's frees nothing from its tag", good + [
                f"- 2026-10-05 · `Aevifex/GONE.md`, a page · replaced · `{A}/Aevifex/`, and `git -C .. show pre-move:GONE.md` · none · —",
                f"- 2026-10-05 · `Aevifex/notes.txt`, a list · replaced · `{A}/elsewhere/notes.txt` · none · —",
                f"- 2026-10-05 · `Aevifex/apuntes.py`, his first notes · a log · `{A}/Aevifex/apu/` · none · —"],
                files + [f"{A}/Aevifex/x.md", f"{A}/elsewhere/notes.txt", f"{A}/Aevifex/apu/y.md"], 1, extra=["--aevifex", aev],
                want=["Aevifex/GONE.md is not at pre-move", "it names Aevifex/notes.txt and no tag",
                      "it names Aevifex/apuntes.py and no tag"])
            run("an Aevifex box absent at its tag, and a line with no tag", good + [
                "- 2026-09-25 · `Aevifex/GONE.md`, a page · replaced · `git -C .. show pre-move:GONE.md` · none · —",
                "- 2026-09-25 · `Aevifex/UNTAGGED.md`, a page · replaced · in its history · none · —",
                f"- 2026-09-25 · `NEXUS/99_SYSTEM/old.md` and `Aevifex/MIXED.md`, a pair · replaced · `{A}/99_SYSTEM/old.md`, "
                "and `git -C .. show pre-move:MIXED.md` · none · —"],
                files, 1, extra=["--aevifex", aev],
                want=["Aevifex/GONE.md is not at pre-move", "it names Aevifex/UNTAGGED.md and no tag",
                      "Aevifex/MIXED.md is not at pre-move"])
    # A real vault: git's files, a new file not yet added, and an ignored one.
    with tempfile.TemporaryDirectory() as tmp:
        cases.extend(["a git vault, every box named", "a git vault: a new file, an ignored one"])
        g = lambda *args: subprocess.run(["git", "-C", tmp] + list(args), capture_output=True, timeout=60)  # noqa: E731
        if g("init", "-q").returncode != 0:
            failures.append("could not plant: git init failed")
        else:
            for f in files[1:]:
                os.makedirs(os.path.join(tmp, os.path.dirname(f)), exist_ok=True)
                open(os.path.join(tmp, f), "w").write("a box\n")
            with open(os.path.join(tmp, A, "INDEX.md"), "w", encoding="utf-8") as f:
                f.write(head + "\n".join(good) + "\n")
            open(os.path.join(tmp, ".gitignore"), "w").write("*.tmp\n")
            g("add", "-A")
            p = subprocess.run([sys.executable, me, "--nexus", tmp], capture_output=True, text=True, timeout=60)
            if p.returncode != 0:
                failures.append(f"a git vault, every box named: exit {p.returncode}\n{p.stdout}")
            open(os.path.join(tmp, A, "new.md"), "w").write("not yet added\n")
            open(os.path.join(tmp, A, "scratch.tmp"), "w").write("ignored\n")
            p = subprocess.run([sys.executable, me, "--nexus", tmp], capture_output=True, text=True, timeout=60)
            if p.returncode != 1 or f"{A}/new.md: a file" not in p.stdout or "scratch.tmp" in p.stdout:
                failures.append(f"a git vault: a new file reported, an ignored one not: exit {p.returncode}\n{p.stdout}")
    if failures:
        print("archive_check selftest: FAILED")
        for f in failures:
            print("  - " + f)
        return 1
    print(f"archive_check selftest: {len(cases)}/{len(cases)} · unnamed files, near names, missing boxes of "
          "every kind, spaces, revs, Unicode forms, a return field missing, Aevifex's tags, the workspace's "
          "root, shut names, could not run five ways, and git's new and ignored files; the controls stay silent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
