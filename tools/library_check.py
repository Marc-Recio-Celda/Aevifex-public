#!/usr/bin/env python3
"""Check that the library stays locatable: its links resolve, and what of the reference sources no note cites.

    python3 library_check.py --nexus NEXUS_DIR [--settings FILE] [--coverage] [--catalogue]
    python3 library_check.py --nexus NEXUS_DIR [--settings FILE] --list-waiting
    python3 library_check.py --selftest

Which files: the library's pieces as `catalogue.py` finds them, with its settings and its list of
what is never read (a security folder, a `Config` or `Configuration` folder, a finance folder, any
`denylist.txt` or `.env`, and his life's folders), dropped by name before anything is opened, in any
case and wherever they sit: the knowledge notes, the domains' indexes, the cards, the projects'
decision logs and lessons, what `gather` left in the notebook, the office's decision log, the room
of the sources' `README.md`, and the catalogue's own files. The room's own files, which git
ignores, are looked for on the disk, since its PDFs and their text live there. A file is opened
only when its real path, links followed, lies in the vault and passes the same list.

What it reports, each a report and never a block (RULES.md, "The checks"):
  1. a link, `[[target]]`, that resolves to no file, as Obsidian resolves it: by its path, by its
     name, or by a note's alias, in any case; or, for a file git ignores, such as a pasted image,
     by the file on the disk beside the note, where the house keeps it (RULES.md, "A pasted image
     stays out of git"), which is checked only for being there, never opened;
  2. a link to a heading, `[[note#heading]]` (or `[[note#heading#sub]]`), whose file has no such
     heading, compared as Obsidian does, without regard to case or punctuation; and a link to a
     block, `[[note#^id]]`, whose file has no such block;
  3. a link to a PDF's page, `[[file.pdf#page=N]]`, past the PDF's last page, where `pdfinfo` can
     count its pages here; a PDF the room does not hold on this machine is listed as not checked,
     since on the lab's server or in the cloud the sources are not there;
  4. a link into a folder the library never reads, which it names without opening;
  5. a file of the library it would not open: a link that leaves the vault or enters a private
     folder, or a file removed from the disk but not with `git rm`;
  6. with --catalogue, every catalogue file that differs from its rebuild (`catalogue.py --check`).
What waits for the library's rebuild (R5, 2026-10-01): the old notes' links that lead nowhere,
which the owner chose to leave, since the rebuild replaces each note with its own links («No creo que
se deban arreglar, las nuevas notas ya llevarán sus enlaces a todo aevifex bien hechos»). The list
`library-waiting.txt`, beside the catalogue's folder (`00-09_System/00_Index/`), names them, a
report a line, as the check prints it after `REPORT `; a report it names is counted as waiting, not
reported. Only a link to nothing, or a heading or a block its file lacks, in a file of the
knowledge areas may wait: any other line is reported, and a line that no longer occurs is counted.
--list-waiting prints the list's lines, a line each: with no list, the reports that may wait, which
`> 00-09_System/00_Index/library-waiting.txt` makes the list at the move; with one, only those of
its lines that still occur, so that writing it again only prunes it, and a new dead link is never
swallowed. The check itself writes nothing.

And it lists, without reporting them: with --coverage, for each primary source text in the room
(its markdown beside the PDFs), the headings no note cites, so that a section of a source left out
of every summary shows (R13, his worry of 2026-10-01: «si una parte importante se queda fuera de la
guía, nada la indexa y nada la lee»). A heading counts as cited by a link to it, or by its whole
words in a line of a note's Sources section that names its file.

Exit status: 0 when nothing is reported; 1 when something is, which is a report; 2 when it could
not run (no vault, no settings it can read, git failing, a setting that leaves the vault or enters
a private folder, or any other error), which is never a pass. --selftest plants each fault and each
listing, and exits 0 only if each one fires as itself and nothing private is opened.

Why it exists: the librarian's check (R13, NEXUS/90_Office/blueprint/debate-r13.md): «que todos
los libros permanezcan localizables», done by a script, as the owner chose for the facts in R2.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalogue as cat  # noqa: E402  (beside this file)

HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
LINK = re.compile(r"\[\[([^\]|#]+)((?:#[^\]|]*)?)(?:\|[^\]]*)?\]\]")
TEXT_SOURCES = (".md",)
WAITING_FILE = "library-waiting.txt"  # beside the catalogue's folder: what waits for the library's rebuild (R5)
MAY_WAIT = (": a link to nothing, ", ": a heading its file does not have, ", ": a block its file does not have, ")


def norm(text):
    """A heading, or a link's anchor, as Obsidian compares them: case and punctuation do not count."""
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]|_", " ", text)).strip().casefold()


