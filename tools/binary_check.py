#!/usr/bin/env python3
"""Stop a binary or a dataset from entering a repository's history (the instance's AX-18).

    python3 tools/binary_check.py [--repo PATH] [--staged] [--selftest]

A history is never rewritten (the desk's Never section), so a file that enters it stays
there for good, and a binary or a dataset makes the repository grow forever. What counts:
  - a binary: a file whose first 8,000 bytes hold a NUL byte, which is how git decides;
  - a dataset: a file in one of the named data formats below, whatever its size;
  - any file over 5 MB.
The exceptions are declared where they live: a `.binary-allow` file at the repository's
root, one path or pattern per line (fnmatch, `*` crossing folders), each with its reason
after a `#`:
    interface/assets/logo.png  # the interface's own icon
A line with no reason is not an exception, and the check says so.

With --staged it reads the index, what the commit will contain, as the gate does; without
it, every tracked file. It is a pre-commit hook in Aevifex and in the vault, installed with
The owner's yes (`tools/install-hooks.sh`, `tools/install-report-hook.sh`): a hook cannot ask, so
it stops the commit, and his word is the exception he declares.

Exit 0 clean · 1 a binary or a dataset would enter history · 2 could not run, which is NOT
a pass. Why it exists: R9 (2026-10-02), the AX-18 row of `RULES.md`.
"""
import argparse
import fnmatch
import os
import subprocess
import sys
import tempfile

DATA_FORMATS = (  # the named data formats: genomics, tables, arrays, models, databases
    ".vcf", ".vcf.gz", ".bcf", ".fa", ".fasta", ".fna", ".faa", ".ffn", ".fastq", ".fq",
    ".fastq.gz", ".fq.gz", ".bam", ".sam", ".cram", ".bai", ".bed", ".bigwig", ".bw",
    ".gff", ".gff3", ".gtf", ".csv", ".tsv", ".parquet", ".feather", ".arrow", ".h5",
    ".hdf5", ".h5ad", ".loom", ".npy", ".npz", ".pkl", ".pickle", ".joblib", ".rds",
    ".rdata", ".xlsx", ".xls", ".ods", ".sqlite", ".sqlite3", ".db", ".mat", ".nc",
    ".pt", ".pth", ".ckpt", ".onnx", ".safetensors",
)
MAX_BYTES = 5 * 1024 * 1024


def git(repo, *args, data=False):
    p = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, timeout=30)
    if p.returncode != 0:
        raise RuntimeError((p.stderr or b"").decode("utf-8", "replace").strip() or "git failed")
    return p.stdout if data else p.stdout.decode("utf-8", "replace")


def allowances(repo, staged):
    """(patterns with a reason, lines without one) from the repository's `.binary-allow`."""
    try:
        text = git(repo, "show", ":.binary-allow") if staged else open(
            os.path.join(repo, ".binary-allow"), encoding="utf-8").read()
    except (RuntimeError, OSError):
        return [], []
    good, bad = [], []
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        pattern, _, reason = line.partition("#")
        (good if reason.strip() else bad).append(pattern.strip())
    return good, bad


def files(repo, staged):
    if staged:
        out = git(repo, "diff", "--cached", "--name-only", "-z", "--diff-filter=ACMRT")  # a rename or a copy is a new name too
    else:
        out = git(repo, "ls-files", "-z")
    return [f for f in out.split("\0") if f]


def problem(repo, path, staged):
    """Why `path` may not enter history, or None."""
    low = path.lower()
    for ext in DATA_FORMATS:
        if low.endswith(ext):
            return "a dataset (%s)" % ext
    if staged:
        size = int(git(repo, "cat-file", "-s", ":" + path).strip())
        head = git(repo, "cat-file", "blob", ":" + path, data=True)[:8000]
    else:
        full = os.path.join(repo, path)
        if os.path.islink(full):
            return None
        size = os.path.getsize(full)
        with open(full, "rb") as f:
            head = f.read(8000)
    if b"\0" in head:
        return "a binary"
    if size > MAX_BYTES:
        return "over 5 MB (%.1f MB)" % (size / 1024 / 1024)
    return None


