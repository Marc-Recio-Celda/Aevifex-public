#!/usr/bin/env python3
"""Read and edit a file that holds keys without ever seeing a key's value.

    python3 tools/veil.py show PATH             the file, each value masked, on the output
    python3 tools/veil.py show PATH --to COPY   the same, written to COPY, to be edited there
    python3 tools/veil.py apply PATH COPY       the edited COPY put back over PATH, each mask
                                                turned back into the value it stood for
    python3 tools/veil.py --selftest

The owner's decision of 2026-11-30 (the house's log, «The shut places open to the agent, and only a
key's value stays unseen»): an agent reads and edits the `.env` files and the security folder
through this script alone. What an agent reads is kept in its transcript, and the house copies
transcripts into its records, so a value seen is a value written down; masked, the same work is
done.

A value is shown as `⟦veil:N:LEN⟧`: its number in the file and its length. `apply` reads the
real file again, gives each mask its value back, and writes the result; a line the agent
changed, moved or took out lands as it left it. It refuses a COPY made from another state of the
file (the first line of a COPY holds the file's sum), a mask it never gave, and a file that is
not text. What `apply` replaces is kept once, beside nothing of his: in `~/.cache/aevifex-veil/`,
readable by him alone.

What is masked:
  - in a file of assignments (`.env`, or most of its lines `NAME=value`): every value, unless its
    name is plainly no secret (a host, a port, a path, a mode) and the value does not look like one;
  - anywhere: a value whose name says key, token, secret, password or the like; a word that looks
    like a key (a known prefix, or a long run of mixed letters and digits); a PEM block, whole;
    the password inside an address, `scheme://user:PASSWORD@host`.
It masks more rather than less: a value masked without need costs nothing, since `apply` puts it
back. It serves only the places that hold keys, an `.env` file by its name or a file under a
folder named `06_Security`, links followed: any other file an agent opens with its own tools, and
`apply` must never be a way round the guard to write one. It could not run, exit 2: no such
file, not one of those places, not text, a COPY that does not fit.
"""
import hashlib
import os
import re
import sys
import tempfile
import time

MASK = "⟦veil:%d:%d⟧"
MASK_RE = re.compile("⟦veil:(\\d+):(\\d+)⟧")
HEAD = "# veil %s  (this line is veil.py's: leave it first; each ⟦veil:N:LEN⟧ is a value you do not see)\n"
HEAD_RE = re.compile(r"^# veil ([0-9a-f]{64})\b")

ASSIGN = re.compile(r"^(\s*(?:export\s+)?)([A-Za-z_][A-Za-z0-9_.-]*)(\s*=\s*)(.*?)(\s*)$")
PAIR = re.compile(r"""^(\s*[-*]?\s*["']?)([A-Za-z_][A-Za-z0-9_. -]{0,60}?)(["']?\s*:\s+)(.*?)(,?\s*)$""")
SECRET_NAME = re.compile(r"(?i)(key|token|secret|passw|pwd|credential|auth|private|cookie|session|signature|"
                         r"bearer|salt|seed|pin|otp|cert|dsn|conn(ection)?_?str)")
PLAIN_NAME = re.compile(r"(?i)(^|_)(host|hostname|port|path|dir|folder|file|url|uri|endpoint|mode|debug|env|"
                        r"environment|region|zone|timeout|level|model|hostname|user|username|email|lang|tz|"
                        r"enabled|disabled|workers|threads|version|branch|bind|address|addr|domain|bucket|db|"
                        r"database|schema|table|queue|prefix|suffix|format|size|limit|interval|retries)($|_)")
PREFIXED = re.compile(r"\b(sk-[A-Za-z0-9_-]{8,}|sk_(live|test)_[A-Za-z0-9]{8,}|gh[pousr]_[A-Za-z0-9]{20,}|"
                      r"github_pat_[A-Za-z0-9_]{20,}|xox[abpsr]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{12,}|"
                      r"AIza[0-9A-Za-z_-]{20,}|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}|"
                      r"glpat-[A-Za-z0-9_-]{12,}|hf_[A-Za-z0-9]{20,}|ya29\.[A-Za-z0-9_-]{20,})")
LONG = re.compile(r"(?<![A-Za-z0-9+/_=-])[A-Za-z0-9+/_=-]{24,}(?![A-Za-z0-9+/_=-])")
ADDRESS = re.compile(r"(\b[a-z][a-z0-9+.-]*://[^\s/:@]*:)([^\s/@]+)(@)")
PEM_BEGIN = re.compile(r"-----BEGIN [A-Z0-9 ]+-----")
PEM_END = re.compile(r"-----END [A-Z0-9 ]+-----")


