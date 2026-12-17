#!/usr/bin/env python3
"""Check each decision log's blocks, in the form B6 set, and report every entry that breaks it.

    python3 decisions_check.py LOG.md [LOG.md ...] [--waiting LOG.md ...]
    python3 decisions_check.py --selftest

The lint (step 4.7) passes it every `DECISIONS.md` and `decisions.md` outside the templates,
and each project's `Decision_Log.md` until the move renames it; `--waiting` names the logs
declared not to switch yet (a frozen copy, or a log whose room settles it).

A log switches at a heading `## From YYYY-MM-DD, one block per decision`. What comes before
keeps its old form and is not checked, since a record is never edited. A log that has not
switched is reported, unless it is declared waiting. After the heading:
  - an entry opens at `### Dn — Title` in a project's log, which numbers its decisions,
    and at `### Title` in the house's `DECISIONS.md`, which numbers none;
  - an entry in an old form (a house line `- YYYY-MM-DD · …`, a table row, a bold
    paragraph `**Dn — …**`) or under a heading of another level is reported, since the
    check would not see it as an entry;
  - under its heading, four lines: `- **Date:** YYYY-MM-DD`, `- **Origin:** ` a person's
    name (one word: the owner, or a colleague's), or joint, inherited or agent (Claude, under
    The owner's standing yes), `- **Supersedes:** ` — or what it changes, and `- **Theory:** ` —
    or wikilinks;
  - then four fields, each opening a line with its one-word label and a period:
    **Decision.**, **Why.**, **Discarded.** and **Dissent.** A value may start on the
    label's line or below it, and runs to the next label or heading. None is empty.
    Discarded names at least one option, keeping things as they were included; only an
    inherited decision may leave it at `— (inherited)`, or name what the constraint rules
    out. A label with a colon, and a Pending field, are reported: what is still open goes
    to the plan or the inbox;
  - in a project's log, an id no entry has used before, in any of the old forms;
  - a Supersedes that names earlier entries: ids of this log, or, in the house's log,
    `YYYY-MM-DD «opening words»` of an entry of that date. An id scoped to another log
    (`project:Dn`) is not checked here.
A log may add fields of its own after the four.

Exit status: 0 when every log keeps the form; 1 when something is reported, which is a
report, not a block (RULES.md); 2 when it could not run, a log that could not be read or
anything unforeseen, which is never a pass. --selftest plants each fault in the logs' own dialects,
checks the exit status and the output of real runs, and exits 0 only if each case comes
out as expected.

Why it exists: the rebuild's step 2.7, B6 (NEXUS/90_Office/blueprint/debate-b6.md): the
company's AX-2, "a check reports an entry without B6's fields" (house/RULES.md).
"""
import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SWITCH = re.compile(r"^## From (\d{4}-\d{2}-\d{2}), one block per decision[ \t]*$", re.M)
NEAR_SWITCH = re.compile(r"^#{1,6} *From \S+, one block per decision.*$", re.M | re.I)
ID = r"[A-Z]\d+"
OLD_ID = re.compile(rf"^(?:#{{1,4}}[ \t]+|\|[ \t]*)?[`*~]*({ID})\b[`*~]*", re.M)
OLD_FORM = re.compile(rf"^(?:- \d{{4}}-\d{{2}}-\d{{2}} · |\|[ \t]*[`*~]*{ID}\b|\*\*[`*~]*{ID}[`*~]* — ).*$", re.M)
SCALARS = {
    "Date": re.compile(r"^\d{4}-\d{2}-\d{2}$"),
    "Origin": re.compile(r"^(?:joint|inherited|agent|[^\W\d_][\w'’-]*)$"),
    "Supersedes": re.compile(r"^.+$"),
    "Theory": re.compile(r"^(?:—|\[\[[^\]]+\]\](?:\s*,\s*\[\[[^\]]+\]\])*)$"),
}
FIELDS = ("Decision", "Why", "Discarded", "Dissent")
LABEL = re.compile(r"^\*\*([A-Z][a-z]+)([.:])\*\*", re.M)
PAIR = re.compile(r"(\d{4}-\d{2}-\d{2})\s*«([^»]+)»")


class CouldNotRun(Exception):
    pass


