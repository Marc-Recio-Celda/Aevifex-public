#!/usr/bin/env python3
"""The lint: what has made a standing file untrue, reported and never blocked (step 4.7).

    python3 tools/lint.py [--aevifex DIR] [--nexus DIR] [--only FAMILY,...] [--quiet | --keys | --list-waiting]
    python3 tools/lint.py --selftest

From Aevifex's root; the vault is ./NEXUS, or AEVIFEX_VAULT, or --nexus. It reads the house's
tree, so before the move it says it could not run.

What it runs, as they are, each with its own findings (FAMILY in brackets):
  [kinds]      every file has one kind (`kinds_check.py`, B3);
  [budget]     the entry files within their budgets (`budget_check.py`, B5);
  [decisions]  every decision log outside the templates and the archive keeps the block's form
               (`decisions_check.py`, B6); a resting project's log is declared waiting;
  [library]    the library's links (`library_check.py`, R13).
What it adds (RULES.md, "The checks"; KINDS.md, "Each kind's check"):
  [paths]      a markdown link, a wikilink or a path in backticks that leads nowhere; one that the
               rename map of TREE.md moved is reported with its place now; a path into the office
               that a finished plan's closing entry maps to `plans/` resolves (R3). A path is read
               from the file's folder, then from either repository's root; a file named without
               its folder is looked for beside the path named before it in its sentence, then
               anywhere; a command's arguments are read as paths. Not read as paths: a name KINDS.md
               gives a kind, or one said of a kind («an `observations.md`»); a file in git's history,
               `pre-house:AXIOMS.md`; a tool's or a run's own folder that starts with a dot; a path
               that climbs out of its repository, which depends on the machine;
  [terms]      a retired term, from the table under "Retired terms" in RULES.md (AX-38), in the
               standing files, and in Aevifex's code where its row's "Read in" says so; a file's
               report says how many times, so that one more is a new report;
  [sections]   a standing file's section cited by its number, `§n`, and not by its heading (AX-31):
               a `§n` belongs to the nearest file named before it in its sentence, or else to the
               file it is in, as `section-refs.sh` read it;
  [rules]      an old rule's id that resolves nowhere (AX-33): `AX-n`, bare or as `Aevifex:` or
               `NEXUS:`, through RULES.md's tables; inside a project, or as `<project>:AX-n`,
               through that project's own rules;
  [cards]      a card without a field or a section of its template, a card's name that does not
               follow from its Read date and its title line, and a later card of the same Work that
               does not name an earlier one in its Adds to (B8);
  [desk]       the desk's kinds lines and KINDS.md's "The lines for the desk" differ (B3);
  [version]    a version typed into a header, `> **Version:`, in Aevifex (release-cut).
  [keeper]     a scope of the keeper of the shut files with no review for 30 days, or none yet: the
               receipts `tools/keeper.py` leaves in the vault's index, `keeper-receipts.txt` (4.8).
  [names]      a name git tracks, in either repository, with a character other than ASCII letters,
               digits, `-`, `_` and `.`; a numbered folder of the vault out of its form, an area at the
               top and a category inside its area's range; two names in one folder that differ only by
               case (TREE.md, rules 2 and 4; step 4.2). Not read: the names the archive's boxes and the
               inbox's drafts hold, which keep theirs (R11, R4). A name's language is not read: English,
               as rule 4 asks, is the namer's to keep.

What it reads: the operative layer of the standing files and the pointers of both repositories, each
file's kind from KINDS.md; for [terms], Aevifex's code as well. Not: HTML comments, the why-comments
among them; fenced code; a section holding a comment that starts `<!-- old names`, which names old
paths, terms or rules on purpose, as TREE.md's rename map does; and, for [paths] alone, a section
holding one that starts `<!-- not paths`, whose names are patterns or files outside both
repositories (either comment placed before the first `##` marks the whole file). Nor records,
queues, plans and their papers, generated files, the knowledge notes and the domains' indexes (the
library's check reads their links), the reference domains, the sources, the inbox, the archive, or a
resting project. It never opens, and never names, a finance, security or `Config` folder, the
denylist, an `.env` file, a path MAP.md lists as private, or the audit's final set (a `final/`
folder in `cases/` or `results/`): without MAP.md's Private section it does not run.

What waits, listed and not reported: what a project's files hold while its cartridge waits for its
next plan (`projects_check.py`); and each line of `00-09_System/00_Index/lint-waiting.txt`, written
`waits for <the step or plan that clears it>: <FAMILY> <the report's key>`, the key as --keys prints
it, each report a line with a `?` for its step; or `waits for <step>: file <path>`, for every report
on a file whose fate that step decides, such as a file that goes to the box. A line matches only its
own report, so a new one is never swallowed; a line that no longer occurs is counted, and
--list-waiting prints the list without them, so that writing it again prunes it. A line is written
by whoever decides that the report waits, and names the step that will clear it.

Exit status: 0 when nothing is reported; 1 when something is, which is a report, never a block
(RULES.md); 2 when anything could not run, one of the checks it runs included, which is never a
pass. --selftest plants each family's fault beside a control, the waiting, the shut paths and each
way it cannot run, and exits 0 only if each comes out as itself.

Why it exists: the rebuild's step 4.7 (NEXUS/90_Office/blueprint.md), drawn with the owner on
2026-10-05: "confirmed by owner", and green on the mock as «Nada fuera de lo que espera
(Recomendado)». It takes in `section-refs.sh`, `retired-check.sh` and coherence.py's paths
(RULES.md, "What depends on the old rules").
"""
import argparse
import datetime
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
import urllib.parse
from collections import defaultdict
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import catalogue  # noqa: E402  one source for what is never read: its folders and names, wherever they sit
import kinds_check  # noqa: E402  one source for what a file is: KINDS.md's tables
import projects_check  # noqa: E402  one source for which projects wait and which rest

KINDS = "00-09_System/03_Templates/KINDS.md"
POINTING = "00-09_System/00_Index/POINTING.md"
RULES = "00-09_System/00_Index/RULES.md"
TREE = "00-09_System/00_Index/TREE.md"
WAITING = "00-09_System/00_Index/lint-waiting.txt"
KEEPER_RECEIPTS = "00-09_System/00_Index/keeper-receipts.txt"  # one line per keeper review (tools/keeper.py, 4.8)
KEEPER_SCOPES = ("denylist", "keys", "config")
KEEPER_DAYS = 30
CARD = "00-09_System/03_Templates/card.md"
CARDS = ("00-09_System/04_Sources/cards/",)
MAP = "MAP.md"
DESK = "AGENTS.md"
OFFICE = "00-09_System/02_Office/"
TEMPLATES = "00-09_System/03_Templates/"
ARCHIVE = "00-09_System/09_Archive/"
NOT_READ = ("00-09_System/01_Inbox/", "00-09_System/04_Sources/", ARCHIVE, "10-19_", "20-29_", "30-39_")
ENTRY = {"AGENTS.md", "CLAUDE.md", "README.md"}
RULES_FILES = {"AGENTS.md", "CLAUDE.md"}
KNOWLEDGE = ("10-19_", "20-29_", "30-39_")
RUN = ("kinds", "budget", "decisions", "library")
OWN = ("paths", "terms", "sections", "rules", "cards", "desk", "version", "keeper", "names")
FAMILIES = RUN + OWN

CODE = (".py", ".sh")


class CouldNotRun(Exception):
    pass


def shut(rel, private=()):
    """A path the lint never opens and never names: the catalogue's never-read folders and names
    wherever they sit (a security, `Config` or finance folder, his life's, `.smart-env`, the denylist,
    an `.env`), the audit's final set, and a path MAP.md lists as private, however it is cited."""
    r = rel.strip()
    for pre in ("NEXUS/", "Aevifex:"):
        if r.startswith(pre):
            r = r[len(pre):]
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
    return any("/" + x.casefold() + "/" in low for x in private)


def git_env(root):
    """git's environment for one repository. A hook runs with GIT_INDEX_FILE set to the index being
    committed, relative to the hook's folder or absolute: kept only for the repository it belongs to,
    and git's other variables dropped, since the lint names each repository with -C."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    idx = os.environ.get("GIT_INDEX_FILE")
    if idx:
        try:
            out = subprocess.run(["git", "-C", str(root), "rev-parse", "--absolute-git-dir"], capture_output=True,
                                 env=env, text=True)
        except OSError as e:
            raise CouldNotRun(f"git could not start: {e}")
        gitdir = Path(out.stdout.strip()).resolve() if out.returncode == 0 else None
        where = Path(idx) if os.path.isabs(idx) else Path(os.getcwd()) / idx
        if gitdir and str(where.resolve()).startswith(str(gitdir) + os.sep):
            env["GIT_INDEX_FILE"] = str(where.resolve())
    return env


def git_files(root):
    """The paths git's index holds: never a walk of the working tree, which would list folders the
    lint must not open. A file not yet added is not read; at a commit, what is staged is."""
    try:
        out = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True, env=git_env(root))
    except OSError as e:
        raise CouldNotRun(f"git could not start: {e}")
    if out.returncode != 0:
        raise CouldNotRun(f"git ls-files failed in {root}: {out.stderr.decode().strip()}")
    return [p for p in out.stdout.decode("utf-8", "replace").split("\0") if p]


def private_paths(nexus):
    """The backticked paths under MAP.md's Private heading; without them the lint does not run."""
    path = Path(nexus) / MAP
    if not path.is_file():
        raise CouldNotRun(f"no {MAP} in the vault: it names the private paths the lint must not open")
    inside, found = False, []
    for line in path.read_text("utf-8").splitlines():
        if line.startswith("## "):
            inside = line[3:].strip().lower().startswith("private")
            continue
        if inside:
            found += [t.strip() for t in re.findall(r"`([^`]+)`", line)]
    found = [t.strip("/") for t in found if t and not t.startswith(".") and " " not in t and ("/" in t or "." in t)]
    if not found:
        raise CouldNotRun(f"{MAP} has no Private section naming paths: the lint does not read the "
                          "vault without knowing what not to open")
    return found


# ---------------------------------------------------------------------------- the operative layer

HEAD = re.compile(r"^(#{1,6})[ \t]+\S.*$", re.M)
COMMENT = re.compile(r"<!--.*?-->", re.S)
FENCE = re.compile(r"^[ \t]*(```|~~~)[^\n]*\n.*?^[ \t]*\1[^\n]*$", re.M | re.S)
OLD_NAMES = re.compile(r"^[ \t]*<!--\s*old names\b", re.I | re.M)  # on a line of its own: quoted, it is no marker
NOT_PATHS = re.compile(r"^[ \t]*<!--\s*not paths\b", re.I | re.M)


def marked_spans(text, marker, heads, inside):
    spans = []
    for m in marker.finditer(text):
        if inside(m.start()):
            continue
        above = [h for h in heads if h[0] < m.start()]
        if not above or above[-1][1] == 1:
            spans.append((0, len(text)))
            continue
        start, level = above[-1]
        end = next((h[0] for h in heads if h[0] > start and h[1] <= level), len(text))
        spans.append((start, end))
    return spans