def looks_secret(word):
    """A word that reads as a key: a known prefix, or long with letters and digits mixed."""
    if PREFIXED.search(word):
        return True
    for m in LONG.finditer(word):
        w = m.group(0)
        if "/" in w and not re.search(r"[A-Z].*\d|\d.*[A-Z]", w):
            continue  # a path of plain words
        kinds = sum(bool(re.search(p, w)) for p in (r"[a-z]", r"[A-Z]", r"\d"))
        if kinds >= 2 and len(set(w)) >= 10:
            return True
    return False


def unquote(value):
    for q in ('"', "'"):
        if len(value) >= 2 and value[0] == q and value[-1] == q:
            return q, value[1:-1]
    return "", value


class Veil:
    """The masks of one file, numbered in the order they are met."""

    def __init__(self):
        self.values = []

    def mask(self, value):
        if value == "":
            return ""
        self.values.append(value)
        return MASK % (len(self.values), len(value))

    def words(self, text):
        """`text` with each word that looks like a key masked, and the password of an address."""
        text = ADDRESS.sub(lambda m: m.group(1) + self.mask(m.group(2)) + m.group(3), text)

        def one(m):
            return self.mask(m.group(0)) if looks_secret(m.group(0)) else m.group(0)
        text = PREFIXED.sub(lambda m: self.mask(m.group(0)), text)
        return LONG.sub(one, text)

    def value(self, name, value, strict):
        """A named value: masked whole when its name says secret, or in a file of assignments
        unless its name is plainly none; otherwise only the words in it that look like keys."""
        q, inner = unquote(value)
        if inner == "" or MASK_RE.fullmatch(inner):
            return value
        secret_name = bool(SECRET_NAME.search(name)) and not re.search(r"(?i)(_path|_file|_dir|_url|_host|_id)$", name)
        plain = bool(PLAIN_NAME.search(name)) and not secret_name
        if secret_name or (strict and not plain) or (plain and looks_secret(inner) and not ADDRESS.search(inner)):
            return q + self.mask(inner) + q
        return q + self.words(inner) + q

    def text(self, text, strict):
        out, in_pem = [], False
        for line in text.split("\n"):
            if in_pem:
                if PEM_END.search(line):
                    in_pem = False
                    out.append(line)
                else:
                    out.append(self.mask(line))
                continue
            if PEM_BEGIN.search(line):
                in_pem = True
                out.append(line)
                continue
            if line.lstrip().startswith("#") and not strict:
                out.append(self.words(line))
                continue
            m = ASSIGN.match(line)
            if m and not line.lstrip().startswith("#"):
                out.append(m.group(1) + m.group(2) + m.group(3) + self.value(m.group(2), m.group(4), strict) + m.group(5))
                continue
            m = PAIR.match(line)
            if m and SECRET_NAME.search(m.group(2)):
                out.append(m.group(1) + m.group(2) + m.group(3) + self.value(m.group(2), m.group(4), False) + m.group(5))
                continue
            out.append(self.words(line))
        return "\n".join(out)


def is_assignments(path, text):
    """A file of assignments: an `.env` by its name, or most of its lines `NAME=value`."""
    base = os.path.basename(path)
    if base == ".env" or base.startswith(".env") or base.endswith(".env"):
        return True
    lines = [l for l in text.split("\n") if l.strip() and not l.lstrip().startswith("#")]
    return bool(lines) and sum(bool(ASSIGN.match(l)) for l in lines) * 10 >= len(lines) * 7


def veiled(path):
    """Whether `path` is a place this script serves: an `.env` by name, or under `06_Security`."""
    real = os.path.realpath(path)
    base = os.path.basename(real)
    return (base == ".env" or base.startswith(".env.") or base.endswith(".env")
            or "06_Security" in real.split(os.sep)[:-1])


def read(path):
    if not veiled(path):
        raise SystemExit2("could not run: %s is neither an .env file nor under 06_Security; open it with your own tools" % path)
    try:
        raw = open(path, "rb").read()
    except OSError as e:
        raise SystemExit2("could not run: %s" % e)
    if b"\0" in raw:
        raise SystemExit2("could not run: %s is not text" % path)
    try:
        return raw, raw.decode("utf-8")
    except UnicodeDecodeError:
        raise SystemExit2("could not run: %s is not UTF-8 text" % path)


class SystemExit2(Exception):
    pass


def masked(path):
    raw, text = read(path)
    v = Veil()
    return HEAD % hashlib.sha256(raw).hexdigest() + v.text(text, is_assignments(path, text)), v


