#!/usr/bin/env python3
"""The move's general pass: a read-only inventory of the workspace and its vault.

The move plan (NEXUS/93_Notebook/Opus 5.5/18-working-agreement-and-move-plan.md, section 6)
starts with a quick, mostly automatic pass that shows each room what it will have to decide:
sizes, broken links, retired terms, files nothing points to, and duplicates. This script is
that pass. It reads and never writes, except its own two report files.

What it reads
  The files git tracks in the workspace repository and in NEXUS, and the names and sizes of
  the files on disk in NEXUS (the sources folder is outside git). It never opens the private
  paths that NEXUS/MAP.md lists under its "Private" heading, nor, by name wherever they sit, a
  Finance, 06_Security or Config folder, the denylist or an .env file (R9): a top folder among
  them counts towards the sizes as one total, a deeper one is not walked, and nothing else
  about them reaches the report. Without MAP's section it refuses to run, rather than guess.

What it reports
  1. Sizes: per repository and area, the largest files, and the vault folders git ignores.
  2. Broken links: wikilinks that match no note name or alias, markdown links to files that do
     not exist (relative or absolute), and paths cited in backticks that exist nowhere. An
     absolute link into the workspace is read from wherever the workspace sits on this PC, so
     the answer is the same on every machine the owner works from. A link or a cited path to
     something the move has boxed, as the register NEXUS/91_ARCHIVE/INDEX.md lists it, is
     counted apart as a pointer to a box: it marks a file for its own room, it is not broken.
  3. Retired terms, the ones given with --term, counted outside the knowledge notes, sources
     and reference domains, where the same words can be ordinary vocabulary, and outside third-party
     code (a `vendor/` folder or a minified `.min.js`).
  4. Files nothing points to: no other file names them, by file name, markdown link or
     wikilink. Only for the system's own files; an unlinked knowledge note is normal.
  5. Duplicates: files with identical content.
  Files that record the past (logs, the archive, old versions) keep their links and their
  vocabulary: 2 to 4 leave them out, because citing what no longer exists is their job.
  A summary goes to <out>/inventory.md and every finding to <out>/inventory.json.
  With --refs, it also lists which files mention each name given, in <out>/refs.md: what a
  room checks before it moves anything.

What it cannot see
  A mention by bare name without its extension ("see the wall"), links built by code, a link
  whose target holds a bare space, cited paths that start at `/` or `~`, the aliases of the
  private notes, and whether a file is still needed: that is each room's call.

The wikilink and cited-path rules follow NEXUS/99_SYSTEM/scripts/coherence.py, so both agree.

With --fates, the move's coverage instead (the rebuild's step 5.2)
  It reads the move's list, FATES.md, whose rows give each file and folder its fate, and walks
  the workspace from its root, what git tracks, ignores or has never seen alike. A folder that a
  row takes whole is not walked, since what it holds goes with it; nor is a shut place (the
  catalogue's never-read folders and names, `.smart-env`, the audit's final set, MAP.md's private
  paths), which needs a row of its own or its folder's. It reports every file or folder without a
  row, a shut place without one by its parent alone, never by its name, and a path two rows give
  two fates; it lists the rows that match nothing on disk, which do not fail it. It writes
  nothing. Exit 0 when every path has its one row, 1 when one has none or two, 2 when it could
  not run, which is never a pass. --selftest plants a file and a folder without a row, a shut place with and without one,
  and two rows for one path, beside a table that covers the rest.

Usage: python3 tools/inventory.py [--out DIR] [--term TERM ...] [--refs NAME ...]
       python3 tools/inventory.py --fates FATES.md [--workspace DIR]
       python3 tools/inventory.py --selftest
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[1]
VAULT = WORKSPACE / "NEXUS"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalogue  # noqa: E402  one source for what is never read: its folders and names, wherever they sit

TEXT_EXT = (".md", ".txt", ".py", ".sh", ".json", ".yaml", ".yml", ".toml", ".html", ".css", ".js")
CODE_EXT = (".py", ".md", ".html", ".js", ".json", ".yaml", ".yml", ".txt", ".sh", ".css", ".toml")
MAX_TEXT = 5_000_000          # bytes; larger files are counted, not read
MIN_DUP = 256                 # bytes; smaller identical files are not worth reporting
DISK_SKIP = {".git", ".obsidian", ".smart-env", ".trash", "node_modules", "__pycache__"}
# Files that exist to be entry points or are named by convention, never "orphans".
ENTRY_NAMES = {"readme.md", "agents.md", "claude.md", "index.md", "notes.md", "manual-notes.md",
               "skill.md", "license", "notice", ".gitignore", ".gitattributes", "pinned.md"}

# Areas of the vault, by the number that starts each top-level folder.
AREAS = [(r"^(0[1-9]|9)_", "knowledge"), (r"^00_", "indexes"), (r"^91_", "archive"),
         (r"^92_", "life"), (r"^93_", "notebook"), (r"^94_", "tools"), (r"^95_", "sources"),
         (r"^96_", "compiled"), (r"^97_", "reference domains"), (r"^98_", "projects"), (r"^99_", "system")]
NOT_MACHINERY = {"knowledge", "sources", "reference domains", "life"}

RE_WIKILINK = re.compile(r"\[\[([^\[\]|#]+)(?:[#|][^\]]*)?\]\]")
RE_MDLINK = re.compile(r"\[[^\]\n]*\]\(<?([^)\s>]+)>?(?:\s+[\"'][^)\n]*)?\)")
RE_BACKTICK = re.compile(r"`([^`\n]+)`")
RE_FENCE = re.compile(r"```.*?```|~~~.*?~~~", re.DOTALL)
RE_INLINE = re.compile(r"`[^`]*`")
RE_FILENAME = re.compile(r"[\w.&+\-]+\.(?:md|txt|py|sh|json|ya?ml|toml|html|css|js)\b", re.IGNORECASE)


def strip_code(txt):
    """Drop fenced blocks and inline spans, so code is not mistaken for links."""
    return RE_INLINE.sub(" ", RE_FENCE.sub(" ", txt))


def without_prefix(name):
    """`3.1.2-KMeans` -> `KMeans`: note names carry a hierarchical number that can change."""
    return re.sub(r"^[\d.]+-", "", name)


def parse_aliases(text):
    """The `aliases:` of a note's frontmatter, inline `[a, b]` or as a `- a` list."""
    if not text.startswith("---"):
        return []
    close = text.find("\n---", 3)
    if close == -1:
        return []
    lines = text[3:close].splitlines()
    out = []
    for i, line in enumerate(lines):
        m = re.match(r"\s*aliases\s*:\s*(.*)$", line)
        if not m:
            continue
        rest = m.group(1).strip()
        if rest.startswith("["):
            out += [a.strip().strip("'\"") for a in rest.strip("[]").split(",") if a.strip()]
        elif rest:
            out.append(rest.strip("'\""))
        for nxt in lines[i + 1:]:
            m2 = re.match(r"\s*-\s+(.*)$", nxt)
            if m2:
                out.append(m2.group(1).strip().strip("'\""))
            elif nxt.strip() and not nxt.startswith(" "):
                break
        break
    return [a for a in out if a]