def check(repo, staged):
    """(lines to print, exit code)."""
    try:
        git(repo, "rev-parse", "--git-dir")
        names = files(repo, staged)
        good, bad = allowances(repo, staged)
        found = []
        for f in names:
            why = problem(repo, f, staged)
            if why and not any(fnmatch.fnmatchcase(f, p) for p in good):
                found.append((f, why))
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as e:
        return ["  binary check: could not run (%s). Not a pass." % e], 2
    lines = ["  ! .binary-allow: no reason after `#`, so not an exception: %s" % b for b in bad]
    if found:
        lines.append("  ✗ a binary or a dataset would enter history, which is never rewritten:")
        lines += ["      %s: %s" % (f, why) for f, why in found]
        lines.append("    Keep it out of git (the vault's sources, a project's data folder), or, with "
                     "the owner's word, declare it in .binary-allow with its reason.")
        return lines, 1
    lines.append("  ✓ no binary or dataset among %d %s" % (len(names), "staged files" if staged else "files"))
    return lines, 0


def selftest():
    """Plant each fault in a scratch repository and see it fire; then the controls."""
    failures, ran = [], []   # every case run, so that the total is counted
    with tempfile.TemporaryDirectory() as tmp:
        repo = os.path.join(tmp, "r")
        subprocess.run(["git", "init", "-q", repo], check=True)

        def write(name, data):
            path = os.path.join(repo, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(data)
            subprocess.run(["git", "-C", repo, "add", "-f", name], check=True)

        def expect(label, code, *words):
            lines, got = check(repo, True)
            text = "\n".join(lines)
            ran.append(label)
            if got != code or any(w not in text for w in words):
                failures.append("%s: expected %d with %s, got %d:\n%s" % (label, code, words, got, text))

        write("notes.md", b"plain text\n")
        expect("a text file", 0, "no binary")
        write("blob.bin", b"\x89PNG\x00\x01")
        expect("a binary", 1, "blob.bin: a binary")
        subprocess.run(["git", "-C", repo, "rm", "-q", "--cached", "blob.bin"], check=True)
        write("data/table.CSV", b"a,b\n1,2\n")
        expect("a dataset by its format, in any case", 1, "data/table.CSV: a dataset")
        subprocess.run(["git", "-C", repo, "rm", "-q", "--cached", "data/table.CSV"], check=True)
        write("big.txt", b"x" * (MAX_BYTES + 1))
        expect("a file over 5 MB", 1, "big.txt: over 5 MB")
        subprocess.run(["git", "-C", repo, "rm", "-q", "--cached", "big.txt"], check=True)
        write("assets/logo.png", b"\x89PNG\x00")
        write(".binary-allow", b"assets/*.png  # the interface's own icons\n")
        expect("an exception with its reason", 0, "no binary")
        write(".binary-allow", b"assets/*.png\n")
        expect("an exception with no reason is none", 1, "no reason", "assets/logo.png: a binary")
        subprocess.run(["git", "-C", repo, "-c", "user.email=t@example.invalid", "-c", "user.name=t",
                        "-c", "commit.gpgsign=false", "commit", "-qm", "base"], check=True)
        write("data/notes.txt", b"a,b\n1,2\n")
        subprocess.run(["git", "-C", repo, "-c", "user.email=t@example.invalid", "-c", "user.name=t",
                        "-c", "commit.gpgsign=false", "commit", "-qm", "notes"], check=True)
        subprocess.run(["git", "-C", repo, "mv", "data/notes.txt", "data/table.csv"], check=True)
        with open(os.path.join(repo, "data", "table.csv"), "ab") as f:
            f.write(b"3,4\n")
        subprocess.run(["git", "-C", repo, "add", "data/table.csv"], check=True)
        expect("a dataset renamed into place, with a line more", 1, "data/table.csv: a dataset")
        lines, got = check(os.path.join(tmp, "not-a-repo"), True)
        ran.append("outside a repository")
        if got != 2:
            failures.append("outside a repository: expected 2, got %d" % got)
    print("binary check selftest: %d passed, %d failed" % (len(ran) - len(failures), len(failures)))
    for f in failures:
        print("  FAIL " + f)
    return 1 if failures else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".", help="the repository (default: here)")
    ap.add_argument("--staged", action="store_true", help="read the index, as a pre-commit hook")
    ap.add_argument("--selftest", action="store_true", help="plant each fault and see it fire")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    lines, code = check(args.repo, args.staged)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
