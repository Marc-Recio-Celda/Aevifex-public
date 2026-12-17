#!/usr/bin/env python3
"""Check whether the official pages behind the library's cards changed, without a model.

    python3 pages_check.py --copies DIR --cards DIR [--list FILE] [--max-age DAYS] [--force] [--write]
    python3 pages_check.py --copies DIR --cards DIR --baseline [--write]
    python3 pages_check.py --selftest

The list (`pages.tsv`, beside this script unless --list names another) has one page per
line: a short name (letters, digits and hyphens), the address of the page's own markdown,
the id of the card that quotes it, the latest one, and, when a change was read and needed no
new card, the day it was read, separated by tabs. Lines starting with `#` are comments.

The copies live in DIR, out of git, in the vault's room of the sources, which is a record
by its place (KINDS.md): the pages are their publishers', and a card keeps only short
quotes (B8). Nothing in DIR is ever changed or removed; the script only adds:
  - `<name>/<YYYY-MM-DD>.md`, the page as fetched that day, when it differs from the last;
  - `<name>/<YYYY-MM-DD>.diff`, what changed from the version before;
  - `checks.log`, one line per run that wrote: the day, and what it found.

What a run does, dry by default (it prints what it would add; --write adds it):
  - When the log's last "unchanged" line is younger than --max-age days (7 unless given),
    it says so and fetches nothing. --force checks anyway.
  - Otherwise it fetches every page, refusing an address that redirects elsewhere, a body
    that is not markdown or plain text, and an empty one, and compares each page with its
    last version. Every quote of the card that `pages.tsv` names is looked for in the page,
    with the links' markup taken out, and each one missing is listed.
    - A page with no version yet: without --baseline the run could not check it (exit 2).
      With --baseline its first version is added, and its card's quotes are checked
      against it: all found, the page agrees with its card. That holds whatever day the
      baseline is taken: a first version has no diff a card could be written from, so it
      never waits for one, even when it is newer than its card (until 2026-11-28 it did,
      for ever, unless the list's fourth column was filled by hand: the rebuild's 5.7c).
    - A page that differs from its last version: the new version and its diff are added.
      A model then reads the diff alone. If the change touches what a card says, it writes
      a new card for the page, which names the last one in Adds to (a later reading of the
      same work, B8), and puts the new card's id in `pages.tsv`; if not, one line in the
      agents' sheet says so, and the day it was read goes in the list's fourth column.
    - A page whose last version, when it is not its first, is newer than its card and than
      the day in the fourth column (by the dates at the start of the version's name and of
      the card's id) is waiting for a card, and counts as changed.
  - "unchanged" goes to the log only when every page was fetched, none changed or waits,
    and every quote was found. A run that could not run writes nothing.

Exit status: 0 when nothing changed, or the last check is recent; 1 when a page changed,
waits for its card, or lacks a quote of its card, which is a report: its diff waits for a
model; 2 when it could not run (no list, a line it cannot read, no folder for the copies or
the cards, a card that is missing, a page with no version and no --baseline, a page that
could not be fetched or was refused, a log line it cannot read, a date in the future, or
any other error), which is never a pass. When one page could not be fetched, the others
are still compared and reported, nothing is written, and the run exits 2. --selftest plants each case, with a
web server of its own on this machine, and exits 0 only if each one gives its own result.

Why it exists: the rebuild's room R2 (the vault's `00-09_System/02_Office/blueprint/debate-r2.md`,
question 3, 2026-09-30). The owner chose to keep the facts on models and effort current "when
used, by a script": a handoff's model and effort come from Anthropic's guides as the
library's cards hold them, and the `dispatch` skill runs this before relying on those cards.
"""
import argparse
import datetime as dt
import difflib
import http.server
import re
import sys
import tempfile
import threading
import urllib.parse
import urllib.request
from pathlib import Path

LOG = "checks.log"
TIMEOUT = 30
AGENT = "pages_check/2 (a script with no model; it reads a documentation page's markdown)"
NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
DATED = re.compile(r"^(\d{4}-\d{2}-\d{2})\.md$")
TEXT_TYPES = ("text/markdown", "text/plain", "text/x-markdown")
LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
QUOTE = re.compile(r"«(.+?)»", re.S)


class CouldNotRun(Exception):
    pass