def looks_like_path(tok):
    """A backtick token that is a literal path, not a tuple, URL, flag or template."""
    if "/" not in tok or "://" in tok or tok.startswith(("-", "/", "~")):
        return False
    if " " in tok.split("/")[0]:
        return False
    if any(ch in tok for ch in "*?<>()$|{}") or "[" in tok or "]" in tok or "..." in tok:
        return False
    return tok.endswith(CODE_EXT) or tok.endswith("/")


def private_listed(map_file):
    """The backtick paths under MAP.md's "Private" heading, relative to the vault, there or not."""
    section, inside = [], False
    for line in map_file.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            inside = line[3:].strip().lower().startswith("private")
            continue
        if inside:
            section.append(line)
    found = [t.strip().rstrip("/") for t in RE_BACKTICK.findall("\n".join(section))]
    return [t for t in found if t and not t.startswith(".")]


def private_paths(map_file, vault=VAULT):
    """The paths under MAP.md's "Private" heading that exist, relative to the vault."""
    if not map_file.is_file():
        sys.exit("%s is missing: it names the private paths this script must not open. Stopped." % map_file)
    found = [t for t in private_listed(map_file) if (vault / t).exists()]
    if not found:
        sys.exit("%s has no \"Private\" section naming existing paths. Stopped rather than read "
                 "the vault without knowing what not to open." % map_file)
    return found


def tracked(repo):
    out = subprocess.run(["git", "-C", str(repo), "ls-files", "-z"], capture_output=True, check=True)
    return [p for p in out.stdout.decode("utf-8", "replace").split("\0") if p]


def area_of(repo_name, rel):
    if repo_name == "workspace":
        top = rel.split("/")[0] if "/" in rel else "(root)"
        return "workspace: " + top
    top = rel.split("/")[0] if "/" in rel else None
    if top is None:
        return "vault root"
    for pattern, name in AREAS:
        if re.match(pattern, top):
            return name
    return "vault: " + top