def blank(text, spans):
    chars = list(text)
    for a, b in spans:
        for i in range(a, b):
            if chars[i] != "\n":
                chars[i] = " "
    return "".join(chars)


def operative(text, paths=False):
    """The text the lint reads, every line where it was: comments, fenced code and the sections
    that name the old on purpose blanked out, and, for [paths], the sections that name files
    elsewhere. Returns (text, number of sections marked)."""
    fences = [(m.start(), m.end()) for m in FENCE.finditer(text)]
    inside = lambda i: any(a <= i < b for a, b in fences)  # noqa: E731
    heads = [(m.start(), len(m.group(1))) for m in HEAD.finditer(text) if not inside(m.start())]
    old = marked_spans(text, OLD_NAMES, heads, inside)
    away = marked_spans(text, NOT_PATHS, heads, inside) if paths else []
    spans = fences + old + away + [(m.start(), m.end()) for m in COMMENT.finditer(text)]
    return blank(text, spans), len(old) + len(away)


def line_of(text, at):
    return text.count("\n", 0, at) + 1


# ---------------------------------------------------------------------------- the workspace

class Workspace:
    def __init__(self, aevifex, nexus):
        self.aev, self.nexus = Path(aevifex).resolve(), Path(nexus).resolve()
        for name, place in (("Aevifex", self.aev), ("the vault", self.nexus)):
            if not place.is_dir():
                raise CouldNotRun(f"{name} is not a folder: {place}")
        for rel in (KINDS, POINTING, RULES, TREE):
            if not (self.nexus / rel).is_file():
                raise CouldNotRun(f"no {rel} in the vault: the lint reads the house's tree, which arrives with the move")
        self.private = private_paths(self.nexus)
        self.rules = kinds_check.parse_kinds(str(self.nexus / KINDS))
        vault = git_files(self.nexus)
        aev = [p for p in git_files(self.aev) if not p.startswith("NEXUS/")]
        self.files = {"NEXUS": [p for p in vault if not shut(p, self.private)],
                      "Aevifex": [p for p in aev if not shut(p)]}
        self.ws = set("NEXUS/" + p for p in self.files["NEXUS"]) | set(self.files["Aevifex"])
        self.dirs = set()
        for p in self.ws:
            parts = p.split("/")
            for i in range(1, len(parts)):
                self.dirs.add("/".join(parts[:i]))
        self.names = {d.rsplit("/", 1)[-1] for d in self.dirs} | {p.rsplit("/", 1)[-1] for p in self.ws}
        self.all = self.ws | self.dirs
        self.kind = {}
        for repo, files in self.files.items():
            for p in files:
                if kinds_check.in_scope(repo, p):
                    self.kind[(repo, p)] = kinds_check.kind_of(repo, p, self.rules)[0]
        self.kind_names = {p.rstrip("/") for _, _, p in self.rules["name"] if not any(c in p for c in "*?[")}
        self.projects()
        self.moves = self.rename_map()
        self.closed = self.closing_maps()

    def full(self, repo, rel):
        return (self.nexus if repo == "NEXUS" else self.aev) / rel

    def ws_path(self, repo, rel):
        return ("NEXUS/" + rel) if repo == "NEXUS" else rel

    def read(self, repo, rel):
        if shut(rel, self.private if repo == "NEXUS" else ()):
            raise CouldNotRun("asked to open a shut path")  # never reached: shut paths are dropped
        return self.full(repo, rel).read_text("utf-8", errors="replace")

    def projects(self):
        """Every project's folder, which wait for their next plan and which rest, from projects_check,
        given the lint's own list of files so that it walks nothing."""
        try:
            _, waits, listing = projects_check.check(self.nexus, self.files["NEXUS"])
        except projects_check.CouldNotRun as e:
            raise CouldNotRun(f"the projects' check: {e}")

        def folder(home):
            return home[: -len("/nexus")] + "/" if home.endswith("/nexus") else home + "/"
        names, self.resting = {}, set()
        for item in listing:
            home, _, rest = item.partition(": ")
            m = re.search(r"`([^`]+)`", rest)
            names[folder(home)] = m.group(1) if m else home
            if re.search(r", (frozen|closed|archived)\b", rest):
                self.resting.add(folder(home))
        self.waiting_projects = {}
        for w in waits:
            f = folder(w.split(": ", 1)[0])
            self.waiting_projects[f] = names.get(f, f.rstrip("/").rsplit("/", 1)[-1])
        self.homes = sorted(names, key=len)

    def owner(self, rel):
        """The deepest project folder that holds a vault path, or None."""
        best = None
        for h in self.homes:
            if rel.startswith(h) and (best is None or len(h) > len(best)):
                best = h
        return best

    def rename_map(self):
        """(old, new) pairs from TREE.md's rename map: the first path in backticks of each cell."""
        moves, inside = [], False
        for line in (self.nexus / TREE).read_text("utf-8").splitlines():
            if line.startswith("## "):
                inside = line[3:].strip().lower().startswith("the rename map")
                continue
            if not inside or not line.startswith("|"):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) < 2:
                continue
            old = re.findall(r"`([^`]+)`", cells[0])
            new = re.match(r"^`([^`]+)`", cells[1])
            if old and "…" not in old[0] and "*" not in old[0]:
                gone = cells[1].strip() in ("—", "-")
                moves.append((old[0], new.group(1) if new else ("" if gone else None)))
        return moves

    def closing_maps(self):
        """Old office paths a finished plan's closing entry maps to `plans/` (R3): `old` → `new`."""
        pairs = {}
        for repo, rel in self.logs():
            text = self.read(repo, rel)
            for old, new in re.findall(r"`([^`\n]+)`\s*(?:→|->)\s*`([^`\n]+)`", text):
                o = old[len("NEXUS/"):] if old.startswith("NEXUS/") else old
                n = new[len("NEXUS/"):] if new.startswith("NEXUS/") else new
                if (o.startswith((OFFICE, "90_Office/")) and "/plans/" in "/" + n):
                    pairs[o.rstrip("/")] = n.rstrip("/")
        return pairs

    def logs(self):
        names = ("DECISIONS.md", "decisions.md", "Decision_Log.md")
        return [("NEXUS", p) for p in self.files["NEXUS"] if p.rsplit("/", 1)[-1] in names
                and not p.startswith((TEMPLATES, ARCHIVE))]

    def readable(self, repo, rel):
        """Whether the lint reads a file's operative layer: a standing file or a pointer, in scope."""
        if not rel.endswith(".md") or self.kind.get((repo, rel)) not in ("Standing", "Pointer"):
            return False
        if repo == "NEXUS":
            name = rel.rsplit("/", 1)[-1]
            if rel.startswith(NOT_READ) and name not in (RULES_FILES if rel.startswith(KNOWLEDGE) else ENTRY):
                return False
            if rel.startswith(OFFICE) and rel.count("/") > 2 and self.kind[(repo, rel)] != "Pointer":
                return False  # a plan's papers
            home = self.owner(rel)
            if home and home in self.resting:
                return False
            if rel.startswith("40-49_Projects/") and name not in ENTRY and "/nexus/" not in "/" + rel:
                return False  # a project's own work beside its cartridge, his career's papers among them
        return True

    def exists(self, cand):
        cand = os.path.normpath(cand).replace(os.sep, "/").strip("/")
        if cand in ("", "."):
            return True
        if cand.startswith("../"):
            return False
        if cand in self.ws or cand in self.dirs:
            return True
        disk = (self.nexus / cand[len("NEXUS/"):]) if cand.startswith("NEXUS/") else (self.aev / cand)
        return disk.exists()


# ---------------------------------------------------------------------------- [paths]

MDLINK = re.compile(r"!?\[[^\]\n]*\]\((<[^>\n]+>|[^)\s]+)(?:\s+\"[^\"\n]*\")?\)")
WIKI = re.compile(r"\[\[([^\]|#\n]+)((?:#[^\]|\n]*)?)(?:\|[^\]\n]*)?\]\]")
TICK = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")
EXT = re.compile(r"\.(md|py|sh|ya?ml|toml|json|jsonl|txt|tsv|csv|js|html|ipynb|pdf)$", re.I)
NOT_PATH = re.compile(r"[<>*{}$|\[\]?…\\]|\.\.\.|://|^[-~=@#!+]|^/|\s-|^\.{1,2}/?$|^www\.|^\.[A-Za-z0-9]+$")


COMMANDS = {"python3", "python", "bash", "sh", "git", "node", "cat", "less", "open", "uv", "pytest", "source"}
GENERIC = re.compile(r"\b(?:an?|any|each|every|its|their|his|her|no|one)\s+(?:[\w-]+'s\s+)?(?:own\s+)?$", re.I)
REV_PATH = re.compile(r"^(?!Aevifex:|NEXUS:)[\w.-]+:(?!//)\S")  # `pre-house:AXIOMS.md`, a file in git's history


def is_path(t, ws):
    """Whether a token in backticks reads as a path of the workspace."""
    if NOT_PATH.search(t) or t.count("`") or REV_PATH.match(t):
        return False
    if " " in t and not EXT.search(t):
        return False
    if EXT.search(t):
        return True
    if "/" not in t:
        return False
    body = t
    for pre in ("NEXUS/", "Aevifex:", "./", "../"):
        while body.startswith(pre):
            body = body[len(pre):]
    first = body.split("/")[0]
    return t.startswith(("NEXUS/", "Aevifex:")) or first in ws.names or any(
        o.split("/")[0] == first for o, _ in ws.moves)


def leaves_repo(repo, rel, target):
    """A relative path that climbs out of its file's repository."""
    if not target.startswith("../"):
        return False
    here = os.path.dirname(("NEXUS/" + rel) if repo == "NEXUS" else rel)
    where = os.path.normpath(os.path.join(here, target)).replace(os.sep, "/")
    return where.startswith("../") or (repo == "NEXUS" and not where.startswith("NEXUS/"))


BASES = ("00-09_System/", "00-09_System/02_Office/", "40-49_Projects/", "10-19_Data-science/",
         "20-29_Other-domains/", "30-39_Study/")  # the vault's areas and the office, from which the house writes paths


def candidates(repo, rel, target):
    """Where a target may be, as workspace paths: by the file's folder, from either root, then from
    the vault's areas and its office (`03_Templates/card.md`, `blueprint/now.md`); never by its tail
    found elsewhere, in a box or a plan's papers."""
    here = os.path.dirname(("NEXUS/" + rel) if repo == "NEXUS" else rel)
    t = target
    if t.startswith("Aevifex:"):
        return [t[len("Aevifex:"):]]
    out = [os.path.join(here, t)]
    if t.startswith("NEXUS/"):
        out.append(t)
    else:
        out += [t, "NEXUS/" + t] + ["NEXUS/" + b + t for b in BASES]
    return out