def headings(text, min_level=1):
    out, fence = [], False
    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
            continue
        m = HEADING.match(line)
        if m and not fence and len(m.group(1)) >= min_level:
            out.append(m.group(2))
    return out


def sections(line):
    """The sections a Sources line names by their words, as the note template writes them: after the source's
    title and path, separated by semicolons, each followed by its links in parentheses."""
    rest = re.sub(r"^\s*[-*]\s+(?:\*\*[^*]*\*\*)?\s*(?:\(`[^`]*`\))?\s*:?", "", line)
    rest = re.sub(r"\[\[[^\]]*\]\]|\[[^\]]*\]\([^)]*\)", "", rest)
    return {norm(re.sub(r"\([^)]*\)", "", seg)) for seg in rest.split(";")} - {""}


def room_files(nexus, settings, reader):
    """The room of the sources' files on this disk, git-ignored ones included, and apart the names of those it
    will not open: a private one, or a link that leads out of the vault or into a private folder."""
    room = Path(nexus) / settings["sources"]
    out, refused = [], set()
    if room.is_dir() and not room.is_symlink():
        for dirpath, dirnames, filenames in os.walk(room):
            rel_dir = Path(dirpath).relative_to(nexus).as_posix()
            dirnames[:] = sorted(d for d in dirnames if not d.startswith(".")
                                 and not cat.never(f"{rel_dir}/{d}/x", reader.with_life))
            for f in sorted(filenames):
                rel = f"{rel_dir}/{f}"
                if reader.check(rel) is None:
                    out.append(rel)
                else:
                    refused |= {f.casefold(), PurePosixPath(f).stem.casefold()}
    return out, refused


def pieces_files(files, settings):
    """The library's own files, whose links are checked: the pieces' files, and the catalogue's."""
    roots = settings["knowledge"] + settings["indexes"] + settings["cards"] + [settings["gathered"]]
    out_root = settings["out"].rstrip("/")
    out = []
    for rel in files:
        name = PurePosixPath(rel).name
        if not name.endswith(".md"):
            continue
        if cat.under(rel, [out_root]) or rel == settings["sources"].rstrip("/") + "/README.md" or rel in settings["logs"]:
            out.append(rel)
        elif cat.not_a_piece(rel):
            continue
        elif cat.under(rel, roots):
            out.append(rel)
        elif cat.under(rel, settings["projects"]) and name in ("lessons.md", *cat.LOG_NAMES):
            out.append(rel)
    return out


def pdf_pages(path):
    tool = shutil.which("pdfinfo")
    if not tool:
        return None
    try:
        out = subprocess.run([tool, str(path)], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"^Pages:\s+(\d+)", out, re.M)
    return int(m.group(1)) if m else None


def may_wait(report, settings):
    """A link to nothing, or a heading or a block its file lacks, in a file of the knowledge areas."""
    return any(k in report for k in MAY_WAIT) and cat.under(report.split(": ", 1)[0], settings["knowledge"])