class File:
    def __init__(self, repo_name, root, rel, private):
        self.repo, self.rel = repo_name, rel
        self.path = root / rel
        self.shown = rel if repo_name == "workspace" else "NEXUS/" + rel
        self.area = area_of(repo_name, rel)
        self.private = private
        st = os.lstat(self.path) if os.path.lexists(self.path) else None
        self.exists = st is not None
        self.link = bool(st) and os.path.islink(self.path)
        self.size = st.st_size if st and not self.link else 0
        self.text = None

    def read(self):
        """The file's text, or None. Never for a private path, a link or a large file."""
        if (self.private or self.link or not self.exists or self.size > MAX_TEXT
                or not self.rel.lower().endswith(TEXT_EXT)):
            return None
        if self.text is None:
            self.text = self.path.read_text(encoding="utf-8", errors="replace")
        return self.text


# Kept out by name too, wherever they sit, as the guard and the catalogue keep them (R9): what
# MAP.md's Private section names can move or be forgotten, and these names cannot.
PRIVATE_DIRS = {"finance", "06_security", "config", "configuration"}


def private_by_name(rel):
    parts = rel.split("/")
    return (any(p.lower() in PRIVATE_DIRS for p in parts)
            or parts[-1].lower() == "denylist.txt" or parts[-1].lower().startswith(".env"))


def collect(private):
    files = []
    for rel in tracked(WORKSPACE):
        files.append(File("workspace", WORKSPACE, rel, False))
    for rel in tracked(VAULT):
        is_private = any(rel == p or rel.startswith(p + "/") for p in private) or private_by_name(rel)
        files.append(File("vault", VAULT, rel, is_private))
    return files


def disk_names(private):
    """Names of every file on disk in the vault, for wikilinks to attachments and sources."""
    names, ignored = set(), Counter()
    tracked_tops = {f.split("/")[0] for f in tracked(VAULT) if "/" in f}
    for dirpath, dirnames, filenames in os.walk(VAULT):
        rel_dir = os.path.relpath(dirpath, VAULT)
        # A private folder is never walked: not its names, not its sizes (R9).
        dirnames[:] = [d for d in dirnames if d not in DISK_SKIP and not private_by_name(d)
                       and not any(os.path.normpath(os.path.join(rel_dir, d)) == p for p in private)]
        top = rel_dir.split(os.sep)[0]
        for name in filenames:
            names.add(name.lower())
            names.add(os.path.splitext(name)[0].lower())
            if top != "." and top not in tracked_tops:
                try:
                    ignored[top] += os.lstat(os.path.join(dirpath, name)).st_size
                except OSError:
                    pass
    for top in list(ignored):
        if any(top == p.split("/")[0] and "/" not in p for p in private):
            ignored["(private)"] += ignored.pop(top)
    return names, ignored


def historical(f):
    """Files that record the past: citing what no longer exists is their job."""
    return (Path(f.rel).name.startswith(("LOG_", "BACKLOG")) or f.area == "archive"
            or any(part in ("Previous_versions", "Deprecated") for part in Path(f.rel).parts))


def third_party(f):
    return "/vendor/" in "/" + f.rel or f.rel.endswith(".min.js")


def boxes():
    """What the move has boxed, from its register: the backtick paths in the second field (what
    left) of each dated line of NEXUS/91_ARCHIVE/INDEX.md, written `Aevifex/...` or `NEXUS/...`.
    Returned as the workspace sees them: `skills/x` or `NEXUS/99_SYSTEM/y.md`."""
    index = VAULT / "91_ARCHIVE" / "INDEX.md"
    found = set()
    if not index.is_file():
        return found
    for line in index.read_text(encoding="utf-8").splitlines():
        fields = line.split(" · ")
        if len(fields) < 2 or not re.match(r"- \d{4}-\d{2}-\d{2}$", fields[0].strip()):
            continue
        for tok in RE_BACKTICK.findall(fields[1]):
            tok = tok.strip().rstrip("/")
            if tok.startswith("Aevifex/"):
                found.add(tok[len("Aevifex/"):])
            elif tok.startswith("NEXUS/"):
                found.add(tok)
    return found


def in_box(path, boxed):
    """Whether a workspace-relative path is a boxed path or lies inside one."""
    return any(path == b or path.startswith(b + "/") for b in boxed)


