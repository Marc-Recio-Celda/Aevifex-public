#!/usr/bin/env python3
"""Stop a key or a token from entering the vault's history.

    python3 tools/secret_scan.py [--repo PATH] [--staged] [--selftest]

The vault's remote is private and is his backup (the owner, 2026-12-08), so sensitive notes may
enter it on purpose; a credential may not, because a private repository is still read by
every token and app that can reach his account, and a history is never rewritten. Only the
essentials, on his word ("solo lo imprescindible"): a few formats whose shape alone says it
is a credential (a private key block, and the tokens of the services listed in RULES below).
No generic "looks random" rule, which would stop ordinary notes.

With --staged it reads the lines the commit adds; without it, every tracked file. A hit
names the file, the line and the kind, and shows the value masked, never whole. A line that
holds `secret-scan: allow` is skipped: that is how a false alarm is declared, in the file.

Exit 0 clean · 1 a credential would enter history · 2 could not run, which is NOT a pass.
--selftest plants an invented value of every kind and checks each fires, and that ordinary
text and an allowed line stay silent.
"""
import argparse
import re
import subprocess
import sys
import tempfile

RULES = [  # (kind, pattern): shapes that are credentials by themselves
    ("private key", r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY(?: BLOCK)?-----"),
    ("AWS access key", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("GitHub token", r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    ("GitHub token", r"\bgithub_pat_[A-Za-z0-9_]{60,}\b"),
    ("Anthropic key", r"\bsk-ant-[A-Za-z0-9_\-]{20,}"),
    ("OpenAI key", r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{32,}"),
    ("Google API key", r"\bAIza[0-9A-Za-z_\-]{35}\b"),
    ("Slack token", r"\bxox[abprs]-[A-Za-z0-9\-]{10,}"),
    ("Stripe live key", r"\b[sr]k_live_[A-Za-z0-9]{20,}"),
    ("Telegram bot token", r"\b\d{8,10}:AA[A-Za-z0-9_\-]{33}\b"),
    ("Hugging Face token", r"\bhf_[A-Za-z0-9]{34,}\b"),
    ("Notion token", r"\b(?:secret_|ntn_)[A-Za-z0-9]{40,}\b"),
]
COMPILED = [(k, re.compile(p)) for k, p in RULES]
ALLOW = "secret-scan: allow"


def mask(value):
    return value[:6] + "…" + f"({len(value)} chars)"


def scan_line(line):
    if ALLOW in line:
        return []
    return [(k, m.group(0)) for k, rx in COMPILED for m in [rx.search(line)] if m]


def git(repo, *args):
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode(errors="replace").strip())
    return r.stdout.decode(errors="replace")


def staged_lines(repo):
    """(path, line number, text) for every line the commit adds."""
    out = git(repo, "diff", "--cached", "-U0", "--no-color", "--no-ext-diff", "--diff-filter=ACMR")
    path, n = None, 0
    for line in out.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            n = int(m.group(1)) if m else 0
        elif line.startswith("+") and path is not None:
            yield path, n, line[1:]
            n += 1


def tracked_lines(repo):
    for path in git(repo, "ls-files", "-z").split("\0"):
        if not path:
            continue
        try:
            with open(f"{repo}/{path}", "rb") as f:
                data = f.read()
        except OSError:
            continue
        if b"\0" in data[:8000]:
            continue
        for i, line in enumerate(data.decode(errors="replace").splitlines(), 1):
            yield path, i, line


def check(repo, staged):
    hits = []
    for path, n, line in (staged_lines(repo) if staged else tracked_lines(repo)):
        for kind, value in scan_line(line):
            hits.append(f"  {path}:{n}: {kind}, {mask(value)}")
    if hits:
        print("secret scan: a credential would enter history; the commit stops.")
        print("\n".join(hits))
        print(f"  Move it to a key file the vault ignores, or, if it is a false alarm, put `{ALLOW}` on its line.")
        return 1
    return 0


def selftest():
    # Every plant is invented and assembled here, so this file never holds one whole.
    a = "A" * 40
    plants = {
        "private key": "-----BEGIN " + "OPENSSH PRIVATE KEY-----",
        "AWS access key": "AKIA" + "Q" * 16,
        "GitHub token": "ghp" + "_" + a[:36],
        "Anthropic key": "sk-" + "ant-" + a,
        "OpenAI key": "sk-" + "proj-" + a,
        "Google API key": "AI" + "za" + "B" * 35,
        "Slack token": "xo" + "xb-" + "1234567890-abc",
        "Stripe live key": "sk" + "_live_" + a[:24],
        "Telegram bot token": "123456789" + ":AA" + "C" * 33,
        "Hugging Face token": "hf" + "_" + a[:34],
        "Notion token": "ntn" + "_" + a,
    }
    bad = []
    for kind, value in plants.items():
        got = [k for k, _ in scan_line(f"key = {value}")]
        if kind not in got:
            bad.append(f"the planted {kind} was not caught")
    for quiet in ("an ordinary line about tokens and keys, sk-learn, AKIA in prose",
                  "ghp_short", "the API key lives in Config/, never here",
                  f"key = {plants['GitHub token']}  # {ALLOW}"):
        if scan_line(quiet):
            bad.append(f"a control fired: {quiet!r}")
    # The staged path, end to end, in a scratch repository with invented names.
    with tempfile.TemporaryDirectory() as d:
        try:
            for args in (["init", "-q"], ["config", "user.email", "t@example.invalid"], ["config", "user.name", "t"]):
                git(d, *args)
            with open(f"{d}/note.md", "w") as f:
                f.write("# A note\n\nNothing secret.\n")
            git(d, "add", "note.md")
            if check(d, True) != 0:
                bad.append("a clean staged note was stopped")
            with open(f"{d}/note.md", "a") as f:
                f.write(f"token: {plants['Hugging Face token']}\n")
            git(d, "add", "note.md")
            if check(d, True) != 1:
                bad.append("a staged token was not stopped")
        except (RuntimeError, OSError) as e:
            print(f"could not run: the scratch repository failed: {e}")
            return 2
    if bad:
        print("\n".join(bad))
        return 1
    print(f"secret_scan selftest: {len(plants)} kinds caught, 4 controls silent, staged path ok")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".")
    ap.add_argument("--staged", action="store_true")
    ap.add_argument("--selftest", action="store_true", help="plant every kind and check each fires")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    try:
        git(a.repo, "rev-parse", "--git-dir")
        return check(a.repo, a.staged)
    except (RuntimeError, OSError) as e:
        print(f"secret scan: could not run: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