def read_list(path):
    """Return [(name, url, card, read)] from the list file; read is a date or None."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as e:
        raise CouldNotRun(f"cannot read the list {path}: {e}")
    pages, names = [], set()
    for n, raw in enumerate(text.splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        cells = [c.strip() for c in raw.split("\t")]
        if len(cells) not in (3, 4) or not all(cells):
            raise CouldNotRun(f"{path}, line {n}: expected a name, an address, a card and maybe a day, separated by tabs")
        name, url, card = cells[:3]
        try:
            read = dt.date.fromisoformat(cells[3]) if len(cells) == 4 else None
        except ValueError:
            raise CouldNotRun(f"{path}, line {n}: the fourth column is not a day: {cells[3]}")
        if not NAME.match(name) or name in names:
            raise CouldNotRun(f"{path}, line {n}: the name '{name}' is repeated, or not letters, digits and hyphens")
        if not url.startswith("https://"):
            raise CouldNotRun(f"{path}, line {n}: the address is not https: {url}")
        if not re.match(r"^\d{4}-\d{2}-\d{2}-", card):
            raise CouldNotRun(f"{path}, line {n}: '{card}' is not a card's id, which starts with its date")
        names.add(name)
        pages.append((name, url, card, read))
    if not pages:
        raise CouldNotRun(f"no page in the list {path}")
    return pages


def fetch(url):
    """The page's text, or CouldNotRun: a redirect elsewhere, a type that is not text, or an empty body."""
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    host = urllib.parse.urlparse(url).hostname or ""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({})) if host in ("127.0.0.1", "localhost", "::1") else None
    try:
        cm = opener.open(request, timeout=TIMEOUT) if opener else urllib.request.urlopen(request, timeout=TIMEOUT)
        with cm as response:
            final = response.geturl()
            kind = (response.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            body = response.read().decode("utf-8")
    except Exception as e:  # network, TLS, an HTTP error, decoding
        raise CouldNotRun(f"{url}: {type(e).__name__}: {e}")
    if final != url:
        raise CouldNotRun(f"{url}: it redirects to {final}; check the address in the list")
    if kind not in TEXT_TYPES:
        raise CouldNotRun(f"{url}: its type is '{kind or 'none'}', not markdown or plain text")
    if not body.strip():
        raise CouldNotRun(f"{url}: its body is empty")
    return body


def normal(text):
    """What a reader sees: line ends and trailing spaces do not count."""
    return "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").split("\n")).strip("\n") + "\n"


def flat(text):
    """Text with the links' markup taken out and runs of white space made one space."""
    return re.sub(r"\s+", " ", LINK.sub(r"\1", text))