def broken_links(files, names, boxed):
    wikis, mdlinks, cited, into_box = [], [], [], []
    resolvable = set(names)
    for f in files:
        if f.repo == "vault" and f.rel.endswith(".md"):
            resolvable.add(Path(f.rel).stem.lower())
            resolvable.add(without_prefix(Path(f.rel).stem).lower())
            text = f.read()
            if text:
                resolvable.update(a.lower() for a in parse_aliases(text))
    workspace_tops = {p.name for p in WORKSPACE.iterdir() if not p.name.startswith(".")}
    vault_tops = {p.name for p in VAULT.iterdir() if not p.name.startswith(".")}
    for f in files:
        text = f.read()
        if not text or not f.rel.endswith(".md") or historical(f):
            continue
        prose = strip_code(text)
        for m in RE_WIKILINK.finditer(prose):
            target = m.group(1).strip()
            if not target or any(ch in target for ch in "\"',") or set(target) <= {"."}:
                continue
            leaf = target.split("/")[-1].lower()
            if not ({leaf, leaf + ".md", without_prefix(leaf)} & resolvable):
                wikis.append((f.shown, target))
        for m in RE_MDLINK.finditer(prose):
            target = m.group(1)
            if re.match(r"^[a-z][a-z0-9+.\-]*:", target, re.I) or target.startswith(("#", "{")):
                continue
            target = urllib.parse.unquote(target.split("#")[0].split("?")[0])
            # An absolute target is a path on the machine that wrote it, as the apps that write
            # links for the owner write them. One that runs through a folder named like the workspace
            # is read from the workspace on this PC, since the owner works from more than one machine.
            dest = Path(target) if target.startswith("/") else f.path.parent / target
            marker = "/%s/" % WORKSPACE.name
            if target.startswith("/") and not dest.exists() and marker in target:
                dest = WORKSPACE / target.split(marker, 1)[1]
            if target and not dest.exists():
                where = os.path.relpath(os.path.normpath(dest), WORKSPACE)
                (into_box if in_box(where, boxed) else mdlinks).append((f.shown, target))
        for m in RE_BACKTICK.finditer(text):
            tok = m.group(1).strip().rstrip(".,;:)")
            if not looks_like_path(tok) or tok.startswith(".."):
                continue
            first = tok.split("/")[0]
            if first not in workspace_tops and first not in vault_tops and first != "NEXUS":
                continue
            if not any((base / tok).exists() for base in (WORKSPACE, VAULT, f.path.parent)):
                bare = tok.rstrip("/")
                seen_as = {bare, "NEXUS/" + bare,
                           os.path.relpath(os.path.normpath(f.path.parent / bare), WORKSPACE)}
                (into_box if any(in_box(p, boxed) for p in seen_as) else cited).append((f.shown, tok))
    return sorted(set(wikis)), sorted(set(mdlinks)), sorted(set(cited)), sorted(set(into_box))


def retired_terms(files, terms):
    found = {}
    for term in terms:
        if re.fullmatch(r"[a-z]+", term):
            pattern = re.compile(r"\b%s\b" % re.escape(term), re.IGNORECASE)
        else:
            pattern = re.compile(r"(?<![\w\-])%s(?![\w\-])" % re.escape(term))
        per_file = Counter()
        for f in files:
            if f.area in NOT_MACHINERY or third_party(f) or historical(f):
                continue
            text = f.read()
            if text:
                n = len(pattern.findall(text))
                if n:
                    per_file[f.shown] = n
        found[term] = per_file
    return found


def orphans(files):
    mentioned_by = defaultdict(set)
    for f in files:
        text = f.read()
        if not text:
            continue
        for name in RE_FILENAME.findall(text):
            mentioned_by[name.lower().split("/")[-1]].add(f.shown)
        for m in RE_WIKILINK.finditer(text):
            leaf = m.group(1).strip().split("/")[-1].lower()
            mentioned_by[leaf].add(f.shown)
            mentioned_by[leaf + ".md"].add(f.shown)
        for m in RE_MDLINK.finditer(text):
            leaf = urllib.parse.unquote(m.group(1).split("#")[0]).split("/")[-1].lower()
            mentioned_by[leaf].add(f.shown)
    out = []
    for f in files:
        name = Path(f.rel).name.lower()
        if (f.private or f.link or f.area in NOT_MACHINERY or name in ENTRY_NAMES
                or not name.endswith(TEXT_EXT) or f.rel.startswith((".", "interface/"))
                or "/." in "/" + f.rel or historical(f)):
            continue
        if f.area == "projects" and not name.endswith(".md"):
            continue
        keys = {name, without_prefix(name)}
        if name.endswith(".md"):
            keys.add(name[:-3])
        if not any(mentioned_by[k] - {f.shown} for k in keys):
            out.append(f)
    return out