def show(path, to=None):
    out, v = masked(path)
    if to:
        with open(to, "w", encoding="utf-8") as f:
            f.write(out)
        print("%s: %d lines, %d values masked; its copy for editing is %s" % (path, out.count("\n"), len(v.values), to))
    else:
        sys.stdout.write(out if out.endswith("\n") else out + "\n")
    return 0


def keep(path, raw):
    """What `apply` is about to replace, kept once where he alone reads it."""
    d = os.path.join(os.path.expanduser("~"), ".cache", "aevifex-veil")
    os.makedirs(d, mode=0o700, exist_ok=True)
    name = "%s.%s.%s" % (time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()), hashlib.sha256(path.encode()).hexdigest()[:8],
                         os.path.basename(path))
    fd = os.open(os.path.join(d, name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
    return os.path.join(d, name)


def apply(path, copy):
    raw, text = read(path)
    try:
        edited = open(copy, encoding="utf-8").read()
    except (OSError, UnicodeDecodeError) as e:
        raise SystemExit2("could not run: %s" % e)
    first, _, body = edited.partition("\n")
    m = HEAD_RE.match(first)
    if not m:
        raise SystemExit2("could not run: %s does not start with veil.py's line; make it again with show --to" % copy)
    if m.group(1) != hashlib.sha256(raw).hexdigest():
        raise SystemExit2("could not run: %s changed since %s was made; make the copy again with show --to" % (path, copy))
    v = Veil()
    v.text(text, is_assignments(path, text))
    bad = []

    def back(m):
        n, length = int(m.group(1)), int(m.group(2))
        if not 1 <= n <= len(v.values) or len(v.values[n - 1]) != length:
            bad.append(m.group(0))
            return m.group(0)
        return v.values[n - 1]
    new = MASK_RE.sub(back, body)
    if bad:
        raise SystemExit2("could not run: %d mask(s) in %s that veil.py never gave: %s" % (len(bad), copy, ", ".join(bad[:5])))
    if new.encode("utf-8") == raw:
        print("%s: nothing to change" % path)
        return 0
    kept = keep(path, raw)
    mode = os.stat(path).st_mode & 0o7777
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)), prefix=".veil-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(new)
    os.chmod(tmp, mode)
    os.replace(tmp, path)
    used = {int(n) for n, _ in MASK_RE.findall(body)}
    print("%s: written; %d of its %d masked values kept, %d taken out with their lines; what it replaced is kept in %s"
          % (path, len(used), len(v.values), len(v.values) - len(used), kept))
    return 0


PLANTED = ("sk-PLANTED0000aaaaBBBB1111", "PLANTED-pass-word", "ghp_PLANTEDabcdefghij0123456789", "hunter2PLANTED",
           "MIIPLANTEDpemline0000111122223333", "PLANTEDaddrPass", "aB3dE5gH7jK9mN1pQ3sT5vW7PLANTED")