def read(path):
    try:
        return Path(path).read_text("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise CouldNotRun(f"cannot read {path}: {e}")


def old_entries(before):
    """Ids and (date, text) pairs of the entries before the switch."""
    ids = set(OLD_ID.findall(before))
    entries = []
    for line in before.splitlines():
        m = re.match(r"^- (\d{4}-\d{2}-\d{2}) · (.*)$", line)
        if m:
            entries.append((m.group(1), m.group(2)))
        elif re.match(rf"^(?:#{{2,4}}[ \t]+|\|[ \t]*|\*\*)[`*~]*{ID}\b", line):
            entries += [(d, line) for d in re.findall(r"\d{4}-\d{2}-\d{2}", line)]
    return ids, entries


def fields_of(block):
    """{label: (mark, value)}, each value running to the next one-word label."""
    marks = list(LABEL.finditer(block))
    out = {}
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(block)
        out.setdefault(m.group(1), (m.group(2), block[m.end():end].strip()))
    return out


def check_log(path, waiting=False):
    """Return (switched, entries checked, findings) for one log."""
    text = read(path)
    house = Path(path).name == "DECISIONS.md"
    switch = SWITCH.search(text)
    if not switch:
        near = NEAR_SWITCH.search(text)
        if near:
            return False, 0, [f"{path}: `{near.group(0)[:70]}`: the switch heading is not "
                              "`## From YYYY-MM-DD, one block per decision`"]
        return False, 0, [] if waiting else [f"{path}: the log has not switched to blocks"]
    before, after = text[:switch.start()], text[switch.end():]
    used, entries = old_entries(before)
    findings, seen_titles, count = [], set(), 0
    for line in re.finditer(r"^(#{2}|#{4,6}) .*$", after, re.M):
        findings.append(f"{path}: `{line.group(0)[:60]}`: an entry's heading is `###`")
    for line in OLD_FORM.finditer(after):
        findings.append(f"{path}: `{line.group(0)[:60]}`: an entry in the old form, after the switch")
    for block in re.split(r"(?m)^(?=### )", after)[1:]:
        count += 1
        first = block.splitlines()[0]
        label = first[4:][:70].strip() or "(no title)"
        head = re.match(rf"^### (?:({ID}) — )?(.*?)\s*$", first)
        eid, title = head.group(1), head.group(2)
        if not title:
            findings.append(f"{path}: `{first}`: the heading has no title")
        loose = re.match(rf"^`?({ID})`?(?: [·—-]|$)", title)
        if loose:
            findings.append(f"{path}: `{label}`: write the id as `### Dn — Title`")
            eid = eid or loose.group(1)
        if house and eid:
            findings.append(f"{path}: `{label}`: the house's log numbers no decision")
        if not house:
            if not eid:
                findings.append(f"{path}: `{label}`: the entry has no id")
            elif eid in used:
                findings.append(f"{path}: `{label}`: the id {eid} was used before")
            if eid:
                used.add(eid)
        scalars = dict(re.findall(r"^- \*\*([A-Za-z]+):\*\* (.*)$", block, re.M))
        for name, form in SCALARS.items():
            value = scalars.get(name)
            if value is None:
                findings.append(f"{path}: `{label}`: no `- **{name}:**` line")
            elif not form.match(value.strip()):
                findings.append(f"{path}: `{label}`: `- **{name}:** {value.strip()}` is not in its form")
        date = (scalars.get("Date") or "").strip()
        origin = (scalars.get("Origin") or "").strip()
        body = fields_of(block)
        for name, (mark, _) in body.items():
            if mark == ":":
                findings.append(f"{path}: `{label}`: write **{name}.** with a period")
        if "Pending" in body:
            findings.append(f"{path}: `{label}`: what is still open goes to the plan or the inbox, not to a Pending field")
        for name in FIELDS:
            if name not in body:
                findings.append(f"{path}: `{label}`: no **{name}.** field")
                continue
            value = body[name][1]
            if not value:
                findings.append(f"{path}: `{label}`: **{name}.** is empty")
            elif name == "Discarded":
                bare = value.strip(" `.").lower()
                if (bare.startswith("—") or bare in ("-", "none", "n/a")) and not (
                        origin == "inherited" and bare.startswith("— (inherited)")):
                    findings.append(f"{path}: `{label}`: **Discarded.** names no option; at the least, "
                                    "keeping things as they were")
        target = (scalars.get("Supersedes") or "").strip()
        if target and not target.startswith("—"):
            if house:
                pairs = PAIR.findall(target)
                if not pairs:
                    findings.append(f"{path}: `{label}`: Supersedes names an entry as `YYYY-MM-DD «opening words»`")
                for d, words in pairs:
                    pool = [t for (dd, t) in entries if dd == d]
                    if not any(words.lower() in t.lower() for t in pool):
                        findings.append(f"{path}: `{label}`: Supersedes names «{words}» on {d}, "
                                        "and no earlier entry of that date has it")
            else:
                local = re.findall(rf"(?<![\w:]){ID}\b", re.sub(r"`[^`]*`", "", target))
                missing = [i for i in local if i not in used or i == eid]
                if missing:
                    findings.append(f"{path}: `{label}`: Supersedes names {', '.join(missing)}, "
                                    "which no earlier entry has")
                if not local and "`" not in target:
                    findings.append(f"{path}: `{label}`: Supersedes names no entry ({target})")
        if house:
            key = (date, title.lower())
            if key in seen_titles:
                findings.append(f"{path}: `{label}`: another entry of {date} has the same title")
            seen_titles.add(key)
        if date:
            entries.append((date, title))
    return True, count, findings


def run(paths, waiting=()):
    """Return (per-log results, logs that could not be read)."""
    results, errors = [], []
    waiting = {str(Path(w)) for w in waiting}
    for path in paths:
        try:
            results.append((str(path),) + check_log(path, str(Path(path)) in waiting))
        except CouldNotRun as e:
            errors.append(str(e))
        except Exception as e:  # anything unforeseen is "could not run", never a pass
            errors.append(f"{path}: unexpected {type(e).__name__}: {e}")
    return results, errors


GOOD = """### D2 — A later choice

- **Date:** 2026-09-30
- **Origin:** owner
- **Supersedes:** D1
- **Theory:** [[Note-A]],[[Note-B]]

**Decision.**
**The pump stays manual.** It is chosen.

**Why.** «Así», he said; and because it is cheaper.

**Discarded.**
- the other way, which cost more;
- keeping things as they were, which failed twice.

**Dissent.** —

**Touches.** plan `A5.3`.
"""
HOUSE = """### The second choice

- **Date:** 2026-09-30
- **Origin:** agent
- **Supersedes:** 2026-09-24 «the first choice»
- **Theory:** —

**Decision.** It is chosen.

**Why.** Because.

**Discarded.** Keeping the first choice, which stopped working.

**Dissent.** Claude: it may cost more later.
"""
SWITCH_TEXT = "## From 2026-09-29, one block per decision\n\nThe form, and what it corrects above.\n\n"
OLD_FORMS = {
    "a heading with a dash": "### D1 — An old choice\n\nProse.\n\n",
    "a heading with a dot": "### D1 · An old choice · (the owner, 2026-09-01)\n\nProse.\n\n",
    "an id in backticks": "### `D1` · 2026-09-01 · the owner — **an old choice**\n\n",
    "a level-2 heading": "## D1 — An old choice\n\n",
    "a bold paragraph": "**D1 — An old choice** — 2026-09-01\n\n",
    "a table cell": "| # | Decision | Date |\n|---|---|---|\n| D1 | An old choice | 2026-09-01 |\n\n",
    "a bold table cell": "| # | Decision | Date |\n|---|---|---|\n| **D1** | An old choice | 2026-09-01 |\n\n",
    "a struck table cell": "| # | Decision | Date |\n|---|---|---|\n| ~~D1~~ | An old choice | 2026-09-01 |\n\n",
}
HOUSE_OLD = "# DECISIONS\n\n- 2026-09-24 · the owner · the first choice: one thing · why · — · yes\n\n"
LOG = "# Log\n\n### D1 — x\n\n"


def cases():
    """(label, file name, text, expected findings)."""
    out = []
    for form, old in OLD_FORMS.items():
        out.append((f"clean, after old entries written as {form}", "log.md", "# Log\n\n" + old + SWITCH_TEXT + GOOD, []))
        out.append((f"an id reused from {form}", "log.md", "# Log\n\n" + old + SWITCH_TEXT
                    + GOOD.replace("### D2", "### D1").replace("**Supersedes:** D1", "**Supersedes:** —"),
                    ["the id D1 was used before"]))
    swap = GOOD.replace
    no_disc = re.sub(r"\*\*Discarded\.\*\*\n(?:- .*\n)+", "**Discarded.** —\n", GOOD)
    out += [
        ("the house, clean", "DECISIONS.md", HOUSE_OLD + SWITCH_TEXT + HOUSE, []),
        ("a log not switched", "log.md", LOG, ["has not switched"]),
        ("a misspelled switch", "log.md", LOG + "## From 2026-09-29, one block per decision.\n\n" + GOOD, ["switch heading is not"]),
        ("a field missing", "log.md", LOG + SWITCH_TEXT + swap("**Dissent.** —\n", ""), ["no **Dissent.** field"]),
        ("a field empty", "log.md", LOG + SWITCH_TEXT + swap("**Why.** «Así», he said; and because it is cheaper.", "**Why.**"),
         ["**Why.** is empty"]),
        ("a label with a colon", "log.md", LOG + SWITCH_TEXT + swap("**Dissent.**", "**Dissent:**"), ["with a period"]),
        ("an extra label with a colon", "log.md", LOG + SWITCH_TEXT + swap("**Touches.**", "**Touches:**"), ["write **Touches.** with a period"]),
        ("a Pending field", "log.md", LOG + SWITCH_TEXT + GOOD + "\n**Pending.** a choice not yet made\n", ["not to a Pending field"]),
        ("Discarded left as —", "log.md", LOG + SWITCH_TEXT + no_disc, ["names no option"]),
        ("Discarded as `—`", "log.md", LOG + SWITCH_TEXT + no_disc.replace("**Discarded.** —", "**Discarded.** `—`"), ["names no option"]),
        ("an inherited decision, — (inherited)", "log.md", LOG + SWITCH_TEXT
         + no_disc.replace("**Discarded.** —", "**Discarded.** — (inherited)").replace("**Origin:** owner", "**Origin:** inherited"), []),
        ("a scalar line missing", "log.md", LOG + SWITCH_TEXT + swap("- **Theory:** [[Note-A]],[[Note-B]]\n", ""), ["no `- **Theory:**` line"]),
        ("a date not in its form", "log.md", LOG + SWITCH_TEXT + swap("2026-09-30", "30 September 2026"), ["is not in its form"]),
        ("an origin outside its words", "log.md", LOG + SWITCH_TEXT + swap("**Origin:** owner", "**Origin:** owner (on Claude's proposal)"),
         ["is not in its form"]),
        ("an origin with an accent", "log.md", LOG + SWITCH_TEXT + swap("**Origin:** owner", "**Origin:** José"), []),
        ("two new blocks with one id", "log.md", LOG + SWITCH_TEXT + GOOD + "\n" + swap("**Supersedes:** D1", "**Supersedes:** —"),
         ["the id D2 was used before"]),
        ("an entry with no id in a project's log", "log.md", LOG + SWITCH_TEXT + swap("### D2 — ", "### "), ["the entry has no id"]),
        ("an id in the house's log", "DECISIONS.md", HOUSE_OLD + SWITCH_TEXT + HOUSE.replace("### The second", "### D1 — The second"),
         ["numbers no decision"]),
        ("an id written with a dot", "log.md", LOG + SWITCH_TEXT + swap("### D2 — A later choice", "### D2 · A later choice"), ["write the id as"]),
        ("a heading with no title", "log.md", LOG + SWITCH_TEXT + GOOD + "\n### \n\n**Decision.** x\n",
         ["no title", "the entry has no id", "no `- **Date:**", "no `- **Origin:**", "no `- **Supersedes:**", "no `- **Theory:**",
          "no **Why.**", "no **Discarded.**", "no **Dissent.**"]),
        ("an entry under a level-2 heading", "log.md", LOG + SWITCH_TEXT + GOOD + "\n## D3 — Hidden\n", ["an entry's heading is `###`"]),
        ("an old-form line after the switch", "DECISIONS.md", HOUSE_OLD + SWITCH_TEXT + HOUSE
         + "\n- 2026-09-30 · the owner · a line the old way · why · — · yes\n", ["in the old form"]),
        ("a table row after the switch", "log.md", LOG + SWITCH_TEXT + GOOD + "\n| D3 | A row | 2026-09-30 |\n", ["in the old form"]),
        ("a bold paragraph after the switch", "log.md", LOG + SWITCH_TEXT + GOOD + "\n**D3 — A paragraph** — 2026-09-30\n", ["in the old form"]),
        ("Supersedes naming no entry", "log.md", LOG + SWITCH_TEXT + swap("**Supersedes:** D1", "**Supersedes:** D9"), ["Supersedes names D9"]),
        ("Supersedes scoped to another log", "log.md", LOG + SWITCH_TEXT + swap("**Supersedes:** D1", "**Supersedes:** `other:D7`"), []),
        ("the house's Supersedes without a pair", "DECISIONS.md", HOUSE_OLD + SWITCH_TEXT
         + HOUSE.replace("2026-09-24 «the first choice»", "the first one"), ["as `YYYY-MM-DD «opening words»`"]),
        ("the house's Supersedes by a date no entry has", "DECISIONS.md", HOUSE_OLD + SWITCH_TEXT + HOUSE.replace("2026-09-24", "2026-08-18"),
         ["no earlier entry of that date has it"]),
        ("the house's Supersedes by words the date lacks", "DECISIONS.md", HOUSE_OLD + SWITCH_TEXT
         + HOUSE.replace("«the first choice»", "«another choice»"), ["no earlier entry of that date has it"]),
        ("two pairs, each checked against its own date", "DECISIONS.md",
         HOUSE_OLD + "- 2026-09-25 · the owner · the other choice · why · — · yes\n\n" + SWITCH_TEXT
         + HOUSE.replace("2026-09-24 «the first choice»", "2026-09-24 «the other choice», 2026-09-25 «the first choice»"),
         ["«the other choice» on 2026-09-24", "«the first choice» on 2026-09-25"]),
        ("a block superseding an earlier block", "DECISIONS.md", HOUSE_OLD + SWITCH_TEXT + HOUSE + "\n"
         + HOUSE.replace("### The second choice", "### The third choice").replace("2026-09-30", "2026-10-01")
         .replace("2026-09-24 «the first choice»", "2026-09-30 «the second choice»"), []),
        ("two house blocks with one date and title", "DECISIONS.md", HOUSE_OLD + SWITCH_TEXT + HOUSE + "\n"
         + HOUSE.replace("2026-09-24 «the first choice»", "—"), ["same title"]),
        ("an old entry with an empty field is not checked", "log.md", "# Log\n\n### D1 — x\n\n**Why.**\n\n" + SWITCH_TEXT + GOOD, []),
    ]
    return out


def selftest():
    """Run every case through run(), then a few through the command itself."""
    failures, count = [], 0
    with tempfile.TemporaryDirectory() as tmp:
        for label, name, text, expected in cases():
            count += 1
            path = Path(tmp) / name
            path.write_text(text, encoding="utf-8")
            results, errors = run([path])
            path.unlink()
            if errors:
                failures.append(f"{label}: could not run ({errors})")
                continue
            findings = results[0][3]
            if len(findings) != len(expected) or any(e not in f for e, f in zip(expected, findings)):
                failures.append(f"{label}: expected {expected}, got {findings}")
        count += 1
        path = Path(tmp) / "log.md"
        path.write_text(LOG, encoding="utf-8")
        if run([path], waiting=[path])[0][0][3]:
            failures.append("a waiting log was reported")
        for label, content in [("a missing file", None), ("a file that is not UTF-8", b"\xff\xfe## From")]:
            count += 1
            bad = Path(tmp) / "bad.md"
            bad.unlink(missing_ok=True)
            if content is not None:
                bad.write_bytes(content)
            results, errors = run([path, bad])
            if not errors or len(results) != 1:
                failures.append(f"{label}: expected 'could not run' for it alone, got {errors}")
        good, broken = Path(tmp) / "good.md", Path(tmp) / "broken.md"
        good.write_text(LOG + SWITCH_TEXT + GOOD, encoding="utf-8")
        broken.write_text(LOG + SWITCH_TEXT + GOOD.replace("**Dissent.** —\n", ""), encoding="utf-8")
        for label, args, status, printed in [
            ("a clean log exits 0", [good], 0, "0 findings"),
            ("a finding exits 1 and is printed", [good, broken], 1, "no **Dissent.** field"),
            ("an unreadable log exits 2", [good, Path(tmp) / "absent.md"], 2, "could not run"),
            ("a waiting log exits 0", [path, "--waiting", path], 0, "0 findings"),
        ]:
            count += 1
            done = subprocess.run([sys.executable, __file__, *map(str, args)], capture_output=True, text=True)
            if done.returncode != status or printed not in done.stdout:
                failures.append(f"{label}: exit {done.returncode}, output {done.stdout[-200:]!r}")
    print("\n".join(failures) if failures else f"Self-test: all {count} planted cases came out as expected.")
    return not failures


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("logs", nargs="*", help="the decision logs to check")
    parser.add_argument("--waiting", nargs="*", default=[], help="logs declared not to switch yet")
    parser.add_argument("--selftest", action="store_true", help="plant the faults and check each fires")
    args = parser.parse_args()
    try:
        if args.selftest:
            sys.exit(0 if selftest() else 1)
        if not args.logs:
            print("could not run: no log given")
            sys.exit(2)
        results, errors = run(args.logs, args.waiting)
        findings = [f for r in results for f in r[3]]
        for finding in findings:
            print(f"report  {finding}")
        for error in errors:
            print(f"could not run: {error}")
        print(f"{len(results)} logs read, {sum(1 for r in results if r[1])} switched, "
              f"{sum(r[2] for r in results)} entries checked, {len(findings)} findings; "
              f"{len(errors)} could not be read.")
    except SystemExit:
        raise
    except Exception as e:  # never a pass
        print(f"could not run: unexpected {type(e).__name__}: {e}")
        sys.exit(2)
    sys.exit(2 if errors else 1 if findings else 0)


if __name__ == "__main__":
    main()