def waiting_list(nexus, settings):
    """(its path in the vault, the set of its lines), or (its path, None) when there is no list. The
    list sits beside the catalogue's folder; a link is never followed to it."""
    rel = str(PurePosixPath(settings["out"]).parent / WAITING_FILE)
    f = nexus / rel
    if any((nexus / PurePosixPath(*PurePosixPath(rel).parts[:i])).is_symlink()
           for i in range(1, len(PurePosixPath(rel).parts) + 1)) or not f.is_file():
        return rel, None
    lines = set()
    for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            lines.add(line[len("REPORT "):] if line.startswith("REPORT ") else line)
    return rel, lines


def check(nexus, settings_path, coverage=False, catalogue=False, with_life=False, say=print, list_waiting=False):
    nexus = Path(nexus).resolve()
    if not (nexus / ".git").exists():
        raise cat.Unrunnable(f"not a git repository: {nexus}")
    settings = cat.load_settings(nexus, settings_path)
    every, why, reader, ctx = cat.survey(nexus, settings, with_life)
    room = settings["sources"].rstrip("/") + "/"
    in_room, refused = room_files(nexus, settings, reader)
    known = sorted({f for f in every if why[f] is None} | set(in_room))
    by_path, by_name = {}, {}
    for f in known:
        p = PurePosixPath(f)
        for key in {f.casefold(), (str(p.with_suffix("")) if p.suffix == ".md" else f).casefold()}:
            by_path.setdefault(key, f)
        for key in {p.name.casefold(), (p.stem if p.suffix == ".md" else p.name).casefold()}:
            by_name.setdefault(key, []).append(f)
    texts = {}

    def text_of(rel):
        if rel not in texts:
            texts[rel] = reader.read(rel) or ""
        return texts[rel]
    for f in known:  # Obsidian resolves a note's aliases too; the room's texts carry none
        if f.endswith(".md") and (not f.startswith(room) or cat.under(f, settings["cards"])):
            meta, _ = cat.frontmatter(text_of(f))
            for a in cat.listed(meta.get("aliases")) + cat.listed(meta.get("alias")):
                by_name.setdefault(a.casefold(), []).append(f)
    room_here = any(f.startswith(room) and not cat.under(f, settings["cards"]) and f != room + "README.md"
                    for f in in_room)

    def resolve(target, src):
        t = target.strip().replace("\\", "/").casefold()
        if t in by_path:
            return by_path[t]
        hits = by_name.get(PurePosixPath(t).name, [])
        if not hits:
            return None
        here = str(PurePosixPath(src).parent)
        return sorted(set(hits), key=lambda f: (str(PurePosixPath(f).parent) != here, len(f), f))[0]

    def beside(target, src):
        """A file git ignores, such as a pasted image, on the disk beside its note: looked for, never opened."""
        t = target.strip().replace("\\", "/")
        if not t or t.startswith("/") or ".." in PurePosixPath(t).parts or t.casefold().endswith(".md"):
            return None
        rel = str(PurePosixPath(src).parent / t)
        if reader.check(rel) is not None:
            return None
        full = nexus / rel
        try:
            real = full.resolve()
        except OSError:
            return None
        return rel if full.is_file() and (real == nexus or nexus in real.parents) else None

    heads_cache = {}

    def heads_of(rel):
        if rel not in heads_cache:
            heads_cache[rel] = {norm(h) for h in headings(text_of(rel))}
        return heads_cache[rel]

    reports, unchecked = [], []
    library = pieces_files([f for f in every if not cat.dropped(f, settings, with_life)], settings)
    for rel in library:
        if not reader.ok(rel):
            continue
        text = text_of(rel)
        for m in LINK.finditer(cat.prose(text)):
            target, anchor = m.group(1).strip(), m.group(2).lstrip("#").strip()
            shown = f"[[{target}{m.group(2)}]]"
            if cat.private_mention(target, ctx) or PurePosixPath(target.casefold()).name in refused:
                reports.append(f"{rel}: a link into a folder the library never reads, [[{target}]]")
                continue
            hit = resolve(target, rel) or beside(target, rel)
            if not hit:
                if not room_here and not target.casefold().endswith(".md") and "." in PurePosixPath(target).name:
                    unchecked.append(f"{rel}: [[{target}]], the room of the sources is not on this machine")
                else:
                    reports.append(f"{rel}: a link to nothing, [[{target}]]")
                continue
            if hit.casefold().endswith(".pdf") and anchor.startswith("page="):
                n = re.match(r"page=(\d+)", anchor)
                pages = pdf_pages(nexus / hit)
                if pages is None:
                    unchecked.append(f"{rel}: {shown}, its pages could not be counted here")
                elif not n or not 1 <= int(n.group(1)) <= pages:
                    reports.append(f"{rel}: page {n.group(1) if n else '?'} of a PDF of {pages} pages, {shown}")
                continue
            if not anchor or not hit.endswith(".md"):
                continue
            last = anchor.split("#")[-1].strip()
            if last.startswith("^"):
                if not re.search(r"\^" + re.escape(last[1:]) + r"\s*$", text_of(hit), re.M):
                    reports.append(f"{rel}: a block its file does not have, {shown}")
            elif norm(last) not in heads_of(hit):
                reports.append(f"{rel}: a heading its file does not have, {shown}")
    wrel, wait = waiting_list(nexus, settings)
    if list_waiting:  # the list's lines: with no list, what may wait; with one, what of it still occurs
        for r in reports:
            if may_wait(r, settings) and (wait is None or r in wait):
                say(r)
        return 0
    waited, gone = [], []
    if wait is not None:
        kept = []
        for r in reports:
            (waited if r in wait and may_wait(r, settings) else kept).append(r)
        reports = kept + [f"{wrel}: a line that may not wait, {w}" for w in sorted(wait) if not may_wait(w, settings)]
        gone = sorted(w for w in wait if may_wait(w, settings) and w not in waited)
    for s in reader.skipped:
        reports.append(f"not opened: {s}")
    if catalogue:
        said = []
        if cat.run(nexus, settings_path, "check", with_life, said.append) != 0:
            reports.extend(f"the catalogue: {x}" for x in said if not x.endswith(" differ.") and not x.startswith("not read: "))
    for r in reports:
        say(f"REPORT {r}")
    for u in unchecked:
        say(f"not checked: {u}")
    if waited:
        say(f"waiting: {len(waited)} links of the old notes wait for the library's rebuild, as {wrel} lists them")
    if gone:
        say(f"waiting: {len(gone)} lines of {wrel} no longer occur; --list-waiting gives the list without them")
    if coverage:
        texts_in_room = [f for f in known if f.startswith(room) and f.endswith(TEXT_SOURCES)
                         and not cat.under(f, settings["cards"]) and f != room + "README.md"]
        stems = {}
        for f in texts_in_room:
            stems.setdefault(PurePosixPath(f).stem.casefold(), []).append(f)
        linked, cited = set(), {}
        for rel in library:
            if not cat.under(rel, settings["knowledge"]):
                continue
            body = cat.prose(text_of(rel))
            for m in LINK.finditer(body):
                anchor = m.group(2).lstrip("#").strip()
                hit = resolve(m.group(1), rel) if anchor else None
                if hit:
                    linked.add((hit, norm(anchor.split("#")[-1])))
            sec = re.search(r"(?ms)^## Sources\s*\n(.*?)(?=^## |\Z)", body)
            for line in (sec.group(1).splitlines() if sec else []):
                low = line.casefold()
                named = [f for f in texts_in_room if f[len(room):].casefold() in low
                         or str(PurePosixPath(f[len(room):]).with_suffix("")).casefold() in low]
                if not named:
                    named = [fs[0] for st, fs in stems.items() if len(fs) == 1 and re.search(
                        r"(?<!\w)" + re.escape(st) + r"(?!\w)", low)]
                for f in named:
                    cited.setdefault(f, set()).update(sections(line))
        for rel in texts_in_room:
            hs = headings(text_of(rel), min_level=2)
            named_sections = cited.get(rel, set())
            left = [h for h in hs if (rel, norm(h)) not in linked and norm(h) not in named_sections]
            if hs:
                say(f"coverage: {rel}: {len(hs) - len(left)} of {len(hs)} headings cited")
                for h in left[:40]:
                    say(f"  not cited: {h}")
                if len(left) > 40:
                    say(f"  and {len(left) - 40} more")
    say(f"{len(reports)} reported, {len(unchecked)} not checked here.")
    return 1 if reports else 0