def moved(ws, target):
    t = target[len("NEXUS/"):] if target.startswith("NEXUS/") else target
    t = t.strip("/")
    best = None
    for old, new in ws.moves:
        o = old.strip("/")
        if t == o or t.startswith(o + "/"):
            if best is None or len(o) > len(best[0]):
                best = (o, new, old.endswith("/"))
    if not best:
        return None
    o, new, folder = best
    if new == "":
        return "gone with the move (TREE.md's map)"
    if new is None:
        return f"TREE.md's map gives its fate, in the row for `{o}`"
    rest = t[len(o):]
    if not rest and not folder and new.endswith("/"):
        rest = "/" + o.rsplit("/", 1)[-1]  # a file moved into a folder keeps its name
    return f"moved by TREE.md's map: now `{new.rstrip('/') + rest if new.endswith('/') else new}`"


def by_closing(ws, target):
    t = target[len("NEXUS/"):] if target.startswith("NEXUS/") else target
    t = t.strip("/")
    for old, new in ws.closed.items():
        if t == old or t.startswith(old + "/"):
            return ws.exists("NEXUS/" + new + t[len(old):])
    return False


def wiki_index(ws):
    names = defaultdict(set)
    for p in ws.files["NEXUS"]:
        base = p.rsplit("/", 1)[-1]
        stem = base[:-3] if base.endswith(".md") else base
        names[stem.lower()].add(p)
        names[base.lower()].add(p)
        names[(p[:-3] if p.endswith(".md") else p).lower()].add(p)
    return names


def aliases(ws):
    """The knowledge notes' aliases, from their frontmatter alone: nothing else is opened for them."""
    out = set()
    for p in ws.files["NEXUS"]:
        if not p.endswith(".md") or not p.startswith(("10-19_", "20-29_")):
            continue
        try:
            head = ws.read("NEXUS", p)[:2000]
        except OSError:
            continue
        m = re.match(r"---\n(.*?)\n---", head, re.S)
        if not m:
            continue
        block = re.search(r"^aliases:\s*(.*(?:\n[ \t]+-.*)*)", m.group(1), re.M)
        if block:
            for a in re.findall(r"[-\[,]\s*[\"']?([^\"',\]\n]+?)[\"']?\s*(?=,|\]|\n|$)", block.group(1)):
                out.add(a.strip().lower())
    return out


def check_paths(ws, repo, rel, text, report):
    for m in MDLINK.finditer(text):
        target = m.group(1).strip("<>")
        if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) and not target.startswith("Aevifex:"):
            if target.startswith("file://") and "/Aevifex/" in target:
                target = target.split("/Aevifex/", 1)[1]
            else:
                continue
        if target.startswith("#"):
            continue
        target = urllib.parse.unquote(target.split("#")[0].split("?")[0])
        if target.startswith("/"):
            if "/Aevifex/" not in target:
                continue
            target = target.split("/Aevifex/", 1)[1]
        if not target or shut(target, ws.private):
            continue
        if not any(ws.exists(c) for c in candidates(repo, rel, target)) and not by_closing(ws, target):
            report("paths", repo, rel, line_of(text, m.start()), f"a link to nothing, ({target})", moved(ws, target))
    for m in WIKI.finditer(text):
        target = m.group(1).strip()
        if shut(target, ws.private) or "<" in target:
            continue
        key = target.lower()
        if key.endswith(".md"):
            key = key[:-3]
        if key in ws.wiki or key + ".md" in ws.wiki:
            continue
        if ws.alias is None:
            ws.alias = aliases(ws)
        if key in ws.alias:
            continue
        report("paths", repo, rel, line_of(text, m.start()), f"a wikilink to nothing, [[{target}]]", None)
    bounds = [b.end() for b in SEC_BOUND.finditer(text)]
    last_path = []  # (where it ends, the path), for a bare name that follows one in its sentence
    for m in TICK.finditer(text):
        raw = m.group(1).strip()
        words_ = raw.split()
        tokens = [w.rstrip(".,;:") for w in words_[1:]] if len(words_) > 1 and words_[0] in COMMANDS else [raw.rstrip(".,;:")]
        for token in tokens:
            if token and "/" in token and not NOT_PATH.search(token):
                last_path.append((m.end(), token))
            if not token or not is_path(token, ws) or shut(token, ws.private):
                continue
            if GENERIC.search(text[max(0, m.start() - 40):m.start()]) or ("/" not in token and token in ws.kind_names):
                continue  # «an `observations.md`», «each project's `nexus/plan.md`», a name KINDS.md gives a kind
            if leaves_repo(repo, rel, token):
                continue  # `../Aevifex/AGENTS.md` from the vault: where it leads depends on the machine
            if token.startswith(".") and "/" in token and token.split("/")[0] not in ws.names:
                continue  # `.audit-inputs/x.md`, `.vscode/…`: a tool's or a run's own folder, not the house's
            if any(ws.exists(c) for c in candidates(repo, rel, token)):
                continue
            bare = token
            for pre in ("NEXUS/", "Aevifex:", "./"):
                if bare.startswith(pre):
                    bare = bare[len(pre):]
            bare = bare.strip("/")
            if bare:
                floor = max([b for b in bounds if b <= m.start()], default=0)
                before = [pth for end, pth in last_path if floor <= end < m.start()]
                if before:
                    base = before[-1] if before[-1].endswith("/") else os.path.dirname(before[-1]) + "/"
                    beside = base + bare
                    if shut(beside, ws.private) or any(ws.exists(c) for c in candidates(repo, rel, beside)):
                        continue  # «`a/b.md` and `c.md`»: c.md beside b.md
                    if not any(ws.exists(c) for c in candidates(repo, rel, base)) and not moved(ws, base):
                        continue  # beside a folder that is not in the workspace, such as a run's inputs
            if bare and "/" not in bare and bare in ws.names:
                continue  # a name the file gives without its folder, found where it lives
            if by_closing(ws, token):
                continue
            report("paths", repo, rel, line_of(text, m.start()), f"`{token}` leads nowhere", moved(ws, token))


# ---------------------------------------------------------------------------- [terms]

def retired_terms(ws):
    """The table under RULES.md's heading "Retired terms": (term, pattern, retired by, instead)."""
    terms, inside, header = [], False, None
    for line in (ws.nexus / RULES).read_text("utf-8").splitlines():
        if line.startswith("## "):
            inside = line[3:].strip().lower().startswith("retired terms")
            continue
        if not inside or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if header is None:
            header = [c.lower() for c in cells]
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        row = dict(zip(header, cells))
        pat = re.findall(r"`([^`]+)`", row.get("its pattern", ""))
        if not pat:
            raise CouldNotRun(f"RULES.md, Retired terms: a row without its pattern in backticks: {line[:80]}")
        try:
            rx = re.compile(pat[0])
        except re.error as e:
            raise CouldNotRun(f"RULES.md, Retired terms: a pattern that does not compile, `{pat[0]}`: {e}")
        where = row.get("read in", "standing files").lower()
        terms.append((row.get("term", pat[0]), rx, row.get("retired by", ""), row.get("instead", ""), "code" in where))
    if not terms:
        raise CouldNotRun("RULES.md has no table of retired terms under a heading \"Retired terms\"")
    return terms


def check_terms(ws, repo, rel, text, report, code=False):
    for term, rx, by, instead, in_code in ws.terms:
        if code and not in_code:
            continue
        hits = list(rx.finditer(text))
        for m in hits:
            report("terms", repo, rel, line_of(text, m.start()),
                   f"the retired term «{term}», {len(hits)} time{'s' if len(hits) > 1 else ''}",
                   f"retired by {by}; instead: {instead}" if instead else f"retired by {by}")


# ---------------------------------------------------------------------------- [sections]

SEC_NAMED = re.compile(
    r"(?:`([A-Za-z][\w.-]*:)?((?:[\w.-]+/)*)([A-Za-z_][A-Za-z0-9_.-]*?)(?:\.md)?/?`"
    r"|(?<![`/\w])([A-Za-z_][A-Za-z0-9_-]*\.md))")
SEC_RUN = re.compile(r"§(\d+[a-z]?)")
SEC_ID = re.compile(r"^(?:[A-Z]{1,3}-?\d+[a-z]?|[A-Z]{1,2}\d+)$")
SEC_BOUND = re.compile(r"\.\s|\n\s*\n|\|")


def section_target(ws, repo, rel, name, folders=""):
    """The file a §n's target names: by its path when it gives one, a skill's SKILL.md, or a file by
    its name; None if none."""
    if name is None:
        return (repo, rel)
    if folders and folders != "skills/":
        for c in candidates(repo, rel, folders + name + ".md") + candidates(repo, rel, folders + name + "/SKILL.md"):
            c = os.path.normpath(c).replace(os.sep, "/")
            if c in ws.ws:
                return ("NEXUS", c[len("NEXUS/"):]) if c.startswith("NEXUS/") else ("Aevifex", c)
        return None
    for r, files in ws.files.items():
        for p in files:
            if p.endswith(f"skills/{name}/SKILL.md") or p.endswith(f"/{name}/SKILL.md"):
                return (r, p)
    base = name if name.endswith(".md") else name + ".md"
    here = [(r, p) for r, files in ws.files.items() for p in files if p.rsplit("/", 1)[-1] == base]
    if not here:
        return None
    same = [x for x in here if x[0] == repo]
    return (same or here)[0]


def check_sections(ws, repo, rel, text, report):
    names = [(m.start(), m.group(3) or m.group(4), m.group(1), m.group(2) or "") for m in SEC_NAMED.finditer(text)]
    names = [(i, n, s, d) for i, n, s, d in names if not SEC_ID.match(n)]
    bounds = [m.end() for m in SEC_BOUND.finditer(text)]
    for m in SEC_RUN.finditer(text):
        at = m.start()
        floor = max([b for b in bounds if b <= at], default=0)
        near = [(n, s, d) for i, n, s, d in names if floor <= i < at]
        if near and near[-1][1] and near[-1][1][:-1] not in ("Aevifex", "NEXUS"):
            continue  # `pre-house:METHOD.md` §2: a file in git's history, which never changes
        name, folders = (near[-1][0], near[-1][2]) if near else (None, "")
        if near and near[-1][1] == "Aevifex:":
            folders = folders or ""
        target = section_target(ws, repo, rel, name, folders)
        shown = name if (target and target[1].endswith("/SKILL.md")) or not target else target[1].rsplit("/", 1)[-1]
        if target is None:
            report("sections", repo, rel, line_of(text, at), f"`{shown}` §{m.group(1)}, a file the lint cannot find", None)
        elif ws.kind.get(target) == "Standing":
            report("sections", repo, rel, line_of(text, at), f"`{shown}` §{m.group(1)}, a standing file's section by its number",
                   "cite the section by its heading")


# ---------------------------------------------------------------------------- [rules]

AX_SCOPED = re.compile(r"(?<![\w-])([A-Za-z][\w.-]*):AX-(\d+)\b")
AX_BARE = re.compile(r"(?<![\w:/-])AX-(\d+)\b")


