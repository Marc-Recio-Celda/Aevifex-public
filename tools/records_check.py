#!/usr/bin/env python3
"""Report a record whose committed lines were changed or removed (KINDS.md: a record is never
edited; new entries go at the end, or the file is written once).

    python3 tools/records_check.py KINDS.md --repo PATH --name NEXUS|Aevifex [--staged]
    python3 tools/records_check.py --selftest

For each file that KINDS.md's tables make a Record and that the commit changes (with
--staged; without it, the working tree against the last commit), the committed text must
still be the file's beginning: the change only adds at its end. A record moved whole, such
as a finished plan's papers into its project's `plans/` or a box into the archive, keeps
its text and passes; a record deleted is reported. It reads the kinds with `kinds_check.py`,
beside it, so the rule has one source.

A report, never a block: it runs in the hook at every commit that reports (R9), and in the
lint. Exit 0 clean · 1 a record lost or changed a committed line · 2 could not run, which
is NOT a pass. Why it exists: R9 (2026-10-02), `KINDS.md`'s check for the record kind.
"""
import argparse
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kinds_check  # noqa: E402


def git(repo, *args):
    p = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, timeout=30)
    if p.returncode != 0:
        raise RuntimeError((p.stderr or b"").decode("utf-8", "replace").strip() or "git failed")
    return p.stdout.decode("utf-8", "replace")


def changes(repo, staged):
    """[(status, old path, new path)] for modified, deleted and renamed files."""
    args = ["diff", "--name-status", "-z", "-M", "--diff-filter=MDR"]
    out = git(repo, *(args + ["--cached"] if staged else args + ["HEAD"]))
    items, fields, k = [], out.split("\0"), 0
    while k < len(fields) and fields[k]:
        status = fields[k]
        if status.startswith("R"):
            items.append(("R", fields[k + 1], fields[k + 2]))
            k += 3
        else:
            items.append((status[0], fields[k + 1], fields[k + 1]))
            k += 2
    return items


def only_adds(old, new):
    if new.rstrip("\n") == old.rstrip("\n"):
        return True
    base = old if old.endswith("\n") or not old else old + "\n"
    return new.startswith(base)


def check(kinds, repo, name, staged):
    try:
        rules = kinds_check.parse_kinds(kinds)
        found = []
        for status, old_path, new_path in changes(repo, staged):
            kind, _ = kinds_check.kind_of(name, old_path, rules)
            if kind != "Record" or not kinds_check.in_scope(name, old_path):
                continue
            if status == "D":
                found.append((old_path, "deleted"))
                continue
            old = git(repo, "show", "HEAD:" + old_path)
            new = git(repo, "show", ":" + new_path) if staged else open(
                os.path.join(repo, new_path), encoding="utf-8", errors="replace").read()
            if not only_adds(old, new):
                found.append((new_path, "a committed line changed or removed"
                              + (" (moved from %s)" % old_path if old_path != new_path else "")))
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as e:
        return ["  records check: could not run (%s). Not a pass." % e], 2
    if not found:
        return ["  ✓ every record the change touches only grows"], 0
    lines = ["  ! a record is never edited, and new entries go at its end (KINDS.md):"]
    lines += ["      %s: %s" % f for f in found]
    lines.append("    Put the committed lines back and add a new entry that names the one it corrects.")
    return lines, 1


KINDS_FIXTURE = """# KINDS

### Where the place decides first

| Kind | Places |
|---|---|
| Record | NEXUS `09_Archive/` |

### By name, anywhere

| Kind | Names |
|---|---|
| Record | `DECISIONS.md` · `sessions/` |
| Standing | `README.md` |

### By place, for any other name

| Kind | Places |
|---|---|
| Standing | NEXUS `notes/` |
"""


def selftest():
    failures, ran = [], []   # every case run, so that the total is counted
    with tempfile.TemporaryDirectory() as tmp:
        kinds = os.path.join(tmp, "KINDS.md")
        with open(kinds, "w") as f:
            f.write(KINDS_FIXTURE)
        repo = os.path.join(tmp, "r")
        subprocess.run(["git", "init", "-q", repo], check=True)
        for k, v in (("user.email", "t@example.invalid"), ("user.name", "t"), ("commit.gpgsign", "false")):
            subprocess.run(["git", "-C", repo, "config", k, v], check=True)

        def put(name, text, add=True):
            path = os.path.join(repo, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write(text)
            if add:
                subprocess.run(["git", "-C", repo, "add", name], check=True)

        put("DECISIONS.md", "# Decisions\n\n## One\nfirst\n")
        put("notes/a.md", "a note\n")
        put("sessions/s1.md", "entry 1\n")
        subprocess.run(["git", "-C", repo, "commit", "-qm", "base"], check=True)

        def expect(label, code, *words):
            lines, got = check(kinds, repo, "NEXUS", True)
            text = "\n".join(lines)
            ran.append(label)
            if got != code or any(w not in text for w in words):
                failures.append("%s: expected %d %s, got %d:\n%s" % (label, code, words, got, text))

        put("DECISIONS.md", "# Decisions\n\n## One\nfirst\n\n## Two\nsecond\n")
        expect("an entry added at the end", 0, "only grows")
        put("DECISIONS.md", "# Decisions\n\n## One\nfirst, corrected\n\n## Two\nsecond\n")
        expect("a committed line changed", 1, "DECISIONS.md: a committed line changed")
        put("DECISIONS.md", "# Decisions\n\n## One\nfirst\n")
        put("notes/a.md", "a note, rewritten\n")
        expect("a standing file rewritten is not a record", 0, "only grows")
        subprocess.run(["git", "-C", repo, "rm", "-q", "sessions/s1.md"], check=True)
        expect("a record deleted", 1, "sessions/s1.md: deleted")
        subprocess.run(["git", "-C", repo, "reset", "-q", "HEAD", "sessions/s1.md"], check=True)
        subprocess.run(["git", "-C", repo, "checkout", "-q", "--", "sessions/s1.md"], check=True)
        os.makedirs(os.path.join(repo, "09_Archive"), exist_ok=True)
        subprocess.run(["git", "-C", repo, "mv", "sessions/s1.md", "09_Archive/s1.md"], check=True)
        expect("a record moved whole", 0, "only grows")
        lines, got = check(kinds, os.path.join(tmp, "nowhere"), "NEXUS", True)
        ran.append("outside a repository")
        if got != 2:
            failures.append("outside a repository: expected 2, got %d" % got)
    print("records check selftest: %d passed, %d failed" % (len(ran) - len(failures), len(failures)))
    for f in failures:
        print("  FAIL " + f)
    return 1 if failures else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("kinds", nargs="?", help="the KINDS.md to read the rules from")
    ap.add_argument("--repo", default=".", help="the repository (default: here)")
    ap.add_argument("--name", default="NEXUS", choices=kinds_check.REPOS,
                    help="which repository it is, as KINDS.md names it")
    ap.add_argument("--staged", action="store_true", help="read the index, as a commit hook")
    ap.add_argument("--selftest", action="store_true", help="plant each fault and see it fire")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if not args.kinds:
        ap.error("KINDS.md is required")
    lines, code = check(args.kinds, args.repo, args.name, args.staged)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