# ---------------------------------------------------------------- self-test

def tiny_pdf(pages):
    """A valid PDF of `pages` empty pages, written by hand, so that `pdfinfo` can count them."""
    objs = ["<< /Type /Catalog /Pages 2 0 R >>",
            "<< /Type /Pages /Kids [%s] /Count %d >>" % (" ".join(f"{3 + i} 0 R" for i in range(pages)), pages)]
    objs += ["<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>"] * pages
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    return out + f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()


def selftest():
    results = []

    def expect(name, cond):
        results.append((name, bool(cond)))
        print(f"{'ok  ' if cond else 'FAIL'} {name}")

    with tempfile.TemporaryDirectory() as tmp:
        root = cat.git_init(Path(tmp) / "NEXUS")
        cat.plant(root, {
            ".gitignore": "00-09_System/04_Sources/*\n!00-09_System/04_Sources/cards/\n!00-09_System/04_Sources/README.md\n"
                          "Pasted image *.png\n",
            "10-19_Data-science/14/PCA.md":
                "# PCA\n\n## Ideas\n\nSee [[KMeans]], [[kmeans#steps]], [[KMeans#Steps#Deeper]], [[Missing-note]], "
                "[[KMeans#No such]], [[K-means clustering]], [[KMeans#Only in a fence]], [[KMeans#^b1]], [[KMeans#^b9]] "
                "and [[10-19_Data-science/14/KMeans.md]].\n\n```\n[[Only-an-example]]\n```\n<!-- [[Another-example]] -->\n\n"
                "[[KMeans#Steps in order]] and [[Peek]].\n\n![[Pasted image 1.png]] ![[Pasted image 2.png]]\n\n"
                "## Sources\n\n- **Reference** (`Refs/Stats.md`): Principal Components; "
                "[[Stats#Decision: Trees]]; [[Stats.pdf#page=2]]; [[Stats.pdf#page=3]]; "
                "[[Stats.pdf#page=2&zoom=50]]; [[Absent.pdf#page=2]]; about networks and datasets\n"
                "- [[2026-09-29-acme-tool-guide]]\n- [[machines]]\n- [[00-09_System/06_Security/notes]]\n",
            "10-19_Data-science/14/KMeans.md":
                "---\naliases:\n  - K-means clustering\n---\n\n# K-means\n\n## Steps\n\n### Deeper\n\nAssign, update. ^b1\n\n"
                "## Steps: in order\n\n"
                "```\n## Only in a fence\n```\n",
            "10-19_Data-science/14/Leak.md": "# Leak\n",
            "00-09_System/04_Sources/cards/2026-09-29-acme-tool-guide.md": "# Acme, Tool guide\n\n- **Summary:** it runs.\n",
            "00-09_System/04_Sources/README.md": "# The room\n\nSee [[No-such-folder-note]].\n",
            "00-09_System/02_Office/DECISIONS.md": "# Decisions\n\n### D1\n\n- **Theory:** [[Nowhere-theory]]\n",
            "00-09_System/00_Index/Config/machines.md": f"# {cat.SECRET}\n",
            "00-09_System/06_Security/notes.md": f"# {cat.SECRET}\n\n## {cat.SECRET} as a heading\n",
            "40-49_Projects/42_Mine/Alpha/nexus/lessons.md": "# lessons\n\n### L1 — x\n\n- **Notes:** [[PCA]], [[Nowhere]]\n",
            "40-49_Projects/44_Finance/Budget/nexus/lessons.md": f"# {cat.SECRET}\n\n### L1\n\n- **Notes:** [[Nowhere-private]]\n",
        })
        os.remove(root / "10-19_Data-science/14/Leak.md")  # removed from the disk, not with git rm
        (root / "10-19_Data-science/14/Pasted image 1.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00")  # beside its note, ignored
        sources = root / "00-09_System/04_Sources"
        (sources / "Refs").mkdir(parents=True)
        (sources / "Refs/Stats.md").write_text(
            "# Statistics\n\n## Principal Components\n\n## Decision: Trees\n\n## Net\n\n## Data\n\n"
            "## Data Models\n", encoding="utf-8")
        (sources / "Refs/Stats.pdf").write_bytes(tiny_pdf(2))
        (sources / "Finance").mkdir()
        (sources / "Finance/statement.md").write_text(f"# {cat.SECRET}\n\n## {cat.SECRET}\n", encoding="utf-8")
        (sources / "Refs/.env").write_text(cat.SECRET)
        os.symlink("../../06_Security/notes.md", sources / "Refs/Peek.md")
        said = []
        code = check(root, None, coverage=True, say=said.append)
        out = "\n".join(said)
        expect("a link resolves by its name, in any case, and by a full path with .md",
               "[[KMeans]]" not in out and "[[kmeans#steps]]" not in out and "KMeans.md]]" not in out)
        expect("a link resolves by a note's alias", "K-means clustering" not in out)
        expect("a link to nothing is reported; one in a code block or a comment is an example",
               "a link to nothing, [[Missing-note]]" in out and "example" not in out)
        expect("a nested heading resolves by its last part", "Deeper" not in out)
        expect("a heading its file lacks is reported, and one only inside a code fence is lacked",
               "a heading its file does not have, [[KMeans#No such]]" in out
               and "a heading its file does not have, [[KMeans#Only in a fence]]" in out)
        expect("a block its file has passes; one it lacks is reported",
               "[[KMeans#^b1]]" not in out and "a block its file does not have, [[KMeans#^b9]]" in out)
        expect("a heading resolves without regard to its punctuation, as Obsidian links it",
               "Decision: Trees]]" not in out and "Steps in order" not in out)
        expect("a link to a file of the room the check will not open is named as private",
               "a link into a folder the library never reads, [[Peek]]" in out)
        expect("a link to a card resolves", "acme-tool-guide" not in out)
        expect("a pasted image git ignores resolves beside its note; one missing there is reported",
               "Pasted image 1.png" not in out and "a link to nothing, [[Pasted image 2.png]]" in out)
        expect("a lesson's link to nothing is reported", "a link to nothing, [[Nowhere]]" in out)
        expect("the office's log and the room's README are checked",
               "[[Nowhere-theory]]" in out and "[[No-such-folder-note]]" in out)
        expect("a link into a private folder is named, not opened",
               "a link into a folder the library never reads, [[machines]]" in out
               and "a link into a folder the library never reads, [[00-09_System/06_Security/notes]]" in out
               and cat.SECRET not in out and "Nowhere-private" not in out)
        expect("a file removed from the disk but not with git rm is reported", "Leak.md: not on this disk" in out)
        expect("where the room is here, a link to a PDF it lacks is reported", "a link to nothing, [[Absent.pdf]]" in out)
        if shutil.which("pdfinfo"):
            expect("a page past a PDF's last is reported; one within passes, extra parameters aside",
                   "page 3 of a PDF of 2 pages" in out and "page 2 of" not in out and "zoom" not in out)
        else:
            expect("without pdfinfo, the PDF's pages are listed as not checked", "its pages could not be counted here" in out)
        expect("a reported fault exits 1", code == 1)
        expect("coverage: a heading cited by a link, or by its words in a Sources line naming its file",
               "not cited: Principal Components" not in out and "not cited: Decision: Trees" not in out)
        expect("coverage: a short heading inside longer words is not cited", "not cited: Net" in out
               and "not cited: Data" in out and "not cited: Data Models" in out)
        expect("the room's private folders, .env and links out are never opened",
               cat.SECRET not in out and "statement" not in out
               and not [x for x in said if "Peek" in x and "never reads, [[Peek]]" not in x])
        # the catalogue, written and then edited by hand, and its own links checked
        cat.plant(root, {"10-19_Data-science/14/Leak.md": "# Leak\n"}, commit=False)
        cat.run(root, None, "write", False, said.append)
        said = []
        check(root, None, catalogue=True, say=said.append)
        expect("the catalogue's own links resolve", not [x for x in said if "Compiled" in x and "REPORT" in x])
        f = root / "00-09_System/00_Index/Compiled/catalogue.md"
        f.write_text(f.read_text() + "[[Broken-in-catalogue]]\n")
        said = []
        check(root, None, catalogue=True, say=said.append)
        expect("with --catalogue, a catalogue file edited by hand is reported, and its broken link too",
               any("the catalogue: differs from its rebuild" in x for x in said)
               and any("[[Broken-in-catalogue]]" in x for x in said))
        # a clean vault passes
        clean_root = cat.git_init(Path(tmp) / "CLEAN")
        cat.plant(clean_root, {"10-19_Data-science/a/A.md": "# A\n\n[[B]]\n", "10-19_Data-science/a/B.md": "# B\n"})
        said = []
        expect("a vault with no fault exits 0", check(clean_root, None, say=said.append) == 0)
        cat.plant(clean_root, {"10-19_Data-science/a/C.md": "# C\n\n## Sources\n\n[[Book.pdf#page=4]]\n"})
        said = []
        code = check(clean_root, None, say=said.append)
        expect("where the room is not here, a PDF link is listed as not checked, not reported",
               code == 0 and any("the room of the sources is not on this machine" in x for x in said))
        # what waits for the library's rebuild (R5)
        cat.plant(clean_root, {"10-19_Data-science/a/Old.md": "# Old\n\n[[Old-missing]] and [[B#No such]], [[00-09_System/06_Security/notes]]\n",
                               "10-19_Data-science/a/New.md": "# New\n\n[[New-missing]]\n",
                               "40-49_Projects/42_Mine/Alpha/nexus/lessons.md": "# l\n\n### L1\n\n- **Notes:** [[Lesson-missing]]\n"})
        listed = []
        check(clean_root, None, say=listed.append, list_waiting=True)
        expect("--list-waiting gives the knowledge areas' dead links and headings, and no lesson's",
               "10-19_Data-science/a/Old.md: a link to nothing, [[Old-missing]]" in listed
               and "10-19_Data-science/a/Old.md: a heading its file does not have, [[B#No such]]" in listed
               and not [x for x in listed if "Lesson-missing" in x or x.startswith(("REPORT", "waiting"))])
        cat.plant(clean_root, {"00-09_System/00_Index/library-waiting.txt":
                               "# what waits for the library's rebuild\n"
                               "10-19_Data-science/a/Old.md: a link to nothing, [[Old-missing]]\n"
                               "REPORT 10-19_Data-science/a/Old.md: a heading its file does not have, [[B#No such]]\n"
                               "10-19_Data-science/a/Gone.md: a link to nothing, [[Long-gone]]\n"
                               "10-19_Data-science/a/Old.md: a link into a folder the library never reads, [[00-09_System/06_Security/notes]]\n"
                               "40-49_Projects/42_Mine/Alpha/nexus/lessons.md: a link to nothing, [[Lesson-missing]]\n"})
        said = []
        code = check(clean_root, None, say=said.append)
        out = "\n".join(said)
        expect("a dead link the list names waits; a new one is reported",
               "[[Old-missing]]" not in out and "[[B#No such]]" not in out
               and "REPORT 10-19_Data-science/a/New.md: a link to nothing, [[New-missing]]" in out and code == 1)
        expect("the waiting are counted, and a line that no longer occurs is counted too",
               "waiting: 2 links of the old notes wait" in out and "waiting: 1 lines of" in out)
        expect("a line of a kind that may not wait is reported, and its report stays",
               "a line that may not wait, 10-19_Data-science/a/Old.md: a link into a folder" in out
               and "REPORT 10-19_Data-science/a/Old.md: a link into a folder the library never reads" in out)
        expect("a lesson's dead link may not wait: the line is reported, and the link too",
               "a line that may not wait, 40-49_Projects/42_Mine/Alpha/nexus/lessons.md" in out
               and "REPORT 40-49_Projects/42_Mine/Alpha/nexus/lessons.md: a link to nothing, [[Lesson-missing]]" in out)
        listed = []
        check(clean_root, None, say=listed.append, list_waiting=True)
        expect("with a list, --list-waiting only prunes it: no new dead link, no line that no longer occurs",
               sorted(listed) == ["10-19_Data-science/a/Old.md: a heading its file does not have, [[B#No such]]",
                                  "10-19_Data-science/a/Old.md: a link to nothing, [[Old-missing]]"])
        expect("a comment in the list is not one of its lines", "what waits for the library" not in out)
        cat.plant(clean_root, {"00-09_System/00_Index/library-waiting.txt":
                               "10-19_Data-science/a/Old.md: a link to nothing, [[Old-missing]]\n"
                               "10-19_Data-science/a/Old.md: a heading its file does not have, [[B#No such]]\n"
                               "10-19_Data-science/a/New.md: a link to nothing, [[New-missing]]\n"})
        cat.plant(clean_root, {"10-19_Data-science/a/Old.md": "# Old\n\n[[Old-missing]] and [[B#No such]]\n",
                               "40-49_Projects/42_Mine/Alpha/nexus/lessons.md": "# l\n\n### L1\n\n- **Notes:** [[B]]\n"})
        said = []
        expect("with every dead link waiting, the check exits 0", check(clean_root, None, say=said.append) == 0)
        os.remove(clean_root / "00-09_System/00_Index/library-waiting.txt")
        cat.plant(clean_root, {"00-09_System/00_Index/elsewhere.txt": "10-19_Data-science/a/Old.md: a link to nothing, [[Old-missing]]\n"})
        os.symlink(clean_root / "00-09_System/00_Index/elsewhere.txt", clean_root / "00-09_System/00_Index/library-waiting.txt")
        said = []
        check(clean_root, None, say=said.append)
        expect("a list that is a link is not read", any("[[Old-missing]]" in x for x in said))
        try:
            check(Path(tmp) / "nowhere", None, say=said.append)
            expect("cannot run outside a git repository", False)
        except cat.Unrunnable:
            expect("cannot run outside a git repository", True)
    failed = [n for n, ok in results if not ok]
    print(f"{len(results) - len(failed)} of {len(results)} planted cases gave their own result")
    return 1 if failed else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--nexus")
    ap.add_argument("--settings", help="the settings file, relative to the vault (00-09_System/00_Index/catalogue.toml)")
    ap.add_argument("--coverage", action="store_true", help="list source headings no note cites")
    ap.add_argument("--catalogue", action="store_true", help="also report a catalogue file that differs from its rebuild")
    ap.add_argument("--with-life", action="store_true", help="read the life folders too: only the owner passes it")
    ap.add_argument("--list-waiting", action="store_true",
                    help="print the knowledge areas' dead links, a line each, for library-waiting.txt; writes nothing")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.nexus:
        print("cannot run: give --nexus", file=sys.stderr)
        return 2
    try:
        return check(a.nexus, a.settings, a.coverage, a.catalogue, a.with_life, list_waiting=a.list_waiting)
    except cat.Unrunnable as e:
        print(f"cannot run: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # anything unforeseen is never a pass
        print(f"cannot run: {type(e).__name__}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