def rule_ids(ws):
    """The old ids RULES.md's tables carry: {"Aevifex": ids, "NEXUS": ids}."""
    ids, table = {"Aevifex": set(), "NEXUS": set()}, None
    for line in (ws.nexus / RULES).read_text("utf-8").splitlines():
        if line.startswith("## "):
            h = line[3:].strip().lower()
            table = "Aevifex" if h.startswith("the company's axioms") else "NEXUS" if h.startswith("the instance's axioms") else None
            continue
        m = re.match(r"^\|\s*(?:\*\*)?AX-(\d+)(?:\*\*)?\s*\|", line)
        if table and m:
            ids[table].add(m.group(1))
    if not ids["Aevifex"] or not ids["NEXUS"]:
        raise CouldNotRun("RULES.md's tables of the company's and the instance's axioms were not found")
    return ids


def project_rules(ws, folder):
    """The rule ids a project defines, in its AGENTS.md and its cartridge's axioms or AGENTS.md."""
    if folder in ws.project_ids:
        return ws.project_ids[folder]
    found = set()
    for p in ws.files["NEXUS"]:
        if p.startswith(folder) and p.rsplit("/", 1)[-1] in ("AGENTS.md", "axioms.md"):
            for m in re.finditer(r"^(?:\|\s*|[-*]\s+|#{2,4}\s+)(?:\*\*|~~|`)*AX-(\d+)\b", ws.read("NEXUS", p), re.M):
                found.add(m.group(1))
    ws.project_ids[folder] = found
    return found


def project_folder(ws, name):
    for p in ws.dirs:
        if p.startswith("NEXUS/40-49_Projects/") and p.rsplit("/", 1)[-1].lower() == name.lower():
            return p[len("NEXUS/"):] + "/"
    return None


def check_rules(ws, repo, rel, text, report):
    home = ws.owner(rel) if repo == "NEXUS" else None
    for m in AX_SCOPED.finditer(text):
        scope, n = m.group(1), m.group(2)
        if scope.lower() == "method":
            continue  # a retired scope: [terms] reports it
        if scope in ("Aevifex", "NEXUS"):
            ok = n in ws.ids[scope]
        else:
            folder = project_folder(ws, scope)
            if folder is None:
                report("rules", repo, rel, line_of(text, m.start()), f"`{scope}:AX-{n}`, a scope that names no project", None)
                continue
            ok = n in project_rules(ws, folder)
        if not ok:
            report("rules", repo, rel, line_of(text, m.start()), f"`{scope}:AX-{n}` resolves nowhere", None)
    for m in AX_BARE.finditer(text):
        n = m.group(1)
        ok = n in project_rules(ws, home) if home else (n in ws.ids["Aevifex"] or n in ws.ids["NEXUS"])
        if not ok:
            where = "in its project's rules" if home else "in RULES.md's tables"
            report("rules", repo, rel, line_of(text, m.start()), f"`AX-{n}` resolves nowhere {where}", None)


# ---------------------------------------------------------------------------- [cards]

STOP = set("""a an the and or but nor for of in on at to by with from into onto over under about as via vs per
el la los las un una unos unas y e o u de del en con por para al sin sobre entre hacia desde hasta""".split())
PARTICLES = {"de", "del", "van", "von", "der", "den", "da", "di", "du", "la", "le", "dos", "das", "ten", "ter"}


