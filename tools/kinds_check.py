#!/usr/bin/env python3
"""Give every file its kind, from KINDS.md, and fail on a file with no kind or two.

    python3 kinds_check.py KINDS.md --nexus NEXUS_DIR [--aevifex AEVIFEX_DIR] [--list]
    python3 kinds_check.py KINDS.md --paths nexus=FILE [--paths aevifex=FILE] [--list]

The first form reads each repository's tracked files with `git ls-files`; the second
reads repository-relative paths, one per line, from a file (for a mock, or for today's
paths translated to the house's).

Which files: every markdown file, and in Aevifex the audit's cases (`audit/cases/`).
Code, configuration, data, sources and attachments are outside the kinds.

How a file gets its kind, as KINDS.md says, in three tables read in order:
  1. "Where the place decides first": the archive, a project's finished plans, the templates and
     the inbox's drafts;
  2. "By name, anywhere": a file's name, or the name of a folder it sits in;
  3. "By place, for any other name": the deepest place that holds it.
Within one table, two different kinds for the same file is an error, and so is a file
that no table covers. The tables are parsed from KINDS.md itself, so the rule has one
source: change the table, and the check changes with it.

Exit status: 0 when every file has exactly one kind, 1 otherwise, 2 when it could not run
(no KINDS.md, no rule parsed from it, git failing, or no files), which is NOT a pass.
`--selftest` plants each fault and checks that it fires (R9: the tools' own rules).
Why it exists: the rebuild's step 2.4, B3 (NEXUS/90_Office/blueprint/debate-b3.md).
It is the kinds' part of the lint of step 4.7.
"""
import argparse
import fnmatch
import re
import subprocess
import sys
from collections import Counter, defaultdict

TABLES = {
    "Where the place decides first": "first",
    "By name, anywhere": "name",
    "By place, for any other name": "place",
}
KINDS = ("Pointer", "Plan", "Record", "Queue", "Standing", "Generated")
REPOS = ("NEXUS", "Aevifex")


def parse_kinds(path):
    """Return {table: [(kind, repo or None, pattern)]} from KINDS.md's three tables."""
    rules = {t: [] for t in TABLES.values()}
    table = None
    for line in open(path, encoding="utf-8"):
        heading = re.match(r"^#{2,4}\s+(.*?)\s*$", line)
        if heading:
            table = TABLES.get(heading.group(1))
            continue
        if table is None or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or cells[0] not in KINDS:
            continue  # the header row, the separator, or prose
        kind, text = cells[0], cells[1]
        repo = None
        # A repository's name applies to the backticked patterns that follow it.
        for word, pattern in re.findall(r"(NEXUS|Aevifex)|`([^`]+)`", text):
            if word:
                repo = word
            elif table == "name":
                rules[table].append((kind, None, pattern))
            else:
                rules[table].append((kind, repo or "NEXUS", pattern))
    for t, r in rules.items():
        if not r:
            raise ValueError(f"no rules found in KINDS.md for the table '{t}'")
    return rules


def match_name(pattern, parts):
    """A folder name (ending in /) matches any folder on the path; else the basename."""
    if pattern.endswith("/"):
        return any(fnmatch.fnmatchcase(p, pattern[:-1]) for p in parts[:-1])
    return fnmatch.fnmatchcase(parts[-1], pattern)


def match_place(pattern, parts):
    """Return the place's depth if it holds the file, else 0.

    `a/b/` holds everything below a/b; `a/*.md` holds only files directly in a; `**` stands
    for any number of folders, none included, as in `a/**/plans/`."""
    folder = pattern.endswith("/")
    pp = pattern.rstrip("/").split("/")
    if "**" in pp:
        i = pp.index("**")
        for k in range(len(parts)):
            depth = match_place("/".join(pp[:i] + ["*"] * k + pp[i + 1:]) + ("/" if folder else ""), parts)
            if depth:
                return depth
        return 0
    if folder:
        if len(parts) <= len(pp):
            return 0
    elif len(parts) != len(pp):
        return 0
    for p, q in zip(pp, parts):
        if not fnmatch.fnmatchcase(q, p):
            return 0
    return len(pp)


def kind_of(repo, path, rules):
    """Return (kind, None) or (None, reason)."""
    parts = path.split("/")
    # 1. The archive and the templates.
    first = [(match_place(p, parts), k) for k, r, p in rules["first"] if r == repo]
    first = [(d, k) for d, k in first if d]
    if first:
        return pick(first, "where the place decides first")
    # 2. The name.
    names = {k for k, _, p in rules["name"] if match_name(p, parts)}
    if len(names) == 1:
        return names.pop(), None
    if len(names) > 1:
        return None, "two kinds by name: " + ", ".join(sorted(names))
    # 3. The deepest place.
    places = [(match_place(p, parts), k) for k, r, p in rules["place"] if r == repo]
    places = [(d, k) for d, k in places if d]
    if places:
        return pick(places, "by place")
    return None, "no kind"