def quotes(card_path):
    """The quotes of a card's section "Quotes", between « and »."""
    try:
        text = Path(card_path).read_text(encoding="utf-8")
    except OSError as e:
        raise CouldNotRun(f"cannot read the card {card_path}: {e}")
    m = re.search(r"^## Quotes\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m:
        raise CouldNotRun(f"{card_path} has no section '## Quotes'")
    found = [q.strip() for q in QUOTE.findall(m.group(1))]
    if not found:
        raise CouldNotRun(f"{card_path} has no quote between « and »")
    return found


def versions(folder, name):
    """[(date, path)] of a page's versions, oldest first."""
    d = folder / name
    if not d.is_dir():
        return []
    out = []
    for p in d.iterdir():
        m = DATED.match(p.name)
        if m:
            out.append((dt.date.fromisoformat(m.group(1)), p))
    return sorted(out)


def last_unchanged(folder, today):
    path = folder / LOG
    if not path.exists():
        return None
    last = None
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        parts = line.split("\t")
        try:
            day = dt.date.fromisoformat(parts[0])
        except (ValueError, IndexError):
            raise CouldNotRun(f"{path}, line {n}: it does not start with a date")
        if day > today:
            raise CouldNotRun(f"{path}, line {n}: {day} is in the future")
        if len(parts) > 1 and parts[1] == "unchanged":
            last = day
    return last


def run(list_path, folder, cards, max_age, force, today, baseline=False, write=False, get=fetch, out=print):
    folder, cards = Path(folder), Path(cards)
    if not folder.is_dir():
        raise CouldNotRun(f"no folder for the copies at {folder}")
    if not cards.is_dir():
        raise CouldNotRun(f"no folder of cards at {cards}")
    pages = read_list(list_path)
    last = last_unchanged(folder, today)
    if not force and not baseline and last is not None and (today - last).days < max_age:
        out(f"current: last checked on {last}, under {max_age} days ago; nothing fetched")
        return 0
    adds, found, failed, report = [], [], [], []
    for name, url, card, read in pages:
        card_path = cards / f"{card}.md"
        if not card_path.exists():
            raise CouldNotRun(f"the card {card} that the list names for {name} is not in {cards}")
        wanted = quotes(card_path)
        try:
            text = normal(get(url))
        except CouldNotRun as e:
            failed.append(name)
            out(f"could not fetch: {name}: {e}")
            continue
        missing = [q for q in wanted if flat(q) not in flat(text)]
        had = versions(folder, name)
        card_day = max(dt.date.fromisoformat(card[:10]), read or dt.date.min)
        if not had:
            if not baseline:
                failed.append(name)
                out(f"no version of {name} to compare with: run --baseline once, and check its card's quotes")
                continue
            adds.append((folder / name / f"{today}.md", text))
            status = "baseline"
        else:
            last_day, last_path = had[-1]
            old = last_path.read_text(encoding="utf-8")
            if old != text:
                diff = "".join(difflib.unified_diff(old.splitlines(keepends=True), text.splitlines(keepends=True),
                                                    fromfile=f"{name}/{last_day}.md", tofile=f"{name}/{today}.md", n=2))
                adds.append((folder / name / f"{today}.md", text))
                adds.append((folder / name / f"{today}.diff", diff))
                status = "changed"
            elif last_day > card_day and len(had) > 1:   # a first version is the baseline: it agreed, or lacks a quote
                status = "waiting"
            else:
                status = "unchanged"
        if missing:
            status += f", {len(missing)} of {len(wanted)} quotes of {card} missing"
        found.append((name, status))
        report.append(f"{name}: {status}")
        for q in missing:
            report.append(f"  missing: «{q[:90]}»")
    for line in report:
        out(line)
    clean = not failed and all(s in ("unchanged", "baseline") for _, s in found)
    stamp = "unchanged" if clean else "changed"
    log_line = f"{today}\t{stamp}\t" + "; ".join(f"{n} {s}" for n, s in found) + "\n"
    if failed:
        out(f"could not run for {len(failed)} page(s): {', '.join(failed)}; nothing written")
        return 2
    if write:
        for path, text in adds:
            if path.exists():
                raise CouldNotRun(f"{path} exists already: one version a day, and nothing is overwritten")
        for path, text in adds:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        with open(folder / LOG, "a", encoding="utf-8") as log:
            log.write(log_line)
    else:
        for path, _ in adds:
            out(f"would add {path}")
        out(f"would log: {log_line.rstrip()}  (dry run: --write adds these)")
    if clean:
        out(f"checked {len(pages)} page(s) on {today}: nothing changed, and every quote holds")
        return 0
    out("a page changed, waits for its card, or lacks a quote: read its diff, and write the new card or the agents' sheet's line")
    return 1


class _Handler(http.server.BaseHTTPRequestHandler):
    routes = {}

    def do_GET(self):
        status, kind, body, location = self.routes.get(self.path, (404, "text/plain", "not found", None))
        self.send_response(status)
        if location:
            self.send_header("Location", location)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(body.encode("utf-8"))

    def log_message(self, *args):
        pass


def selftest():
    """Plant each case, with a web server of its own on this machine; each must give its own result."""
    failures, count = [], 0
    today = dt.date(2026, 9, 30)
    quiet = lambda *a: None

    def case(label, expected, fn):
        nonlocal count
        count += 1
        try:
            got, detail = fn(), ""
        except CouldNotRun as e:
            got, detail = 2, str(e)
        if got != expected:
            failures.append(f"{label}: expected {expected}, got {got} {detail}".rstrip())

    server = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    routes = _Handler.routes
    routes.update({
        "/md": (200, "text/markdown; charset=utf-8", "# Page\n", None),
        "/html": (200, "text/html", "<html>not found</html>", None),
        "/empty": (200, "text/plain", "  \n", None),
        "/moved": (301, "text/plain", "", "/md"),
        "/gone": (404, "text/plain", "not found", None),
    })
    try:
        # The real fetch, against the local server.
        case("fetch: markdown", 0, lambda: 0 if fetch(base + "/md") == "# Page\n" else 1)
        case("fetch: html refused", 2, lambda: fetch(base + "/html"))
        case("fetch: empty refused", 2, lambda: fetch(base + "/empty"))
        case("fetch: a redirect refused", 2, lambda: fetch(base + "/moved"))
        case("fetch: 404", 2, lambda: fetch(base + "/gone"))

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            cards, copies = tmp / "cards", tmp / "copies"
            cards.mkdir(); copies.mkdir()
            (cards / "2026-09-30-a-guide.md").write_text(
                "# A\n\n## Quotes\n\n- «Most workloads start with Opus 5.5.» (x)\n- «the [effort](https://e) level»\n\n## For us\n\n«not a quote»\n")
            (cards / "2026-09-30-b-config.md").write_text("# B\n\n## Quotes\n\n- «medium»\n")
            lst = tmp / "pages.tsv"
            lst.write_text("# name\taddress\tcard\nguide\thttps://x.test/guide.md\t2026-09-30-a-guide\n"
                           "config\thttps://x.test/config.md\t2026-09-30-b-config\n", encoding="utf-8")
            web = {"https://x.test/guide.md": "# Guide\nMost workloads start with\nOpus 5.5.\nthe effort level\n",
                   "https://x.test/config.md": "# Config\nmedium\n"}
            calls = []

            def get(url):
                calls.append(url)
                if url not in web:
                    raise CouldNotRun(f"{url}: status 404")
                return web[url]

            def go(day, **kw):
                kw.setdefault("write", True)
                return run(lst, copies, cards, 7, kw.pop("force", True), today + dt.timedelta(days=day), get=get, out=quiet, **kw)

            case("no version and no --baseline", 2, lambda: go(0))
            if any(copies.iterdir()):
                failures.append("no version and no --baseline: something was written")
            case("a dry --baseline writes nothing", 0, lambda: go(0, baseline=True, write=False))
            if any(copies.iterdir()):
                failures.append("a dry --baseline wrote a file")
            case("--baseline, every quote found", 0, lambda: go(0, baseline=True))
            if not (copies / "guide" / f"{today}.md").exists():
                failures.append("--baseline: no first version")
            case("unchanged", 0, lambda: go(1))
            calls.clear()
            case("a recent check fetches nothing", 0, lambda: go(3, force=False))
            if calls:
                failures.append("a recent check fetched a page")
            case("the same day twice finds nothing to add", 0, lambda: go(3))
            web["https://x.test/guide.md"] += "Sonnet 5.5\n"
            case("a change under seven days after the last check is not fetched", 0, lambda: go(9, force=False))
            case("a changed page", 1, lambda: go(11, force=False))
            diff = copies / "guide" / f"{today + dt.timedelta(days=11)}.diff"
            if not diff.exists() or "+Sonnet 5.5" not in diff.read_text():
                failures.append("a changed page: no diff holding the change")
            if len(versions(copies, "guide")) != 2:
                failures.append("a changed page: the first version was not kept beside the new one")
            case("a version newer than its card waits", 1, lambda: go(12))
            new_card = f"{today + dt.timedelta(days=12)}-a-guide"
            (cards / f"{new_card}.md").write_text((cards / "2026-09-30-a-guide.md").read_text())
            lst.write_text(lst.read_text().replace("\t2026-09-30-a-guide\n", f"\t{new_card}\n"))
            case("after the new card", 0, lambda: go(12))
            web["https://x.test/guide.md"] += "A new footer\n"
            case("a change that needs no new card", 1, lambda: go(15))
            lst.write_text(lst.read_text().replace(f"\t{new_card}\n", f"\t{new_card}\t{today + dt.timedelta(days=15)}\n"))
            case("the change read, its day in the list", 0, lambda: go(15))
            web["https://x.test/config.md"] = "# Config\nhigh\n"
            case("a change that drops a quote", 1, lambda: go(16))
            web["https://x.test/config.md"] = "# Config\nmedium\n"
            case("the quote back, a newer version waits for its card", 1, lambda: go(17))
            before = (copies / LOG).read_text()
            saved = web.pop("https://x.test/config.md")
            case("a page that cannot be fetched", 2, lambda: go(20))
            if (copies / LOG).read_text() != before:
                failures.append("a page that cannot be fetched: the log changed")
            web["https://x.test/config.md"] = saved
            copies2 = tmp / "copies2"
            copies2.mkdir()
            go2 = lambda **kw: run(lst, copies2, cards, 7, True, today, get=get, out=quiet, write=True, **kw)
            case("a second folder's baseline", 0, lambda: go2(baseline=True))
            first = (copies2 / "guide" / f"{today}.md").read_text()
            web["https://x.test/guide.md"] += "Haiku 5\n"
            case("the same day again: nothing is overwritten", 2, lambda: go2())
            if (copies2 / "guide" / f"{today}.md").read_text() != first:
                failures.append("the same day again: a version was overwritten")
            # A baseline taken after its card's day (2026-10-10, on his workstation): it agrees with
            # its card when every quote is found, and the next run finds it unchanged, not waiting.
            copies3 = tmp / "copies3"
            copies3.mkdir()
            go3 = lambda day, **kw: run(lst, copies3, cards, 7, True, today + dt.timedelta(days=day), get=get, out=quiet, write=True, **kw)
            web["https://x.test/config.md"] = "# Config\nmedium\n"
            later = today + dt.timedelta(days=400)   # after every card of this test, the new one too
            case("a baseline after its card's day", 0, lambda: go3(400, baseline=True))
            if versions(copies3, "config")[-1][0] != later:
                failures.append("a baseline after its card's day: no first version of that day")
            case("the run after it finds the page unchanged, not waiting", 0, lambda: go3(401))
            web["https://x.test/config.md"] = "# Config\nmedium\nand a new line\n"
            case("a later change is still found", 1, lambda: go3(402))
            case("and its version, newer than its card, waits", 1, lambda: go3(403))
            copies4 = tmp / "copies4"
            copies4.mkdir()
            web["https://x.test/config.md"] = "# Config\nhigh\n"
            case("a baseline that lacks a quote of its card is not clean", 1,
                 lambda: run(lst, copies4, cards, 7, True, later, get=get, out=quiet, write=True, baseline=True))
            case("nor is the run after it", 1,
                 lambda: run(lst, copies4, cards, 7, True, later + dt.timedelta(days=1), get=get, out=quiet, write=True))
            web["https://x.test/config.md"] = "# Config\nmedium\n"
            case("no list", 2, lambda: run(tmp / "none.tsv", copies, cards, 7, True, today, get=get, out=quiet))
            bad = tmp / "bad.tsv"
            for label, text in [("a line without tabs", "guide https://x.test/guide.md 2026-09-30-a-guide\n"),
                                ("an address that is not https", "guide\thttp://x.test/guide.md\t2026-09-30-a-guide\n"),
                                ("a name with a dot", "guide.new\thttps://x.test/guide.md\t2026-09-30-a-guide\n"),
                                ("a repeated name", "g\thttps://x.test/a.md\t2026-09-30-a-guide\ng\thttps://x.test/b.md\t2026-09-30-a-guide\n"),
                                ("a card id without its date", "guide\thttps://x.test/guide.md\ta-guide\n"),
                                ("a fourth column that is not a day", "guide\thttps://x.test/guide.md\t2026-09-30-a-guide\tsoon\n"),
                                ("an empty list", "# only a comment\n")]:
                bad.write_text(text, encoding="utf-8")
                case(label, 2, lambda: run(bad, copies, cards, 7, True, today, get=get, out=quiet))
            bad.write_text("guide\thttps://x.test/guide.md\t2026-09-30-missing\n")
            case("a card that is missing", 2, lambda: run(bad, copies, cards, 7, True, today, get=get, out=quiet))
            case("no folder for the copies", 2, lambda: run(lst, tmp / "none", cards, 7, True, today, get=get, out=quiet))
            (copies / LOG).write_text(f"{today + dt.timedelta(days=400)}\tunchanged\t\n")
            case("a date in the future", 2, lambda: run(lst, copies, cards, 7, False, today, get=get, out=quiet))
            (copies / LOG).write_text("yesterday\tunchanged\t\n")
            case("a log line without a date", 2, lambda: run(lst, copies, cards, 7, False, today, get=get, out=quiet))
            case("main: --copies missing", 2, lambda: main(["--cards", str(cards)]))
    finally:
        server.shutdown()
    for f in failures:
        print(f"FAIL {f}")
    print(f"selftest: {count - len(failures)} of {count} cases gave their own result")
    return 0 if not failures else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--copies", help="the folder of the stored versions, out of git")
    ap.add_argument("--cards", help="the folder of the library's cards")
    ap.add_argument("--list", default=str(Path(__file__).with_name("pages.tsv")), help="the list of pages")
    ap.add_argument("--max-age", type=int, default=7, help="days a check stays current (7)")
    ap.add_argument("--force", action="store_true", help="check even if the last check is recent")
    ap.add_argument("--baseline", action="store_true", help="add a first version for a page that has none")
    ap.add_argument("--write", action="store_true", help="add the versions, diffs and log line (dry otherwise)")
    ap.add_argument("--selftest", action="store_true", help="plant each case and check its result")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    try:
        if not args.copies or not args.cards:
            raise CouldNotRun("--copies and --cards each name a folder")
        return run(args.list, args.copies, args.cards, args.max_age, args.force,
                   dt.datetime.now(dt.timezone.utc).date(), baseline=args.baseline, write=args.write)
    except CouldNotRun as e:
        print(f"could not run: {e}")
        return 2
    except Exception as e:
        print(f"could not run: unexpected {type(e).__name__}: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