def references(files, names):
    """For each name, the files that mention it: live ones, and apart, the historical ones."""
    found = {}
    for name in names:
        target = name.rstrip("/")
        live, past = Counter(), Counter()
        for f in files:
            if f.shown == target or f.shown.endswith("/" + target) or "/%s/" % target in "/" + f.shown:
                continue                      # the thing itself, or a file inside it
            text = f.read()
            n = text.count(name) if text else 0
            if n:
                (past if historical(f) else live)[f.shown] = n
        found[name] = (live, past)
    return found


def duplicates(files):
    """Identical files. Only files that share a size with another are hashed at all."""
    by_size = defaultdict(list)
    for f in files:
        if not (f.private or f.link or not f.exists or f.size < MIN_DUP):
            by_size[f.size].append(f)
    by_hash = defaultdict(list)
    for same in by_size.values():
        if len(same) < 2:
            continue
        for f in same:
            digest = hashlib.sha256()
            with open(f.path, "rb") as handle:
                for chunk in iter(lambda: handle.read(1 << 20), b""):
                    digest.update(chunk)
            by_hash[digest.hexdigest()].append(f)
    groups = [g for g in by_hash.values() if len(g) > 1]
    return sorted(groups, key=lambda g: -g[0].size * (len(g) - 1))


def kb(n):
    return "%.1f" % (n / 1024)


# ------------------------------------------------------------------ the move's coverage (5.2)

FATES_TABLES = {"## The vault, tracked": "NEXUS/", "## Aevifex, tracked": "", "## Outside git": ""}


def fates_rows(fates):
    """FATES.md's rows, each a path from the workspace's root and its fate, with where it goes when
    its table says; a folder's ends in `/`. The vault's table is written from the vault; a row that
    starts with `~` lies outside the workspace, and the walk never reaches it. Two rows that give one
    path two fates are returned apart: the move could not know which to follow."""
    rows, clashes, prefix, head = {}, [], None, []
    for line in Path(fates).read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            prefix, head = FATES_TABLES.get(line.strip()), []
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if prefix is not None and line.startswith("| Path |"):
            head = cells
        if prefix is None or not line.startswith("| `"):
            continue
        m = re.fullmatch(r"`([^`]+)`", cells[0])
        if not m or m.group(1).startswith("~"):
            continue
        to = cells[head.index("To")].strip("` ") if "To" in head and head.index("To") < len(cells) else ""
        if to:  # written from the table's root, or into Aevifex as "Aevifex `path`"
            to = to[len("Aevifex"):].strip("` ") if to.startswith("Aevifex ") else prefix + to
        fate = (cells[1] if len(cells) > 1 else "") + (" to `%s`" % to if to else "")
        key = unicodedata.normalize("NFC", prefix + m.group(1))  # a name's accents, written one way
        if key in rows and rows[key] != fate:
            clashes.append((key, rows[key], fate))
        rows.setdefault(key, fate)
    return rows, clashes


def shut_place(rel, private=()):
    """A path never opened nor listed, as the lint keeps it: the catalogue's never-read folders and
    names wherever they sit (a security, `Config`, finance or life folder, the denylist, an `.env`),
    `.smart-env`, the audit's final set, and the paths MAP.md lists as private."""
    r = rel[len("NEXUS/"):] if rel.startswith("NEXUS/") else rel
    parts = [x for x in r.strip("/").split("/") if x not in ("", ".", "..")]
    if not parts:
        return False
    if any(catalogue.private_folder(x) or x.casefold() == ".smart-env" for x in parts) or catalogue.final_set(parts):
        return True
    name = parts[-1].casefold()
    if name in catalogue.NEVER_NAMES or name.startswith(".env") or name.split(".")[0] == "denylist":
        return True
    low = "/" + "/".join(x.casefold() for x in parts) + "/"
    if any(low.startswith("/" + x.casefold().strip("/") + "/") for x in catalogue.NEVER_PREFIXES):
        return True
    return any(low.startswith("/" + x.casefold().strip("/") + "/") for x in private)