def words(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return [w for w in re.split(r"[^a-z0-9]+", text) if w and w not in STOP]


GENERIC_AUTHOR = {"developers", "team", "contributors", "authors", "project", "inc", "ltd", "llc", "docs"}


def card_names(title, date):
    """Every name a card may carry, from its title line, read at each comma that may end the authors:
    the first author's first surname (its last word, or its first), or the organization's name, with
    or without a generic word at its end; then the title's first three words, a leading number left out."""
    out = set()
    parts = [p.strip() for p in title.split(",")]
    for i in range(1, len(parts)):
        authors, rest = ", ".join(parts[:i]), ", ".join(parts[i:])
        first = re.split(r",|;|\s+(?:and|y|&)\s+", re.sub(r"\(.*?\)", "", authors))[0]
        a = [w for w in words(first) if w not in PARTICLES]
        whole = [w for w in words(re.sub(r"\(.*?\)", "", parts[0])) if w not in PARTICLES]
        t = words(rest)
        while t and t[0].isdigit():
            t = t[1:]
        t = t[:3]
        if not a or not t:
            continue
        trimmed = whole[:-1] if len(whole) > 1 and whole[-1] in GENERIC_AUTHOR else whole
        for who in {"-".join(whole), "-".join(trimmed), a[0], a[-1]}:
            out.add(f"{date}-{who}-{'-'.join(t)}".replace("-", ""))
    return out


def check_cards(ws, report):
    template = ws.nexus / CARD
    if not template.is_file():
        raise CouldNotRun(f"no card template at {CARD}")
    t = template.read_text("utf-8")
    fields = re.findall(r"^- \*\*([^*:]+):\*\*", t, re.M)
    heads = re.findall(r"^## (.+?)\s*$", t, re.M)
    if not fields:
        raise CouldNotRun(f"no fields read from {CARD}")
    cards = sorted(p for p in ws.files["NEXUS"] if p.startswith(CARDS) and p.endswith(".md"))
    by_work = defaultdict(list)
    for p in cards:
        text = ws.read("NEXUS", p)
        name = p.rsplit("/", 1)[-1][:-3]
        got = dict(re.findall(r"^- \*\*([^*:]+):\*\*[ \t]*(.*)$", text, re.M))
        for f in fields:
            if f not in got:
                report("cards", "NEXUS", p, 1, f"no field «{f}»", None)
        for h in heads:
            if not re.search(rf"^## {re.escape(h)}\s*$", text, re.M):
                report("cards", "NEXUS", p, 1, f"no section «{h}»", None)
        title = re.search(r"^# (.+)$", text, re.M)
        read = re.match(r"(\d{4}-\d{2}-\d{2})", got.get("Read", ""))
        if title and read:
            base = re.sub(r"-[b-z]$", "", name).replace("-", "")
            if base not in card_names(title.group(1), read.group(1)):
                report("cards", "NEXUS", p, 1, "a name that does not follow from its Read date and its title line", None)
        work = re.sub(r"[#?].*$", "", got.get("Work", "").strip().strip("<>").lower()).rstrip("/")
        if work and work not in ("—", "-"):
            by_work[work].append((name, got.get("Adds to", ""), p))
    for work, group in by_work.items():
        group.sort()
        for i, (name, adds, p) in enumerate(group[1:], 1):
            earlier = [g[0] for g in group[:i]]
            if not any(e in adds for e in earlier):
                report("cards", "NEXUS", p, 1, "a later card of the same Work whose Adds to names no earlier one",
                       "earlier: " + ", ".join(earlier))


# ---------------------------------------------------------------------------- [desk] and [version]

def bullets(text, heading_rx):
    m = re.search(heading_rx, text, re.M)
    if not m:
        return None
    rest = text[m.end():]
    nxt = re.search(r"^## ", rest, re.M)
    block = rest[: nxt.start()] if nxt else rest
    return [re.sub(r"\s+", " ", b.strip()) for b in re.findall(r"^- (\*\*.*)$", block, re.M)]


def check_desk(ws, report):
    kinds = bullets((ws.nexus / KINDS).read_text("utf-8"), r"^## The lines for the desk\s*$")
    desk_path = ws.aev / DESK
    if kinds is None or not desk_path.is_file():
        raise CouldNotRun("KINDS.md's \"The lines for the desk\" or the desk, Aevifex's AGENTS.md, is missing")
    desk = bullets(desk_path.read_text("utf-8"), r"^## Kinds\b.*$")
    if desk is None:
        raise CouldNotRun("the desk has no section \"Kinds\"")
    label = lambda b: (re.match(r"\*\*([^*]+)\*\*", b) or [None, b])[1]  # noqa: E731
    k, d = {label(b): b for b in kinds}, {label(b): b for b in desk}
    for name in sorted(set(k) | set(d)):
        if k.get(name) != d.get(name):
            where = "only in KINDS.md" if name not in d else "only on the desk" if name not in k else "worded differently"
            report("desk", "Aevifex", DESK, 1, f"the kinds line «{name}»: {where} than in KINDS.md's \"The lines for the desk\"", None)


def check_version(ws, report):
    for p in ws.files["Aevifex"]:
        if not p.endswith((".md", ".yaml", ".yml", ".txt")):
            continue
        try:
            text = ws.read("Aevifex", p)
        except OSError:
            continue
        for m in re.finditer(r"^> \*\*Version:", text, re.M):
            report("version", "Aevifex", p, line_of(text, m.start()), "a version typed into a header", "the release's version is its tag")


# ---------------------------------------------------------------------------- [names]

NAME_CHARS = re.compile(r"[^A-Za-z0-9._-]")
NUMBERED = re.compile(r"^\d+(?:-\d+)?_")
AREA = re.compile(r"^(\d{2})-(\d{2})_[A-Z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*$")
CATEGORY = re.compile(r"^(\d{2})_[A-Z0-9][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*$")
NAMES_KEPT = (ARCHIVE, "00-09_System/01_Inbox/drafts/")  # their boxes and drafts keep their names (R11, R4)


def check_names(ws, report):
    """[names] TREE.md's rules 2 and 4 on every name git tracks (4.2), from the lint's own list of
    files, which holds nothing shut: each folder and file once, never what the archive's boxes or
    the inbox's drafts hold."""
    for repo, files in ws.files.items():
        names = set()
        for p in files:
            parts = p.split("/")
            names.update("/".join(parts[:i + 1]) + "/" for i in range(len(parts) - 1))
            names.add(p)
        siblings = defaultdict(list)
        for rel in sorted(names):
            if repo == "NEXUS" and rel.startswith(NAMES_KEPT) and rel not in NAMES_KEPT:
                continue
            bare = rel.rstrip("/")
            parent, _, name = bare.rpartition("/")
            siblings[parent].append(name)
            odd = sorted(set(NAME_CHARS.findall(name)))
            if odd:
                shown = ", ".join("a space" if c == " " else f"«{c}»" for c in odd)
                report("names", repo, rel, 1, f"a name outside TREE.md's characters ({shown})",
                       "rule 4: ASCII letters, digits, `-`, `_` and `.`, so no command needs quotes")
                continue
            if repo != "NEXUS" or not rel.endswith("/") or not NUMBERED.match(name):
                continue
            if "/" not in bare:
                if not AREA.match(name):
                    report("names", repo, rel, 1, "a numbered folder out of TREE.md's form, an area's at the top",
                           "rules 2 and 4: `10-19_Data-science`, its range, an underscore and words joined by hyphens")
                continue
            area = AREA.match(parent) if "/" not in parent else None
            if not area:
                continue  # below a category, items keep their own names (rule 2)
            m = CATEGORY.match(name)
            if not m:
                report("names", repo, rel, 1, "a numbered folder out of TREE.md's form, a category's",
                       "rule 4: `14_Analysis-and-modeling`, its number, an underscore and words joined by hyphens")
            elif not int(area.group(1)) <= int(m.group(1)) <= int(area.group(2)):
                report("names", repo, rel, 1, "a category numbered outside its area's range",
                       f"rule 2: inside `{parent}`, from {area.group(1)} to {area.group(2)}")
        for parent, kids in siblings.items():
            folded = defaultdict(list)
            for k in kids:
                folded[k.casefold()].append(k)
            for same in folded.values():
                if len(set(same)) > 1:
                    report("names", repo, (parent + "/") if parent else ".", 1,
                           "names that differ only by case: " + ", ".join(f"«{s}»" for s in sorted(set(same))),
                           "rule 4: a system that ignores case, the phone's among them, makes them one")


# ---------------------------------------------------------------------------- the checks it runs

def check_keeper(ws, report, today=None):
    """[keeper] a scope of the keeper with no review for 30 days, or none yet (step 4.8): the vault's
    receipts, one line per review that tools/keeper.py writes, tracked like any file of the index."""
    if "tools/keeper.py" not in ws.files["Aevifex"]:
        return
    today = today or datetime.date.today()
    last = {}
    if KEEPER_RECEIPTS in ws.files["NEXUS"]:
        for line in ws.read("NEXUS", KEEPER_RECEIPTS).splitlines():
            m = re.match(r"^(\d{4}-\d{2}-\d{2}) \d{2}:\d{2} UTC · (\w+) ·", line)
            if m and m.group(1) > last.get(m.group(2), ""):
                last[m.group(2)] = m.group(1)
    for scope in KEEPER_SCOPES:
        if scope not in last:
            report("keeper", "NEXUS", KEEPER_RECEIPTS, 1, f"the keeper of {scope} has no review yet",
                   f"the owner starts it with /keeper-{scope}")
        elif (today - datetime.date.fromisoformat(last[scope])).days > KEEPER_DAYS:
            report("keeper", "NEXUS", KEEPER_RECEIPTS, 1, f"the keeper of {scope}: no review for {KEEPER_DAYS} days",
                   f"the last on {last[scope]}; the owner starts it with /keeper-{scope}")


def run_check(name, cmd, cwd):
    try:
        out = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    except OSError as e:
        return 2, [], f"could not start: {e}"
    return out.returncode, (out.stdout + out.stderr).splitlines(), None


PATHISH = re.compile(r"(?:NEXUS[/:]|Aevifex:)?[\w.() &-]+(?:/[\w.() &-]+)+/?|[\w.-]+\.(?:md|txt|env|py|sh|json|toml|ya?ml)\b")


def names_shut(ws, line):
    """Whether a line of a check it runs names a path the lint never names."""
    return any(shut(m.group(0).replace("NEXUS:", "NEXUS/"), ws.private) for m in PATHISH.finditer(line))


def sub_reports(ws, name, lines):
    """Each report line of a check it runs, as (key, the vault path it names or None). A line that
    names what the lint never names raises, unprinted: that check read where it must not."""
    out, reason = [], None
    abs_n, abs_a = str(ws.nexus) + "/", str(ws.aev) + "/"
    for line in lines:
        line = line.replace(abs_n, "NEXUS/").replace(abs_a, "")
        if names_shut(ws, line):
            raise CouldNotRun(f"[{name}] printed a line that names a path the lint never names; it is not shown")
        if name == "kinds":
            if line and not line.startswith(" ") and line.rstrip().endswith("):"):
                reason = line.rstrip()[:-1].rsplit(" (", 1)[0]
                continue
            m = re.match(r"^  (NEXUS|Aevifex):(.+)$", line)
            if m and reason:
                path = m.group(2) if m.group(1) == "NEXUS" else None
                out.append((f"{m.group(1)}:{m.group(2)}: {reason}", path))
        elif name == "budget" and line.startswith("over  "):
            m = re.search(r"NEXUS/(\S+?)(?::| \(|$)", line)
            key = re.sub(r"\d[\d,]*(?= as Claude Code| bytes| lines)|(?<=budget )\d[\d,]*", "N",
                         line[len("over  "):].strip())  # its sizes change from run to run; the file and the measure stay
            out.append((key, m.group(1) if m else None))
        elif name == "decisions" and line.startswith("report  "):
            body = line[len("report  "):].strip()
            m = re.match(r"NEXUS/(\S+?):", body)
            out.append((body, m.group(1) if m else None))
        elif name == "library" and line.startswith("REPORT "):
            body = line[len("REPORT "):].strip()
            out.append((body, body.split(":", 1)[0]))
    return out


def checks_it_runs(ws, only, tmp):
    py, t, n, a = sys.executable, str(HERE), str(ws.nexus), str(ws.aev)
    lists = {}
    for repo in ("NEXUS", "Aevifex"):
        lists[repo] = os.path.join(tmp, f"{repo}.txt")
        Path(lists[repo]).write_text("\n".join(ws.files[repo]) + "\n", encoding="utf-8")
    logs = [str(ws.nexus / p) for _, p in ws.logs()]
    resting_logs = [str(ws.nexus / p) for _, p in ws.logs() if (ws.owner(p) or "") in ws.resting]
    cmds = {
        "kinds": [py, f"{t}/kinds_check.py", f"{n}/{KINDS}", "--paths", f"nexus={lists['NEXUS']}",
                  "--paths", f"aevifex={lists['Aevifex']}"],
        "budget": [py, f"{t}/budget_check.py", f"{n}/{POINTING}", "--workspace", a],
        "decisions": [py, f"{t}/decisions_check.py"] + logs + (["--waiting"] + resting_logs if resting_logs else []),
        "library": [py, f"{t}/library_check.py", "--nexus", n],
    }
    return {k: v for k, v in cmds.items() if k in only}


# ---------------------------------------------------------------------------- the run

def waiting_lines(ws):
    path = ws.nexus / WAITING
    if not path.is_file():
        return []
    lines = []
    for raw in path.read_text("utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^waits for (.+?): (\S+) (.+)$", line)
        if not m or m.group(2) not in FAMILIES + ("file",):
            raise CouldNotRun(f"{WAITING}: a line not in the form `waits for <step>: <family> <report>`: {line[:80]}")
        lines.append((m.group(1), m.group(2), m.group(3).strip()))
    return lines


LAST = {}  # the last run's waiting lines and which of them a report matched, for --list-waiting


def lint(aevifex, nexus, only=FAMILIES, say=print, subchecks=None, keys=False, quiet=False):
    """Run the lint. Returns (exit status, reported, waiting)."""
    try:
        ws = Workspace(aevifex, nexus)
        ws.wiki, ws.alias, ws.project_ids = wiki_index(ws), None, {}
        ws.terms = retired_terms(ws) if "terms" in only else []
        ws.ids = rule_ids(ws) if "rules" in only else {}
        waits = waiting_lines(ws)
    except CouldNotRun as e:
        say(f"could not run: {e}")
        return 2, [], []
    except Exception as e:  # anything unforeseen is "could not run", never a pass
        say(f"could not run: {type(e).__name__}: {e}")
        return 2, [], []

    found = {}  # (family, key) -> {"lines": [...], "hint": str, "path": vault path or None}
    failed = []

    def report(family, repo, rel, line, what, hint):
        key = f"{ws.ws_path(repo, rel)}: {what}"
        item = found.setdefault((family, key), {"lines": [], "hint": hint,
                                                "path": rel if repo == "NEXUS" else None, "file": ws.ws_path(repo, rel)})
        item["lines"].append(line)

    marked = 0
    try:
        for repo, files in ws.files.items():
            for rel in files:
                read_md = ws.readable(repo, rel)
                read_code = repo == "Aevifex" and rel.endswith(CODE) and "terms" in only and rel != "tools/lint.py"
                if not (read_md or read_code):
                    continue
                raw = ws.read(repo, rel)
                if read_code:
                    check_terms(ws, repo, rel, raw, report, code=True)
                    continue
                text, n = operative(raw)
                marked += n
                if "paths" in only:
                    away, _ = operative(raw, paths=True)
                    check_paths(ws, repo, rel, away, report)
                if "terms" in only:
                    check_terms(ws, repo, rel, text, report)
                if "sections" in only:
                    check_sections(ws, repo, rel, text, report)
                if "rules" in only:
                    check_rules(ws, repo, rel, text, report)
        if "cards" in only:
            check_cards(ws, report)
        if "desk" in only:
            check_desk(ws, report)
        if "version" in only:
            check_version(ws, report)
        if "keeper" in only:
            check_keeper(ws, report)
        if "names" in only:
            check_names(ws, report)
    except CouldNotRun as e:
        failed.append(f"{e}")
    except Exception as e:
        failed.append(f"{type(e).__name__}: {e}")

    tmp = tempfile.mkdtemp(prefix="lint-")
    try:
        cmds = subchecks if subchecks is not None else checks_it_runs(ws, only, tmp)
        runs = [(name, cmd) + run_check(name, cmd, str(ws.aev)) for name, cmd in cmds.items()]
    finally:
        for f in os.listdir(tmp):
            os.remove(os.path.join(tmp, f))
        os.rmdir(tmp)
    for name, cmd, code, lines, err in runs:
        if any(names_shut(ws, l.replace(str(ws.nexus) + "/", "NEXUS/")) for l in lines):
            failed.append(f"[{name}] printed a line that names a path the lint never names; its output is not shown")
            continue
        if code not in (0, 1) or err:
            tail = err or next((l for l in reversed(lines) if l.strip()), "no output")
            failed.append(f"[{name}] exit {code}: {tail}")
            continue
        subs = sub_reports(ws, name, lines)
        if code == 1 and not subs:
            failed.append(f"[{name}] reported, but the lint read none of its lines: {(lines or ['no output'])[-1]}")
        for key, path in subs:
            found.setdefault((name, key), {"lines": [], "hint": None, "path": path,
                                           "file": ("NEXUS/" + path) if path else None})

    reported, waiting, used = [], [], set()
    for (family, key), item in sorted(found.items()):
        path = item["path"]
        home = ws.owner(path) if path else None
        step = None
        if home and home in ws.waiting_projects:
            step = f"{ws.waiting_projects[home]}'s next plan"
        for i, (s, f, k) in enumerate(waits):
            if (f == family and k == key) or (f == "file" and item.get("file") == k):
                step, _ = s, used.add(i)
                break
        lines = sorted(set(item["lines"]))
        shown = f"{family:9s} {key}" + (f" (line{'s' if len(lines) > 1 else ''} {', '.join(map(str, lines[:8]))}"
                                          f"{', …' if len(lines) > 8 else ''})" if lines and lines != [1] else "") \
            + (f" · {item['hint']}" if item["hint"] else "")
        (waiting if step else reported).append((family, key, shown, step))

    for family, key, shown, step in reported:
        say(f"waits for ?: {family} {key}" if keys else f"report  {shown}")
    if waiting and not quiet:
        say(f"waiting, listed and not reported ({len(waiting)}):")
        for family, key, shown, step in waiting:
            say(f"  {shown}  [waits for {step}]")
    LAST.update(waits=waits, used=set(used))
    gone = [w for i, w in enumerate(waits) if i not in used]
    if gone:
        say(f"waiting: {len(gone)} lines of {WAITING} no longer occur; --list-waiting gives the list without them")
    for f in failed:
        say(f"could not run: {f}")
    per = defaultdict(lambda: [0, 0])
    for family, _, _, _ in reported:
        per[family][0] += 1
    for family, _, _, _ in waiting:
        per[family][1] += 1
    say(" · ".join(f"{f} {per[f][0]}" + (f" (+{per[f][1]} waiting)" if per[f][1] else "") for f in only)
        + f"; {marked} sections name the old on purpose")
    say(f"{len(reported)} reported, {len(waiting)} waiting, {len(failed)} could not run.")
    return (2 if failed else 1 if reported else 0), reported, waiting


def list_waiting(aevifex, nexus, only=FAMILIES, subchecks=None):
    """Print the waiting file's lines that still occur, a line each, for writing it again."""
    lines = []
    code, reported, waiting = lint(aevifex, nexus, only=only, say=lines.append, subchecks=subchecks)
    if code == 2:
        print("\n".join(l for l in lines if l.startswith("could not run")))
        return 2
    path = Path(nexus) / WAITING
    head = [l for l in path.read_text("utf-8").splitlines() if l.startswith("#")] if path.is_file() else []
    for line in head:
        print(line)
    for i, (step, family, key) in enumerate(LAST.get("waits", [])):
        if i in LAST.get("used", set()):
            print(f"waits for {step}: {family} {key}")
    return 0


def waiting_lines_raw(path):
    if not path.is_file():
        return []
    out = []
    for raw in path.read_text("utf-8").splitlines():
        m = re.match(r"^waits for (.+?): (\S+) (.+)$", raw.strip())
        if m:
            out.append((m.group(1), m.group(2), m.group(3).strip()))
    return out


# ---------------------------------------------------------------------------- the selftest

SELF_KINDS = """# KINDS

### Where the place decides first

| Kind | Places |
|---|---|
| Record | NEXUS `00-09_System/09_Archive/` |
| Standing | NEXUS `00-09_System/03_Templates/` |

### By name, anywhere

| Kind | Names |
|---|---|
| Record | `DECISIONS.md` · `decisions.md` · `debate-*` · `cards/` · `observations.md` |
| Pointer | `now.md` · `PINNED.md` |
| Standing | `README.md` · `AGENTS.md` · `CLAUDE.md` · `MAP.md` · `SKILL.md` |

### By place, for any other name

| Kind | Places |
|---|---|
| Plan | NEXUS `00-09_System/02_Office/*.md` |
| Record | NEXUS `00-09_System/02_Office/` |
| Standing | NEXUS `00-09_System/00_Index/` · NEXUS `00-09_System/04_Sources/` · NEXUS `40-49_Projects/` · NEXUS `10-19_Data-science/` |
| Standing | Aevifex `skills/` · Aevifex `tools/` · Aevifex `docs/` |

## The lines for the desk

- **Pointer** (`now.md`): read it first.
- **Record** (`DECISIONS.md`): never change a line.
"""
SELF_DESK = """# The desk

## Kinds (`KINDS.md`)

- **Pointer** (`now.md`): read it first.
- **Record** (`DECISIONS.md`): never change a line.

## Never
"""
SELF_RULES = """# RULES

## The company's axioms (Aevifex's `pre-house:AXIOMS.md`, 2)

| Old | The rule |
|---|---|
| AX-1 | One |
| AX-2 | Two |

## The instance's axioms (the vault's `pre-house:AXIOMS.md`, 1)

| Old | The rule |
|---|---|
| AX-5 | Five |

## Retired terms

<!-- old names: the table names each retired term on purpose -->

| Term | Its pattern | Read in | Retired by | Instead |
|---|---|---|---|---|
| Oldname, as an actor | `\\bOldname\\b` | standing files and code | a decision of 2026-10-02 | the new name |
| A clause of the old days | `\\bin the old days\\b` | standing files | a decision of 2026-10-03 | the sentence as it is true now |
"""
SELF_TREE = """# TREE

## The rename map

<!-- old names: the map's left column is what each place was called -->

| Today | In the new house | Note |
|---|---|---|
| `77_Old/` | `00-09_System/00_Index/` | |
| `76_Old/notes.md` | `00-09_System/00_Index/` | a file into a folder |
| `78_Gone/` | — | deleted |
"""
SELF_CARD = """<!-- template: the card -->
# <Author>, <title>

- **Work:** <its address>
- **Read:** <YYYY-MM-DD>
- **Adds to:** <an earlier card, or —>

## Quotes
"""


def selftest():
    """Plant each finding beside a control, the waiting and the shut paths, and the ways it cannot run."""
    results = []

    def case(name, cond):
        results.append((name, bool(cond)))
        print(f"{'ok  ' if cond else 'FAIL'} {name}")

    with tempfile.TemporaryDirectory() as tmp:
        aev = Path(tmp) / "Aevifex"
        nex = aev / "NEXUS"

        def w(root, rel, text):
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")

        files_n = {
            KINDS: SELF_KINDS, RULES: SELF_RULES, TREE: SELF_TREE, CARD: SELF_CARD,
            POINTING: "# POINTING\n",
            MAP: ("# MAP\n\n## Private: opened only when a task needs it\n\n`00-09_System/09_Archive/Finance/`, "
                  "and `Private-full/` wherever it sits.\n"),
            "00-09_System/00_Index/README.md": (
                "# The index\n\n"
                "Good: `00-09_System/00_Index/RULES.md`, [the map](TREE.md), `tools/kept.py`, `kept.py`, "
                "`40-49_Projects/42_Group/alpha/`.\n\n"
                "PLANT-PATH: `00-09_System/00_Index/nothing-here.md`.\n\n"
                "PLANT-LINK: [a link](missing.md).\n\n"
                "PLANT-MOVED: `77_Old/RULES.md`.\n\n"
                "PLANT-FILEMOVE: `76_Old/notes.md`.\n\n"
                "PLANT-TERM: Oldname said so.\n\n"
                "PLANT-SECTION: see `RULES.md` §2.\n\n"
                "PLANT-RULE: AX-9 and `Aevifex:AX-7`, `beta:AX-4`.\n\n"
                "Controls: AX-1, AX-5, `Aevifex:AX-2`, `NEXUS:AX-5`, `beta:AX-3`, `debate-r1.md` §3.\n\n"
                "PLANT-WIKI: [[No-such-note]]; control [[Kept-note]].\n\n"
                "<!-- why: Oldname and `00-09_System/gone.md` and AX-99 sit in a comment, unread -->\n\n"
                "```\nOldname `gone/x.md` AX-98\n```\n\n"
                "## The old names\n\n<!-- old names: a section that names them on purpose -->\n\n"
                "Oldname, `77_Old/x.md`, AX-97.\n\n## After\n\nControl after the section: `TREE.md`.\n"),
            "00-09_System/00_Index/waits.md": "# W\n\nPLANT-WAIT: `00-09_System/waited-for.md`.\n",
            "00-09_System/00_Index/more.md": (
                "# More\n\n"
                "Controls: `pre-house:METHOD.md` §2; `00-09_System/00_Index/RULES.md` and `TREE.md`; "
                "`00-09_System/00_Index/Config/a.md` and `b-secret.md`; any `observations.md`; an `ideas-sheet.md`; "
                "`../Aevifex/AGENTS.md`; `.audit-inputs/inputs.md`; `python3 tools/kept.py`.\n\n"
                "PLANT-COMMAND: run `python3 tools/missing.py --write`.\n\n"
                "## Names elsewhere\n\n<!-- not paths: the run's own files -->\n\n"
                "`run-only.md`, and Oldname still counts here.\n"),
            "00-09_System/00_Index/filewait.md": "# A file that waits whole\n\n`gone-1.md` and `gone-2.md` and Oldname.\n",
            "00-09_System/00_Index/quoted.md": ("# Quoted\n\nA section that names the old holds `<!-- old names: why -->` "
                                                "on a line of its own.\n\nPLANT-AFTER-QUOTE: Oldname, `quoted-missing.md`.\n"),
            "00-09_System/00_Index/Private-full/kept.md": "Oldname `private-missing.md`\n",
            "00-09_System/00_Index/cites-private.md": "# Cites\n\nSee `NEXUS/00-09_System/00_Index/Private-full/gone.md`.\n",
            "40-49_Projects/42_Group/finanzas-x/README.md": "# His money\n\n`money-nowhere.md`\n",
            "50-59_Life/README.md": "# His life\n\n`life-nowhere.md`\n",
            "40-49_Projects/42_Group/gamma/nexus/definition.md": "# gamma\n\n**Status:** active\n\n## The maximal objective\n\nx\n",
            "40-49_Projects/42_Group/gamma/nexus/plan.md": ("# gamma's plan\n\n## Objectives\n\n| Id | Objective | Met when | For whom | State |\n"
                                                           "|---|---|---|---|---|\n| O1 | x | y | z | open |\n\n## Roadmap\n\n"
                                                           "| Phase | What | Serves | Action plan | Done when | State |\n|---|---|---|---|---|---|\n"
                                                           "| **P0** | x | all | this file | y | done on 2026-10-01 |\n"),
            "40-49_Projects/42_Group/gamma/nexus/decisions.md": "# gamma's log\n",
            "40-49_Projects/42_Group/gamma/nexus/report.md": "# gamma's report\n",
            "40-49_Projects/42_Group/gamma/AGENTS.md": "# gamma\n\n| AX-1 | its own rule |\n\nPLANT-GAMMA: AX-5, not a rule of gamma's.\n",
            "40-49_Projects/48_Solo/plan-notes.md": "# His notes\n\n`career-missing.md`, Oldname.\n",
            "40-49_Projects/48_Solo/AGENTS.md": "# The career's rules\n\nPLANT-CAREER: `career-rules-missing.md`.\n",
            "00-09_System/02_Office/debate-r1.md": "# A debate\n\n## 3. The third\n\nOldname, `nowhere.md`.\n",
            "00-09_System/02_Office/plan.md": "# A plan\n\nOldname `nowhere.md`.\n",
            "00-09_System/04_Sources/cards/2026-10-01-smith-good-card-title.md": (
                "# Smith, Good card title here\n\n- **Work:** doi:1\n- **Read:** 2026-10-01\n- **Adds to:** —\n\n## Quotes\n"),
            "00-09_System/04_Sources/cards/2026-10-02-smith-good-card-title.md": (
                "# Smith, Good card title here\n\n- **Work:** doi:1\n- **Read:** 2026-10-02\n- **Adds to:** —\n\n## Quotes\n"),
            "00-09_System/04_Sources/cards/2026-10-03-wrong-name.md": (
                "# Jones, Another work entirely\n\n- **Work:** doi:2\n- **Read:** 2026-10-03\n\n## Quotes\n"),
            "00-09_System/09_Archive/Finance/secret.md": "Oldname `nothing.md`\n",
            "00-09_System/05_AI/cases/final/held-out.md": "# Held out\n\nOldname `nothing.md`\n",
            "10-19_Data-science/Kept-note.md": "# Kept note\n\nOldname `nowhere.md`\n",
            "40-49_Projects/42_Group/alpha/nexus/definition.md": "# alpha\n\n**Status:** active\n\nPLANT-PROJECT: `alpha-nothing.md`.\n",
            "40-49_Projects/42_Group/alpha/nexus/decisions.md": "# alpha's log\n",
            "40-49_Projects/42_Group/alpha/nexus/axioms.md": "# alpha's old rules\n\n| AX-1 | x |\n",
            "40-49_Projects/42_Group/beta/nexus/definition.md": "# beta\n\n**Status:** frozen\n\nOldname `beta-nothing.md`.\n",
            "40-49_Projects/42_Group/beta/nexus/decisions.md": "# beta's log\n",
            "40-49_Projects/42_Group/beta/AGENTS.md": "# beta\n\n| AX-3 | a rule |\n",
            "00-09_System/00_Index/" + WAITING.rsplit("/", 1)[-1]: (
                "# what waits\nwaits for step 9.9: paths NEXUS/00-09_System/00_Index/waits.md: "
                "`00-09_System/waited-for.md` leads nowhere\n"
                "waits for step 9.9: paths NEXUS/00-09_System/00_Index/gone.md: `x.md` leads nowhere\n"
                "waits for step 9.8: file NEXUS/00-09_System/00_Index/filewait.md\n"
                "waits for step 9.7: names NEXUS/30-39_Reading/31_Topics/Data Science/: a name outside "
                "TREE.md's characters (a space)\n"),
            # [names]: faults, controls, a name that waits, and shut folders whose names are never said
            "20-29_Other-domains/23_Tools/Tutorial Docker.md": "# A tool\n",
            "20-29_Other-domains/23_Tools/Cómo.md": "# A tool\n",
            "20-29_Other-domains/24_Bad&Name/x.md": "# x\n",
            "20-29_Other-domains/25_lower-start/x.md": "# x\n",
            "20-29_Other-domains/31_Elsewhere/x.md": "# x\n",
            "55_Top/x.md": "# x\n",
            "20-29_Other-domains/23_Tools/Notes.md": "# Notes\n",
            "20-29_Other-domains/23_Tools/notes.md": "# notes\n",
            "00-09_System/09_Archive/Opus 5.5/box.md": "# A box\n",
            "00-09_System/01_Inbox/drafts/borrador uno.md": "# A draft\n",
            "10-19_Data-science/16_Deep-learning-and-RL/2-RL/3.7-Applied-RL.md": "# A note\n",
            "40-49_Projects/42_Group/alpha/Previous_versions/old.md": "# An item's own name\n",
            "40-49_Projects/48_Solo/03_LIST.md": "# His list\n",
            "30-39_Reading/31_Topics/Data Science/README.md": "# A door\n",
            "40-49_Projects/42_Group/finanzas-x/mis cuentas.md": "# His money\n",
            "50-59_Life/mi vida.md": "# His life\n",
        }
        files_n["PINNED.md"] = "# The router\n"
        files_n["00-09_System/02_Office/DECISIONS.md"] = "# Decisions\n"
        files_n["00-09_System/02_Office/blueprint/now.md"] = "# Where we are\n\nPLANT-POINTER: `00-09_System/02_Office/no-plan.md`.\n"
        files_a = {
            DESK: SELF_DESK,
            "CLAUDE.md": "@AGENTS.md\n",
            "tools/kept.py": "# code: Oldname is named here, as it was in the old days\n",
            "tools/keeper.py": "# keeper stub for selftest\n",
            "skills/one/SKILL.md": "# One\n\n> **Version:** 1.0\n\nControl: `tools/kept.py`.\n",
            "docs/notes.md": "# Notes\n\nCites `one` §4 and `skills/one/` §5.\n",
        }
        for rel, text in files_n.items():
            w(nex, rel, text)
        for rel, text in files_a.items():
            w(aev, rel, text)
        (aev / ".gitignore").write_text("NEXUS/\n")
        (nex / ".gitignore").write_text("00-09_System/09_Archive/Finance/\n")
        for root in (nex, aev):
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
        secret = nex / "00-09_System/09_Archive/Finance/secret.md"
        final = nex / "00-09_System/05_AI/cases/final/held-out.md"
        secret.chmod(0)
        final.chmod(0)  # opening either would fail the run: the lint must never open them

        opened_shut = []
        real_read, real_open = Path.read_text, open

        def watched(path):
            s = str(path)
            for root, label in ((nex, ""), (aev, "")):
                try:
                    rel = os.path.relpath(s, root)
                except ValueError:
                    continue
                if not rel.startswith("..") and shut(rel, ("Private-full",)):
                    opened_shut.append(rel)

        def read_text(self, *a, **k):
            watched(self)
            return real_read(self, *a, **k)

        def guarded_open(file, *a, **k):
            if isinstance(file, (str, os.PathLike)):
                watched(file)
            return real_open(file, *a, **k)

        Path.read_text = read_text
        import builtins
        builtins.open = guarded_open
        try:
            out = []
            code, reported, waiting = lint(aev, nex, only=OWN, say=out.append, subchecks={})
        finally:
            Path.read_text = real_read
            builtins.open = real_open
        text = "\n".join(out)
        rep = "\n".join(s for _, _, s, _ in reported)
        wai = "\n".join(s for _, _, s, _ in waiting)
        if os.environ.get("LINT_SELFTEST_SHOW"):
            print(text)
        case("exit 1 when something is reported", code == 1)
        case("[paths] a path in backticks that leads nowhere", "nothing-here.md` leads nowhere" in rep)
        case("[paths] a markdown link to nothing", "a link to nothing, (missing.md)" in rep)
        case("[paths] a moved path names its place now", re.search(r"`77_Old/RULES\.md` leads nowhere \(line \d+\) · "
             r"moved by TREE\.md's map: now `00-09_System/00_Index/RULES\.md`", rep))
        case("[paths] a file moved into a folder keeps its name", "`76_Old/notes.md` leads nowhere" in rep
             and "now `00-09_System/00_Index/notes.md`" in rep)
        case("[paths] a wikilink to nothing, and a control", "[[No-such-note]]" in rep and "Kept-note" not in rep)
        case("[paths] controls resolve: by the file, by the root, by name, a folder, Aevifex's tools",
             not re.search(r"`00-09_System/00_Index/RULES\.md` leads|TREE\.md\)|kept\.py` leads|alpha/` leads|"
                           r"TREE\.md` leads|AXIOMS", rep))
        case("[terms] a retired term in a standing file", "the retired term «Oldname, as an actor»" in rep
             and "README.md" in rep)
        case("[terms] in Aevifex's code too, where its row says so", "tools/kept.py: the retired term «Oldname" in rep
             and "tools/kept.py: the retired term «A clause" not in rep)
        case("[sections] a standing file's section by its number", "`RULES.md` §2, a standing file's section" in rep)
        case("[sections] a record's section is a control", "debate-r1.md` §3" not in rep)
        case("[sections] a skill named bare and by its folder", "`one` §4" in rep and "`one` §5" in rep)
        case("[rules] a bare id no table carries", "`AX-9` resolves nowhere" in rep)
        case("[rules] a scoped id its table lacks", "`Aevifex:AX-7` resolves nowhere" in rep)
        case("[rules] a project's id its rules lack, and a control", "`beta:AX-4` resolves nowhere" in rep
             and "beta:AX-3" not in rep)
        case("[rules] controls: AX-1, AX-5, Aevifex:AX-2, NEXUS:AX-5", not re.search(r"README\.md: `(Aevifex:|NEXUS:)?AX-[125]`", rep))
        case("[cards] a field and a section missing", "2026-10-03-wrong-name.md: no field «Adds to»" in rep)
        case("[cards] a name that does not follow from its title", "wrong-name.md: a name that does not follow" in rep)
        case("[cards] a later card of the same Work names no earlier one",
             "2026-10-02-smith-good-card-title.md: a later card" in rep and "2026-10-01-smith" not in rep.replace(
                 "earlier: 2026-10-01-smith-good-card-title", ""))
        case("[desk] the kinds lines agree", "[desk]" not in rep and "desk " not in rep)
        case("[version] a version typed into a header", "skills/one/SKILL.md: a version typed" in rep)
        case("comments, fenced code and old-names sections are not read",
             not re.search(r"gone\.md|gone/x\.md|AX-9[789]|77_Old/x\.md", rep) and "TREE.md` leads" not in rep)
        case("records, plans and their papers, knowledge notes are not read", "nowhere.md" not in rep + wai)
        case("a pointer is read, in its plan's papers too", "no-plan.md` leads nowhere" in rep)
        case("not read as paths: git's history, a name beside a path, a kind's name, one said of a kind, a path "
             "out of its repository, a tool's dot folder, a command's file that exists",
             "more.md: `" not in rep.replace("more.md: `tools/missing.py`", "").replace("more.md: `run-only", "")
             and "METHOD" not in rep and "b-secret" not in text)
        case("a command's argument that leads nowhere", "more.md: `tools/missing.py` leads nowhere" in rep)
        case("a section marked not paths: its names unread, its terms read", "run-only" not in rep
             and re.search(r"more\.md: the retired term «Oldname, as an actor», 1 time \(line \d+\)", rep))
        case("a whole file waits, every report on it", "filewait.md" not in rep and wai.count("filewait.md") == 3
             and "[waits for step 9.8]" in text)
        case("a project's own papers beside its cartridge are not read, its rules' file is",
             "career-missing" not in rep + wai and "career-rules-missing.md` leads nowhere" in rep)
        case("a waiting project's report waits for its next plan",
             "alpha-nothing.md" in wai and "[waits for alpha's next plan]" in text)
        case("a resting project is not read", "beta-nothing.md" not in rep + wai)
        case("a line of the waiting file waits, and only its own report",
             "waited-for.md" in wai and "[waits for step 9.9]" in text)
        case("a waiting line that no longer occurs is counted", "1 lines of" in text and "no longer occur" in text)
        case("the shut paths: never opened, never named", not opened_shut and "Finance" not in text and "final" not in text
             and "held-out" not in text)
        case("never read: a finance folder by any name, his life's, MAP's private paths in their short form",
             not re.search(r"money-nowhere|life-nowhere|private-missing|finanzas|50-59|Private-full", text))
        case("a marker quoted in prose is no marker", "quoted-missing.md` leads nowhere" in rep
             and "quoted.md: the retired term" in rep)
        case("[keeper] a scope never reviewed", "the keeper of keys has no review yet" in rep
             and "the keeper of denylist has no review yet" in rep)
        case("a project that waits for nothing: its ids resolve through its own rules", "gamma/AGENTS.md: `AX-5` resolves "
             "nowhere in its project's rules" in rep and "gamma/AGENTS.md: `AX-1`" not in rep)
        case("[names] a space, an «&» and an accent, each name once", all(s in rep for s in (
             "23_Tools/Tutorial Docker.md: a name outside TREE.md's characters (a space)",
             "24_Bad&Name/: a name outside TREE.md's characters («&»)",
             "23_Tools/Cómo.md: a name outside TREE.md's characters («ó»)")) and rep.count("24_Bad&Name/") == 1)
        case("[names] a numbered folder out of its form: an area's at the top, a category's, outside its area's range",
             "55_Top/: a numbered folder out of TREE.md's form, an area's at the top" in rep
             and "25_lower-start/: a numbered folder out of TREE.md's form, a category's" in rep
             and "31_Elsewhere/: a category numbered outside its area's range" in rep)
        case("[names] two names in one folder that differ only by case",
             "23_Tools/: names that differ only by case: «Notes.md», «notes.md»" in rep)
        case("[names] controls: the archive's boxes and the drafts keep their names; a note's prefix, an item's own",
             not re.search(r"Opus 5\.5|borrador uno|3\.7-Applied|Previous_versions|03_LIST|23_Tools/: a numbered|"
                           r"42_Group/: a|names +NEXUS/00-09_System/", rep))
        case("[names] a name that waits for its step", "Data Science/: a name outside" in wai
             and "Data Science" not in rep)
        case("[names] a shut folder's names are never said", not re.search(r"mis cuentas|mi vida", text))

        # The keeper's receipts: one fresh, one old, one scope with none; a receipt untracked is not read.
        today = datetime.date.today()
        fresh, old = today.isoformat(), (today - datetime.timedelta(days=KEEPER_DAYS + 5)).isoformat()
        w(nex, KEEPER_RECEIPTS, f"# receipts\n{old} 09:00 UTC · denylist · checked 4 · found 0\n"
                                f"{fresh} 09:00 UTC · denylist · checked 4 · found 1\n{old} 10:00 UTC · keys · checked 2 · found 0\n")
        subprocess.run(["git", "-C", str(nex), "add", KEEPER_RECEIPTS], check=True)
        out = []
        code, reported, _ = lint(aev, nex, only=("keeper",), say=out.append, subchecks={})
        krep = "\n".join(s for _, _, s, _ in reported)
        case("[keeper] a scope reviewed within 30 days is not reported", "keeper of denylist" not in krep)
        case("[keeper] a scope whose last review is older than 30 days", f"the keeper of keys: no review for {KEEPER_DAYS} days"
             in krep and f"the last on {old}" in krep)
        case("[keeper] a scope with no receipt", "the keeper of config has no review yet" in krep and code == 1)
        (nex / KEEPER_RECEIPTS).unlink()
        subprocess.run(["git", "-C", str(nex), "rm", "-q", "--cached", KEEPER_RECEIPTS], check=True)

        # The checks it runs: their reports, their waiting, their failure.
        fake = Path(tmp) / "fake.py"
        fake.write_text("import sys\nprint('report  ' + sys.argv[1] + ': the log has not switched to blocks')\n"
                        "sys.exit(int(sys.argv[2]))\n")
        py = sys.executable
        alpha_log = str(nex / "40-49_Projects/42_Group/alpha/nexus/decisions.md")
        own_log = str(nex / "00-09_System/00_Index/README.md")
        out = []
        code, reported, waiting = lint(aev, nex, only=("decisions",), say=out.append,
                                       subchecks={"decisions": [py, str(fake), alpha_log, "1"]})
        case("a check it runs: its report in a waiting project waits", code == 0 and len(waiting) == 1)
        out = []
        code, reported, waiting = lint(aev, nex, only=("decisions",), say=out.append,
                                       subchecks={"decisions": [py, str(fake), own_log, "1"]})
        case("a check it runs: its report elsewhere is reported", code == 1 and len(reported) == 1
             and str(nex) not in "\n".join(out))
        out = []
        code, _, _ = lint(aev, nex, only=("decisions",), say=out.append,
                          subchecks={"decisions": [py, str(fake), own_log, "2"]})
        case("a check it runs that could not run: exit 2", code == 2)
        out = []
        code, _, _ = lint(aev, nex, only=("decisions",), say=out.append,
                          subchecks={"decisions": [py, "-c", "import sys; print('odd'); sys.exit(1)"]})
        case("a check that reports what the lint cannot read: exit 2", code == 2)
        out = []
        code, _, _ = lint(aev, nex, only=("budget",), say=out.append, subchecks={"budget": [
            py, "-c", "import sys; print('over  A place\\'s `AGENTS.md` · NEXUS/x/Config/AGENTS.md: 71 lines (budget 50)'); "
                      "sys.exit(1)"]})
        case("a check it runs that names a shut path: exit 2, and the line is not shown",
             code == 2 and "Config" not in "\n".join(out))
        # The vault's hook at a commit with -a: git's index variable is the vault's, not Aevifex's.
        os.environ["GIT_INDEX_FILE"] = str(nex / ".git" / "index")
        try:
            out = []
            code, reported, _ = lint(aev, nex, only=("version", "paths"), say=out.append, subchecks={})
        finally:
            os.environ.pop("GIT_INDEX_FILE", None)
        case("in the vault's hook, git's index variable reads the vault alone",
             any("skills/one/SKILL.md: a version typed" in s for _, _, s, _ in reported)
             and not any("Aevifex:00-09" in s for _, _, s, _ in reported))
        # --list-waiting keeps a whole file's line while it still holds reports.
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            list_waiting(aev, nex, only=OWN, subchecks={})
        case("--list-waiting keeps a whole file's line, and drops what no longer occurs",
             "waits for step 9.8: file NEXUS/00-09_System/00_Index/filewait.md" in buf.getvalue()
             and "gone.md: `x.md`" not in buf.getvalue())
        # [desk]: a desk line worded otherwise than KINDS.md's
        desk = (aev / DESK).read_text("utf-8")
        (aev / DESK).write_text(desk.replace("read it first.", "read it whole, first."), encoding="utf-8")
        out = []
        code, reported, _ = lint(aev, nex, only=("desk",), say=out.append, subchecks={})
        (aev / DESK).write_text(desk, encoding="utf-8")
        case("[desk] a kinds line worded otherwise than KINDS.md's", code == 1
             and any("the kinds line «Pointer»: worded differently" in s for _, _, s, _ in reported))

        # A clean run, and the ways it cannot run.
        for rel in ("00-09_System/00_Index/README.md", "00-09_System/00_Index/waits.md",
                    "00-09_System/02_Office/blueprint/now.md", "00-09_System/00_Index/more.md",
                    "40-49_Projects/48_Solo/AGENTS.md", "00-09_System/00_Index/quoted.md",
                    "40-49_Projects/42_Group/gamma/AGENTS.md"):
            (nex / rel).write_text("# Clean\n\nSee `TREE.md`.\n", encoding="utf-8")
        (aev / "skills/one/SKILL.md").write_text("# One\n", encoding="utf-8")
        (aev / "docs/notes.md").write_text("# Notes\n", encoding="utf-8")
        (aev / "tools/kept.py").write_text("# code\n", encoding="utf-8")
        for name in ("2026-10-02-smith-good-card-title.md", "2026-10-03-wrong-name.md"):
            (nex / "00-09_System/04_Sources/cards" / name).unlink()
        for rel in ("20-29_Other-domains/23_Tools/Tutorial Docker.md", "20-29_Other-domains/23_Tools/Cómo.md",
                    "20-29_Other-domains/24_Bad&Name/x.md", "20-29_Other-domains/25_lower-start/x.md",
                    "20-29_Other-domains/31_Elsewhere/x.md", "55_Top/x.md", "20-29_Other-domains/23_Tools/notes.md"):
            (nex / rel).unlink()
        w(nex, KEEPER_RECEIPTS, "".join(f"{datetime.date.today().isoformat()} 09:00 UTC · {s} · checked 1 · found 0\n"
                                        for s in KEEPER_SCOPES))
        subprocess.run(["git", "-C", str(aev), "add", "-A"], check=True)
        # git reads every file it indexes, and the planted final set is unreadable on purpose: it is
        # opened for the add alone. Root reads it anyway, so only a run as a user proves this.
        final.chmod(0o600)
        subprocess.run(["git", "-C", str(nex), "add", "-A"], check=True)
        final.chmod(0)
        out = []
        code, reported, waiting = lint(aev, nex, only=OWN, say=out.append, subchecks={})
        if os.environ.get("LINT_SELFTEST_SHOW"):
            print("\n".join(out))
        case("a clean house: exit 0, the waiting project still listed", code == 0 and not reported and waiting)
        for rel, label in ((RULES, "RULES.md"), (MAP, "MAP.md")):
            saved = (nex / rel).read_text("utf-8")
            (nex / rel).unlink()
            out = []
            code, _, _ = lint(aev, nex, only=OWN, say=out.append, subchecks={})
            case(f"no {label}: could not run", code == 2)
            (nex / rel).write_text(saved, encoding="utf-8")
        saved = (nex / RULES).read_text("utf-8")
        (nex / RULES).write_text(saved.replace("`\\bOldname\\b`", "`(unclosed`"), encoding="utf-8")
        out = []
        code, _, _ = lint(aev, nex, only=OWN, say=out.append, subchecks={})
        case("a retired term whose pattern does not compile: could not run", code == 2)
        (nex / RULES).write_text(saved, encoding="utf-8")
        wf = nex / WAITING
        wf.write_text("a line in no form\n", encoding="utf-8")
        out = []
        code, _, _ = lint(aev, nex, only=OWN, say=out.append, subchecks={})
        case("a waiting line not in its form: could not run", code == 2)
        wf.unlink()
        (nex / MAP).write_text("# MAP\n\n## Private\n\nnothing named\n", encoding="utf-8")
        out = []
        code, _, _ = lint(aev, nex, only=OWN, say=out.append, subchecks={})
        case("MAP.md with no private path that exists: could not run", code == 2)
        out = []
        code, _, _ = lint(aev, Path(tmp) / "nowhere", only=OWN, say=out.append, subchecks={})
        case("no vault: could not run", code == 2)
        secret.chmod(0o600)
        final.chmod(0o600)

    failed = [n for n, ok in results if not ok]
    print(f"{len(results) - len(failed)} of {len(results)} planted cases gave their own result")
    return not failed


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--aevifex", default=str(HERE.parent), help="Aevifex's folder (default: this tool's repository)")
    ap.add_argument("--nexus", help="the vault (default: AEVIFEX_VAULT, or NEXUS inside Aevifex)")
    ap.add_argument("--only", help="the families to run, by name, comma-separated: " + ", ".join(FAMILIES))
    ap.add_argument("--list-waiting", action="store_true", help="print the waiting file's lines that still occur")
    ap.add_argument("--keys", action="store_true", help="print each report as a waiting line, its step a `?`")
    ap.add_argument("--quiet", action="store_true", help="count what waits without listing it, as the hook at commit does")
    ap.add_argument("--selftest", action="store_true", help="plant each finding and check it fires as itself")
    args = ap.parse_args()
    if args.selftest:
        return 0 if selftest() else 1
    nexus = args.nexus or os.environ.get("AEVIFEX_VAULT") or str(Path(args.aevifex) / "NEXUS")
    only = FAMILIES
    if args.only:
        only = tuple(f.strip() for f in args.only.split(",") if f.strip())
        bad = [f for f in only if f not in FAMILIES]
        if bad:
            print(f"could not run: unknown families: {', '.join(bad)}")
            return 2
    if args.list_waiting:
        return list_waiting(args.aevifex, nexus)
    code, _, _ = lint(args.aevifex, nexus, only=only, keys=args.keys, quiet=args.quiet)
    return code


if __name__ == "__main__":
    sys.exit(main())