def selftest():
    import io
    import contextlib
    d = tempfile.mkdtemp(prefix="veil-selftest-")
    env = os.path.join(d, ".env.lab")
    open(env, "w").write(
        "# the lab's settings\n"
        "DB_HOST=db.example.org\nDB_PORT=5432\n"
        "API_KEY=%s\nexport DB_PASSWORD=\"%s\"\nODD_NAME=%s\n"
        "GITHUB=%s\nDATABASE_URL=postgres://app:%s@db.example.org:5432/main\nEMPTY=\nDEBUG=true\n"
        % (PLANTED[0], PLANTED[1], PLANTED[3], PLANTED[2], PLANTED[5]))
    os.mkdir(os.path.join(d, "06_Security"))
    note = os.path.join(d, "06_Security", "access.md")
    open(note, "w").write(
        "# Access\n\nThe server is at 10.0.0.7, port 4144, user ana.\n\n"
        "- token: %s\n- a loose key in a sentence %s here\n\n"
        "-----BEGIN OPENSSH PRIVATE KEY-----\n%s\n-----END OPENSSH PRIVATE KEY-----\n\n"  # secret-scan: allow
        "| name | used in | date |\n|---|---|---|\n| X_API | the app | 2026-10-01 |\n" % (PLANTED[0], PLANTED[6], PLANTED[4]))
    ok = bad = 0

    def check(what, cond):
        nonlocal ok, bad
        ok += bool(cond)
        bad += not cond
        print("%s  %s" % ("ok  " if cond else "FAIL", what))

    def run(*a):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            try:
                rc = main(list(a))
            except SystemExit as e:
                rc = e.code
        return rc, buf.getvalue()
    rc, out = run("show", env)
    check("an .env shown ends well", rc == 0)
    check("no planted value of the .env in what is shown", not any(p in out for p in PLANTED))
    check("a host, a port and a flag stay readable", "DB_HOST=db.example.org" in out and "DB_PORT=5432" in out and "DEBUG=true" in out)
    check("a value under a name that says nothing is masked in an .env", re.search("ODD_NAME=⟦veil:\\d+:14⟧", out) is not None)
    check("the password inside an address is masked, the rest of it readable", "postgres://app:⟦veil:" in out and "@db.example.org:5432/main" in out)
    check("quotes stay around a masked value", re.search('DB_PASSWORD="⟦veil:\\d+:17⟧"', out) is not None)
    rc, out = run("show", note)
    check("no planted value of the note in what is shown", rc == 0 and not any(p in out for p in PLANTED))
    check("the note's plain facts stay readable", "10.0.0.7, port 4144, user ana" in out and "| X_API | the app | 2026-10-01 |" in out)
    check("a PEM block keeps its two lines and loses its body", "-----BEGIN OPENSSH PRIVATE KEY-----" in out and "-----END OPENSSH" in out)  # secret-scan: allow
    copy = os.path.join(d, "copy.env")
    rc, out = run("show", env, "--to", copy)
    before = open(env).read()
    rc, out = run("apply", env, copy)
    check("a copy put back unchanged changes nothing", rc == 0 and "nothing to change" in out and open(env).read() == before)
    text = open(copy).read().replace("DB_HOST=db.example.org", "DB_HOST=db2.example.org").replace("DEBUG=true\n", "DEBUG=false\nNEW_FLAG=on\n")
    text = "\n".join(l for l in text.split("\n") if not l.startswith("ODD_NAME="))
    open(copy, "w").write(text)
    home = os.environ.get("HOME")
    os.environ["HOME"] = d
    try:
        rc, out = run("apply", env, copy)
    finally:
        if home is not None:
            os.environ["HOME"] = home
    after = open(env).read()
    check("an edit lands: a value changed, a line added, a line taken out", rc == 0 and "DB_HOST=db2.example.org" in after
          and "NEW_FLAG=on" in after and "ODD_NAME" not in after)
    check("every value the edit did not touch is back as it was", all(p in after for p in (PLANTED[0], PLANTED[1], PLANTED[2], PLANTED[5])))
    check("what it replaced is kept, for him alone", any(f.endswith(".env.lab") for f in os.listdir(os.path.join(d, ".cache", "aevifex-veil")))
          and (os.stat(os.path.join(d, ".cache", "aevifex-veil")).st_mode & 0o077) == 0)
    check("what apply prints holds no value", not any(p in out for p in PLANTED))
    rc, out = run("apply", env, copy)
    check("a copy made from another state of the file is refused", rc == 2)
    rc, out = run("show", env, "--to", copy)
    open(copy, "a").write("FORGED=⟦veil:99:5⟧\n")
    rc, out = run("apply", env, copy)
    check("a mask it never gave is refused, and nothing is written", rc == 2 and open(env).read() == after)
    plain = os.path.join(d, "notes.md")
    open(plain, "w").write("a file of no key\n")
    open(copy, "w").write(HEAD % hashlib.sha256(b"a file of no key\n").hexdigest() + "rewritten\n")
    check("a file outside its places is neither shown nor written", run("show", plain)[0] == 2 and run("apply", plain, copy)[0] == 2
          and open(plain).read() == "a file of no key\n")
    link = os.path.join(d, ".env.link")
    os.symlink(plain, link)
    check("a link named as an .env to a file outside its places is refused", run("show", link)[0] == 2)
    binary = os.path.join(d, "06_Security", "blob.bin")
    open(binary, "wb").write(b"\0\1\2")
    check("a file that is not text could not run", run("show", binary)[0] == 2)
    check("no such file could not run", run("show", os.path.join(d, "none"))[0] == 2)
    import shutil
    shutil.rmtree(d, ignore_errors=True)
    print("veil selftest: %d passed, %d failed" % (ok, bad))
    return 1 if bad else 0


def main(argv):
    if argv == ["--selftest"]:
        return selftest()
    try:
        if len(argv) == 2 and argv[0] == "show":
            return show(argv[1])
        if len(argv) == 4 and argv[0] == "show" and argv[2] == "--to":
            return show(argv[1], argv[3])
        if len(argv) == 3 and argv[0] == "apply":
            return apply(argv[1], argv[2])
    except SystemExit2 as e:
        print(e)
        return 2
    print(__doc__.split("\n\n")[1])
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