def coverage(workspace, rows, private=(), listdir=os.listdir):
    """Walk the workspace: (paths under a row, files and whole folders; paths without one; the
    parents of shut places without one; the rows that match nothing on disk)."""
    below = lambda key: any(r != key and r.startswith(key) for r in rows)
    seen, none, shut = Counter(), [], []

    def visit(full, rel):
        try:
            names = sorted(listdir(full))
        except OSError as e:
            none.append("%s (it could not be listed: %s)" % (rel or "./", e.strerror))
            return
        for name in names:
            if name == ".git":
                continue  # a repository's own store: the move does not carry it
            path = os.path.join(full, name)
            folder = os.path.isdir(path) and not os.path.islink(path)
            key = unicodedata.normalize("NFC", rel + name) + ("/" if folder else "")
            if key in rows or (not folder and key + "/" in rows):  # a link to a folder may be written as one
                seen["folders" if folder else "files"] += 1
            elif shut_place(key, private):
                shut.append(rel or "./")
            elif folder and below(key):
                visit(path, key)
            else:
                none.append(key)

    visit(str(workspace), "")
    stale = sorted(r for r in rows if not os.path.lexists(os.path.join(str(workspace), r.rstrip("/"))))
    return seen, none, sorted(set(shut)), stale


def run_coverage(workspace, fates):
    """Print the workspace's coverage by the list, and return the exit status."""
    workspace = Path(workspace).resolve()
    if not Path(fates).is_file():
        print("No list at %s (--fates)." % fates)
        return 2
    if not (workspace / "NEXUS").is_dir():
        print("No vault at %s: --workspace is the folder that holds NEXUS/." % (workspace / "NEXUS"))
        return 2
    rows, clashes = fates_rows(fates)
    if not rows:
        print("%s holds no row under its three tables. Stopped." % fates)
        return 2
    map_file = workspace / "NEXUS" / "MAP.md"
    private = private_listed(map_file) if map_file.is_file() else []
    seen, none, shut, stale = coverage(workspace, rows, private)
    print("The move's coverage of %s, by %s: %d rows." % (workspace, fates, len(rows)))
    print("Under a row: %d files, and %d folders taken whole with what they hold."
          % (seen["files"], seen["folders"]))
    if not private:
        print("No private paths in the vault's MAP.md: only the names keep shut what is shut.")
    if none:
        print("Without a row (%d):" % len(none))
        for p in none:
            print("  " + p)
    for parent in shut:
        print("A shut place without a row, in `%s`: its name is not said; the owner gives it its row." % parent)
    for key, one, other in clashes:
        print("Two rows give `%s` two fates: %s, and %s." % (key, one, other))
    if stale:
        print("Rows that match nothing on disk (%d), for the move to know:" % len(stale))
        for r in stale:
            print("  %s (%s)" % (r, rows[r]))
    if none or shut or clashes:
        print("Not covered: paths without a row, %d; shut places without one, %d; paths with two fates, %d."
              % (len(none), len(shut), len(clashes)))
        return 1
    print("Every path has its row.")
    return 0