def pick(matches, table):
    deepest = max(d for d, _ in matches)
    kinds = {k for d, k in matches if d == deepest}
    if len(kinds) == 1:
        return kinds.pop(), None
    return None, f"two kinds {table}: " + ", ".join(sorted(kinds))


def in_scope(repo, path):
    return path.endswith(".md") or (repo == "Aevifex" and path.startswith("audit/cases/"))


def tracked(directory):
    out = subprocess.run(["git", "-C", directory, "ls-files"], capture_output=True,
                         text=True, check=True).stdout
    return out.splitlines()


SELFTEST_KINDS = """### Where the place decides first

| Kind | Places |
|---|---|
| Record | NEXUS `09_Archive/` |

### By name, anywhere

| Kind | Names |
|---|---|
| Record | `DECISIONS.md` · `sessions/` |
| Standing | `README.md` · `sessions/` |
| Pointer | `now.md` |

### By place, for any other name

| Kind | Places |
|---|---|
| Standing | NEXUS `notes/` |
"""


def selftest():
    """Plant each fault, and a control, in --paths lists; and the ways it cannot run."""
    import tempfile
    failures, ran = [], 0   # every case run, so that the total is counted
    with tempfile.TemporaryDirectory() as tmp:
        kinds = tmp + "/KINDS.md"
        with open(kinds, "w", encoding="utf-8") as f:
            f.write(SELFTEST_KINDS)

        def run(paths, kinds_file=kinds):
            listing = tmp + "/paths.txt"
            with open(listing, "w", encoding="utf-8") as f:
                f.write("\n".join(paths) + "\n")
            p = subprocess.run([sys.executable, __file__, kinds_file, "--paths", "nexus=" + listing],
                               capture_output=True, text=True)
            return p.returncode, p.stdout

        for label, paths, want, word in (
                ("each file one kind", ["DECISIONS.md", "notes/a.md", "09_Archive/x/now.md"], 0, ""),
                ("a file no table covers", ["DECISIONS.md", "elsewhere/x.md"], 1, "no kind"),
                ("two kinds by name", ["x/sessions/README.md"], 1, "two kinds by name")):
            code, out = run(paths)
            ran += 1
            if code != want or word not in out:
                failures.append("%s: expected %d %r, got %d: %s" % (label, want, word, code, out[:200]))
        code, out = run(["notes/a.md"], kinds_file=tmp + "/missing.md")
        ran += 1
        if code != 2:
            failures.append("a missing KINDS.md: expected 2, got %d" % code)
        with open(tmp + "/empty.md", "w") as f:
            f.write("# nothing\n")
        code, out = run(["notes/a.md"], kinds_file=tmp + "/empty.md")
        ran += 1
        if code != 2:
            failures.append("a KINDS.md with no rules: expected 2, got %d" % code)
    print("kinds check selftest: %d passed, %d failed" % (ran - len(failures), len(failures)))
    for f in failures:
        print("  FAIL " + f)
    return 1 if failures else 0


def main():
    try:
        return run_main()
    except (OSError, subprocess.CalledProcessError, ValueError) as e:
        print(f"could not run: {e}")
        return 2


def run_main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("kinds", nargs="?", help="the KINDS.md to read the rules from")
    ap.add_argument("--selftest", action="store_true", help="plant each fault and check it fires")
    ap.add_argument("--nexus", help="the vault's folder")
    ap.add_argument("--aevifex", help="Aevifex's folder")
    ap.add_argument("--paths", action="append", default=[],
                    help="REPO=FILE: repository-relative paths, one per line")
    ap.add_argument("--list", action="store_true", help="print every file with its kind")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if not args.kinds:
        ap.error("KINDS.md is required")
    rules = parse_kinds(args.kinds)
    if not any(rules.values()):
        print(f"could not run: no rule parsed from {args.kinds}")
        return 2
    files = []
    for repo, directory in (("NEXUS", args.nexus), ("Aevifex", args.aevifex)):
        if directory:
            files += [(repo, p) for p in tracked(directory)]
    for spec in args.paths:
        repo, _, name = spec.partition("=")
        repo = {"nexus": "NEXUS", "aevifex": "Aevifex"}.get(repo.lower(), repo)
        if repo not in REPOS:
            print(f"could not run: --paths: unknown repository '{repo}'")
            return 2
        files += [(repo, p) for p in open(name, encoding="utf-8").read().splitlines() if p]
    if not files:
        print("could not run: no files: give --nexus, --aevifex or --paths")
        return 2

    counts, faults = Counter(), defaultdict(list)
    for repo, path in files:
        if not in_scope(repo, path):
            continue
        kind, reason = kind_of(repo, path, rules)
        if kind:
            counts[(repo, kind)] += 1
            if args.list:
                print(f"{kind:9s} {repo}:{path}")
        else:
            faults[reason].append(f"{repo}:{path}")

    for repo in REPOS:
        row = [f"{k} {counts[(repo, k)]}" for k in KINDS if counts[(repo, k)]]
        if row:
            print(f"{repo}: " + " · ".join(row))
    for reason, paths in sorted(faults.items()):
        print(f"\n{reason} ({len(paths)}):")
        for p in sorted(paths):
            print(f"  {p}")
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