def selftest():
    """Plant a file and a folder with no row, and a shut place with and without one, beside a table
    that covers the rest; every folder the walk lists is recorded, so opening a shut one fails it."""
    failed, listed, ran = [], [], []

    def check(cond, what):
        print(("ok   " if cond else "FAIL ") + what)
        ran.append(what)
        if not cond:
            failed.append(what)

    table = ("# FATES\n\n## The vault, tracked\n\n| Path | Fate |\n|---|---|\n| `notes/` | moved |\n"
             "| `PINNED.md` | rewritten |\n| `gone.md` | boxed |\n\n## Aevifex, tracked\n\n| Path | Fate |\n"
             "|---|---|\n| `tools/` | kept |\n| `README.md` | kept |\n| `FATES.md` | kept |\n\n## Outside git\n\n"
             "| Path | Fate |\n|---|---|\n| `NEXUS/Finance/` | boxed |\n| `~/elsewhere/` | kept |\n")
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp)

        def plant(rel, text="x"):
            (ws / rel).parent.mkdir(parents=True, exist_ok=True)
            (ws / rel).write_text(text, encoding="utf-8")

        def lister(path):
            listed.append(os.path.relpath(path, ws))
            return os.listdir(path)

        for rel in ("README.md", "tools/a.py", "tools/__pycache__/a.pyc", "NEXUS/PINNED.md", "NEXUS/notes/x.md",
                    "NEXUS/notes/deep/y.md", "NEXUS/Finance/secret.md", "NEXUS/.git/HEAD"):
            plant(rel)
        plant("FATES.md", table)
        rows, clashes = fates_rows(ws / "FATES.md")
        check("NEXUS/notes/" in rows and "README.md" in rows and "~/elsewhere/" not in rows and not clashes,
              "reads the three tables, the vault's from the vault, and leaves out what lies outside")
        plant("clash.md", table + "| `NEXUS/notes/` | boxed |\n| `NEXUS/Finance/` | boxed |\n")
        check([c[0] for c in fates_rows(ws / "clash.md")[1]] == ["NEXUS/notes/"],
              "finds a path two rows give two fates, and not one they give the same")
        os.remove(ws / "clash.md")
        seen, none, shut, stale = coverage(ws, rows, listdir=lister)
        check(not none and not shut, "passes on a table that covers every path: %s %s" % (none, shut))
        check(stale == ["NEXUS/gone.md"], "lists a row that matches nothing, without failing: %s" % stale)
        check(seen["folders"] == 3, "takes a ruled folder whole, the shut one with its row among them: %s" % dict(seen))
        plant("NEXUS/planted.md")
        plant("NEXUS/loose/inner/z.md")
        seen, none, shut, stale = coverage(ws, rows, listdir=lister)
        check(none == ["NEXUS/loose/", "NEXUS/planted.md"],
              "fails on a planted file, and names a folder without a row whole: %s" % none)
        plant("NEXUS/config/keys.md")
        plant("NEXUS/Finance-2027.md")
        seen, none, shut, stale = coverage(ws, rows, listdir=lister)
        check(shut == ["NEXUS/"] and not any("config" in x or "Finance-2027" in x for x in none),
              "names a shut place without a row by its parent alone: %s %s" % (shut, none))
        check(not any(x.casefold().startswith(("nexus/finance", "nexus/config", "nexus/.git", "nexus/loose"))
                      for x in listed), "never lists a shut place, a repository's store or a folder without a row: %s"
              % sorted(set(listed)))
        check(shut_place("NEXUS/audit/cases/final/x.yaml") and shut_place("NEXUS/.smart-env/")
              and shut_place("NEXUS/99_SYSTEM/denylist.txt") and shut_place(".env.local")
              and not shut_place("NEXUS/notes/x.md"), "keeps shut what the lint keeps shut")
    print("selftest: %d passed, %d failed" % (len(ran) - len(failed), len(failed)))
    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(WORKSPACE / "inventory"), help="report folder")
    parser.add_argument("--term", action="append", default=[], help="a retired term (repeatable)")
    parser.add_argument("--refs", nargs="+", default=[], metavar="NAME",
                        help="names whose mentions to list, in refs.md")
    parser.add_argument("--fates", default=None, help="the move's list, FATES.md: check its coverage instead")
    parser.add_argument("--workspace", default=str(WORKSPACE), help="the workspace's root, which holds NEXUS/")
    parser.add_argument("--selftest", action="store_true", help="test the coverage on planted paths")
    args = parser.parse_args()
    if args.selftest:
        sys.exit(selftest())
    if args.fates:
        sys.exit(run_coverage(args.workspace, args.fates))
    out = Path(args.out)
    if out.resolve() == VAULT.resolve() or VAULT.resolve() in out.resolve().parents:
        sys.exit("The report cannot go inside the vault. Choose another --out.")

    private = private_paths(VAULT / "MAP.md")
    files = collect(private)
    names, ignored = disk_names(private)
    boxed = boxes()
    wikis, mdlinks, cited, into_box = broken_links(files, names, boxed)
    terms = retired_terms(files, args.term)
    lonely = orphans(files)
    dups = duplicates(files)
    refs = references(files, args.refs)

    public = [f for f in files if not f.private]
    hidden = [f for f in files if f.private]
    by_area = defaultdict(lambda: [0, 0])
    for f in public:
        by_area[f.area][0] += 1
        by_area[f.area][1] += f.size
    when = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    md = ["# Inventory, %s" % when, "",
          "Read-only pass of `tools/inventory.py` over %d tracked files. Private paths from "
          "`NEXUS/MAP.md`: %d files, %s KB, counted and never opened. Every finding is in "
          "`inventory.json`; this page shows the counts and the first of each list." % (
              len(files), len(hidden), kb(sum(f.size for f in hidden))), ""]

    md += ["## 1. Sizes", "", "| Area | Files | KB |", "|---|---|---|"]
    for area, (n, size) in sorted(by_area.items(), key=lambda kv: -kv[1][1]):
        md.append("| %s | %d | %s |" % (area, n, kb(size)))
    md += ["", "Largest files:", "", "| File | KB |", "|---|---|"]
    for f in sorted(public, key=lambda f: -f.size)[:25]:
        md.append("| `%s` | %s |" % (f.shown, kb(f.size)))
    md += ["", "Vault folders git ignores (on disk only):", "", "| Folder | MB |", "|---|---|"]
    for top, size in sorted(ignored.items(), key=lambda kv: -kv[1]):
        md.append("| %s | %.1f |" % (top, size / 1048576))

    md += ["", "## 2. Broken links", "",
           "%d wikilinks, %d markdown links and %d cited paths point nowhere." % (
               len(wikis), len(mdlinks), len(cited)), ""]
    for title, items in (("Wikilinks", wikis), ("Markdown links", mdlinks), ("Cited paths", cited)):
        if not items:
            continue
        per_area = Counter(area_of("workspace" if not s.startswith("NEXUS/") else "vault",
                                   s[len("NEXUS/"):] if s.startswith("NEXUS/") else s) for s, _ in items)
        md.append("%s, by area: %s." % (title, ", ".join("%s %d" % kv for kv in per_area.most_common())))
        per_file = Counter(s for s, _ in items)
        md.append("Files with the most: %s." % ", ".join("`%s` (%d)" % kv for kv in per_file.most_common(8)))
        md.append("")
    md.append("%d more links and cited paths point to what the move has boxed (%d paths in "
              "`NEXUS/91_ARCHIVE/INDEX.md`). They are not broken: each marks a file for its own "
              "room." % (len(into_box), len(boxed)))
    if into_box:
        per_file = Counter(s for s, _ in into_box)
        md.append("By file: %s." % ", ".join("`%s` (%d)" % kv for kv in per_file.most_common(12)))
    md.append("")

    md += ["## 3. Retired terms", ""]
    if not terms:
        md.append("No terms given (`--term`).")
    else:
        md += ["| Term | Files | Mentions | Most in |", "|---|---|---|---|"]
        for term, per_file in terms.items():
            md.append("| %s | %d | %d | %s |" % (term, len(per_file), sum(per_file.values()),
                      ", ".join("`%s` (%d)" % kv for kv in per_file.most_common(4))))

    md += ["", "## 4. Files nothing points to", "",
           "%d of the system's own files are named by no other file." % len(lonely), ""]
    per_area = Counter(f.area for f in lonely)
    md.append("By area: %s." % ", ".join("%s %d" % kv for kv in per_area.most_common()))
    md += ["", "| File | KB |", "|---|---|"]
    for f in sorted(lonely, key=lambda f: -f.size)[:40]:
        md.append("| `%s` | %s |" % (f.shown, kb(f.size)))

    md += ["", "## 5. Duplicates", "",
           "%d groups of identical files (at least %d bytes each)." % (len(dups), MIN_DUP), "",
           "| Copies | KB each | Files |", "|---|---|---|"]
    for g in dups[:25]:
        md.append("| %d | %s | %s |" % (len(g), kb(g[0].size), " · ".join("`%s`" % f.shown for f in g)))
    md.append("")

    data = {
        "when": when, "files": len(files), "private_files": len(hidden),
        "private_bytes": sum(f.size for f in hidden),
        "sizes": {a: {"files": n, "bytes": s} for a, (n, s) in by_area.items()},
        "largest": [[f.shown, f.size] for f in sorted(public, key=lambda f: -f.size)[:200]],
        "ignored_on_disk": dict(ignored),
        "broken_wikilinks": wikis, "broken_markdown_links": mdlinks, "missing_cited_paths": cited,
        "boxed": sorted(boxed), "pointers_to_boxes": into_box,
        "retired_terms": {t: dict(c) for t, c in terms.items()},
        "orphans": [[f.shown, f.size] for f in lonely],
        "duplicates": [[f.shown for f in g] for g in dups],
        "references": {n: {"live": dict(l), "historical": dict(p)} for n, (l, p) in refs.items()},
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "inventory.md").write_text("\n".join(md), encoding="utf-8")
    (out / "inventory.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    if refs:
        lines = ["# References, %s" % when, "",
                 "Which files mention each name. Live files first; the historical ones (logs, the "
                 "archive, old versions) are listed apart. Private paths are never read.", ""]
        for name, (live, past) in refs.items():
            lines += ["## `%s`: %d live, %d historical" % (name, len(live), len(past)), ""]
            if live:
                lines.append("Live: " + " · ".join("`%s` (%d)" % kv for kv in live.most_common()))
            if past:
                lines.append("Historical: " + " · ".join("`%s` (%d)" % kv for kv in past.most_common()))
            lines.append("")
        (out / "refs.md").write_text("\n".join(lines), encoding="utf-8")
        print("References written to %s." % (out / "refs.md"))
    print("Inventory written to %s (inventory.md and inventory.json)." % out)
    print("%d files; %d broken wikilinks, %d markdown links, %d cited paths; %d pointers to boxes; "
          "%d retired-term mentions; %d orphans; %d duplicate groups."
          % (len(files), len(wikis), len(mdlinks), len(cited), len(into_box),
             sum(sum(c.values()) for c in terms.values()), len(lonely), len(dups)))


if __name__ == "__main__":
    main()
