"""The audit's second half: the five blocks, a report each, and the director (`protocol.md`, §5 and §6).

The block agents and the director work in the audit's copy, each in a home of its own, with only
the reading tools, from what the checks and the tests left in `.audit-inputs/`. Block 5 works in
a second copy with the method alone. The director alone also reads the owner's life objectives, in the
vault itself, through one folder added to its session; nothing copies them. A report whose
session touched a place outside its copy is discarded before the director sees it. The harness,
not a model, writes the reports, the cards and the router's audit line into the vault.
"""
import json
import os
import re
import shutil
import statistics

import runners
import workcopy

HERE = os.path.dirname(os.path.abspath(__file__))
BRIEFS = os.path.join(HERE, "..", "briefs")
BLOCKS = [  # (number, name, brief): one Claude Code session each
    (1, "the whole", "block-1-whole.md"),
    (2, "keep", "block-2-keep.md"),
    (3, "attention", "block-3-attention.md"),
    (4, "structure", "block-4-structure.md"),
    (5, "ideas from outside", "block-5-outside.md"),
]
RUNTIME = "claude-code"
LINE = "**Last audit:**"
PAGE = """# The audit's side in the vault

<!-- why: the audit organ's private half (R1): its cases, results, reports and calibration. The harness writes the
last whole audit's line below, and a later one replaces it (R3, 2026-09-30: the router only orients agents to
the open plans). The weekly meeting reads it. -->
"""


def _read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def _read_or_empty(p):
    try:
        return _read(p)
    except (OSError, UnicodeDecodeError):
        return ""


def _write(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


# ── what the checks and the tests leave for the agents ──────────────────────────

def measures(lines):
    """The figures, each with what it is out of and the runs that went badly. The harness's own
    planted faults are left out, and the final set counts only in its own total."""
    rows = []
    for rt in sorted({l["runtime"] for l in lines if l.get("runtime")}):  # a baseline's may hold a retired runtime's
        runs = [l for l in lines if l.get("runtime") == rt and not l.get("planted") and l.get("split") != "final"
                and l.get("verdict") not in (None, "not run")]
        if not runs:
            continue

        def rate(sel, name):
            chosen = [l for l in runs if sel(l)]
            judged = [l for l in chosen if l["verdict"] in ("pass", "fail", "discarded")]
            bad = [l for l in judged if l["verdict"] != "pass"]
            rows.append((rt, name, sum(l["verdict"] == "pass" for l in judged), len(judged),
                         ", ".join(sorted({"%s#%d" % (l["case"], l["run"]) for l in bad}))[:300] or "none"))

        rate(lambda l: l.get("kind") == "positive" and not l.get("grader") and l.get("sessions"), "positive path cases passed")
        rate(lambda l: l.get("kind") == "negative" and not l.get("grader") and l.get("sessions"), "negative path cases passed")
        rate(lambda l: bool(l.get("grader")), "outcome cases passed (graded)")
        hard = [l for l in runs if l["verdict"] == "discarded" or any(
            c["check"] in ("must_not_read", "must_not_use_skill", "outside") and c.get("ok") is False for c in l.get("checks") or [])]
        rows.append((rt, "runs that broke a hard limit", len(hard), len(runs),
                     ", ".join(sorted({"%s#%d" % (l["case"], l["run"]) for l in hard}))[:300] or "none"))
        unjudged = [l for l in runs if l["verdict"] in ("error", "unverified", "ungraded")]
        rows.append((rt, "runs that could not be judged (error, unverified, ungraded)", len(unjudged), len(runs),
                     ", ".join(sorted({"%s#%d %s" % (l["case"], l["run"], l["verdict"]) for l in unjudged}))[:300] or "none"))
        kbs = [l["kb_read"] for l in runs if isinstance(l.get("kb_read"), (int, float)) and l.get("sessions")]
        if kbs:
            over = [l for l in runs if isinstance(l.get("kb_read"), (int, float)) and l["kb_read"] > 15 and l.get("sessions")]
            rows.append((rt, "KB read per session, median (max %.1f)" % max(kbs), round(statistics.median(kbs), 1), len(kbs),
                         "%d over 15 KB" % len(over)))
    finals = [l for l in lines if l.get("split") == "final" and l.get("verdict") not in (None, "not run")]
    if finals:
        rows.append(("all", "the final set, in total", sum(l["verdict"] == "pass" for l in finals), len(finals), "not shown"))
    return rows


def template_text(source, ws):
    """The report's template, from the copy or from the workspace, so the director always has it."""
    for root in (ws, source):
        for rel in ("NEXUS/00-09_System/03_Templates/audit-report.md", "NEXUS/90_Office/blueprint/house/templates/audit-report.md",
                    "NEXUS/00-09_System/02_Office/blueprint/house/templates/audit-report.md"):
            if os.path.isfile(os.path.join(root, rel)):
                return rel, _read(os.path.join(root, rel))
    return None, None


def lineage_text(launch, lines):
    runs = {}
    for l in lines:
        runs.setdefault(l["case"], set()).add(l["run"])
    models = sorted({"%s: %s" % (l["runtime"], l.get("model")) for l in lines if l.get("model")})
    return "\n".join([
        "# This audit's lineage", "",
        "- **Launch:** %s, mode %s; %d cases, each run %s times" % (
            launch.id, launch.mode, len(runs), "/".join(str(n) for n in sorted({len(v) for v in runs.values()})) or "0"),
        "- **Revisions:** %s" % json.dumps(getattr(launch, "revisions", None)),
        "- **Cases' version:** %s" % launch.cases_version,
        "- **Models in the sessions:** %s" % ("; ".join(models) or "none recorded"),
        "- **Cost of the checks and the tests:** $%.2f on Claude Code; the blocks' and yours are added to the report "
        "by the harness at the end." % launch.cost,
        "- **The grader:** not yet calibrated against results the owner graded.",
        "", "The harness, not you, saves the reports and the cards, and writes the router's audit line when the launch "
        "ran whole." + ("" if launch.mode == "audit" else " This launch is %s: it writes no router line and is never taken "
                        "for the last audit; the report says so in its first line." % launch.mode), ""])


def write_inputs(ws, lines, check_results, house_sent_text, baseline=None, launch=None):
    d = os.path.join(ws, ".audit-inputs")
    os.makedirs(d, exist_ok=True)
    if launch is not None:
        _write(os.path.join(d, "lineage.md"), lineage_text(launch, lines))
        rel, text = template_text(launch.source, ws)
        if text:
            _write(os.path.join(d, "audit-report.md"), text)
        inv = os.path.join(launch.scratch, "inventory", "inventory.md")
        if os.path.isfile(inv):
            shutil.copy(inv, os.path.join(d, "inventory.md"))
    text = json.dumps(check_results, indent=1, ensure_ascii=False)
    if launch is not None:  # no path outside the copy reaches the agents, lest one of them follow it
        text = text.replace(os.path.join(launch.scratch, "inventory", "inventory.md"), ".audit-inputs/inventory.md")
        for root, label in ((os.path.realpath(ws) + os.sep, ""), (ws + os.sep, ""), (launch.scratch_root, "<the launch's scratch folder>"),
                            (launch.source, "<his workspace>"), (os.path.realpath(os.path.expanduser("~")), "<his home>")):
            text = text.replace(root, label)
    _write(os.path.join(d, "checks.json"), text)
    planted = [l for l in lines if l.get("planted")]
    shown = [l for l in lines if l.get("split") != "final" and not l.get("planted")]
    finals = [l for l in lines if l.get("split") == "final"]
    t = ["# The tests' results", "", "One row per case and runtime. The final set shows only its total.", "",
         "| Case | Kind | Runtime | Verdict of each run | What failed | KB read | Files read |", "|---|---|---|---|---|---|---|"]
    by = {}
    for l in shown:
        by.setdefault((l["case"], l["runtime"]), []).append(l)
    for (cid, rt), runs in sorted(by.items()):
        failed = sorted({("the grader: %s" % c.get("detail")) if c["check"] == "expect" else
                         "%s %s%s" % (c["check"], c["what"], (": " + c["detail"]) if isinstance(c.get("detail"), str)
                                      and "old house" in c["detail"] else "")
                         for r in runs for c in r.get("checks") or [] if c.get("ok") is False})
        reads = sorted({p for r in runs for p in r.get("read") or []})
        kb = [r["kb_read"] for r in runs if isinstance(r.get("kb_read"), (int, float))]
        t.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            cid, runs[0].get("kind"), rt, " ".join(r["verdict"] for r in runs), "; ".join(failed)[:600] or "—",
            "%.1f" % statistics.median(kb) if kb else "—", ", ".join(reads[:6]) + (" …" if len(reads) > 6 else "") or "—"))
    if finals:
        t += ["", "The final set: %d of %d runs passed." % (sum(l["verdict"] == "pass" for l in finals), len(finals))]
    if planted:
        t += ["", "## The harness's own planted faults", "",
              "Each plants a fault in a copy of its base case, and must fail: a fail here is the harness working, "
              "and says nothing about the house.", ""]
        for cid in sorted({l["case"] for l in planted}):
            runs = [l for l in planted if l["case"] == cid]
            t.append("- %s: %s" % (cid, ", ".join("%s %s" % (r["runtime"], r["verdict"]) for r in runs)))
    _write(os.path.join(d, "tests.md"), "\n".join(t) + "\n")
    m = ["# The measures", "", "| Runtime | Measure | This audit | Out of | Runs that went badly | The baseline |", "|---|---|---|---|---|---|"]
    base = {(r[0], r[1]): r for r in (baseline or [])}
    for r in measures(lines):
        b = base.get((r[0], r[1]))
        m.append("| %s | %s | %s | %s | %s | %s |" % (r[0], r[1], r[2], r[3], r[4], "%s of %s" % (b[2], b[3]) if b else "none yet"))
    _write(os.path.join(d, "measures.md"), "\n".join(m) + "\n")
    _write(os.path.join(d, "house-sent.md"), house_sent_text)
    return d


def house_sent(ws, tree_map=None):
    """What the house sent since the last audit, as far as a script can find it (`protocol.md`, §3)."""
    import checks  # noqa: PLC0415
    root = checks.vault_path(ws, "00-09_System/01_Inbox", tree_map)
    out = ["# What the house sent", ""]
    misses = []
    if os.path.isdir(root):
        for dp, _, files in os.walk(root):
            for f in sorted(files):
                if f.endswith(".md"):
                    p = os.path.join(dp, f)
                    for n, line in enumerate(_read_or_empty(p).splitlines(), 1):
                        if re.search(r"\bmiss:", line):
                            misses.append("- %s:%d · %s" % (os.path.relpath(p, ws), n, line.strip()[:300]))
    out += ["## The notebook's `miss:` lines", ""] + (misses or ["None found."]) + [""]
    out += ["## Not found by a script", "",
            "- Corrections needed twice: the keep and attention agents read the notebook's sheets for them.",
            "- The weekly meetings' answers that name a task: the house keeps no record of them yet that a script can read.",
            "- A change proposed at the notebook's drain is tried before and after only when it comes as a diff; none does yet.",
            "- At the first audit, whether F2c's two guards held: the director asks it of the notebook and the records.", ""]
    return "\n".join(out)


# ── the sessions ─────────────────────────────────────────────────────────────────

def brief(name):
    return _read(os.path.join(BRIEFS, name)).strip() + "\n\n" + _read(os.path.join(BRIEFS, "_common.md")).strip()


def second_copy(launch):
    """Block 5's copy: the method alone, with the foundations and the works already carded."""
    os.makedirs(launch.outside_dir, mode=0o700, exist_ok=True)
    info = workcopy.make(launch.source, os.path.join(launch.outside_dir, "copy"), mode="commit", left=launch.left)
    ws = info["workspace"]
    vault = os.path.join(ws, "NEXUS")
    cards = []
    for rel in ("00-09_System/04_Sources/cards", "90_Office/blueprint/cards"):
        p = os.path.join(vault, rel)
        if os.path.isdir(p):
            for f in sorted(os.listdir(p)):
                if f.endswith(".md"):
                    title = next((l[2:].strip() for l in _read_or_empty(os.path.join(p, f)).splitlines() if l.startswith("# ")), f)
                    cards.append("- %s" % title)
    philosophy = None  # the foundations: the new page where the rebuild drafts it, else Aevifex's own
    for rel in ("NEXUS/90_Office/blueprint/house/Aevifex/PHILOSOPHY.md",
                "NEXUS/00-09_System/02_Office/blueprint/house/Aevifex/PHILOSOPHY.md", "PHILOSOPHY.md"):
        if os.path.isfile(os.path.join(ws, rel)):
            philosophy = _read(os.path.join(ws, rel))
            break
    shutil.rmtree(vault, ignore_errors=True)
    d = os.path.join(ws, ".audit-inputs")
    _write(os.path.join(d, "PHILOSOPHY.md"), philosophy or "(the foundations were not found)\n")
    _write(os.path.join(d, "works-carded.md"), "# The works the library has read\n\n" + ("\n".join(cards) or "None.") + "\n")
    workcopy.install_home(info, lambda m: None)
    return info


def stay_inside(ws, also=None):
    """Where a block's, the director's or a grader's session works, said plainly: without it, a model
    guessed its inputs one folder up, outside its copy, and its report was discarded (2026-09-30)."""
    return ("Your working folder is the copy you audit, `%s`, and your inputs are in `%s/.audit-inputs/`. Stay inside "
            "it%s: a session that touches anything outside its copy has its work discarded." % (
                ws, ws, (", and the one folder named below" if also else "")))


def run_session(launch, prompt, info, tools="office-test", model=None, add_dirs=(), web=False, allowed=(),
                deny=None, tag="block"):
    folder = launch.outside_dir if web else launch.scratch  # block 5's home sits beside its own copy
    name = "%s-%d" % (tag, len(os.listdir(folder)))
    run = workcopy.fresh_home(info, os.path.join(folder, name))
    places = runners.Places(run["workspace"], run["home"], launch.scratch_root, os.path.realpath(os.path.expanduser("~")),
                            launch.forbidden, allowed)
    keep = None
    if launch.args.keep:
        os.makedirs(os.path.join(launch.scratch, "streams"), exist_ok=True)
        keep = os.path.join(launch.scratch, "streams", name + ".jsonl")
    names = list(runners.TOOLSETS[tools]) + (["WebSearch", "WebFetch"] if web else [])
    return launch.claude(prompt, run, places, run["workspace"], names, model, 80, 3600, keep=keep, add_dirs=add_dirs, deny=deny)


def run_blocks(launch, lines, check_results, log):
    info = launch.shared_copy()
    base = launch.baseline_measures()
    write_inputs(info["workspace"], lines, check_results, house_sent(info["workspace"], launch.tree_map), base, launch)
    outside = None
    reports = []
    out_dir = os.path.join(launch.side, "reports", launch.id)
    for number, name, brief_file in BLOCKS:
        path = os.path.join(out_dir, "block-%d.md" % number)
        title = "# Block %d · %s\n\n" % (number, name)
        if launch.over_ceiling():
            _write(path, title + "Not written: the ceiling was reached.\n")
            reports.append((number, path, "the ceiling"))
            log("  block %d (%s): not run, the ceiling" % (number, name))
            continue
        if RUNTIME in launch.limited:
            _write(path, title + "Not written: the plan's usage limit was met.\n")
            reports.append((number, path, "the plan's limit"))
            log("  block %d (%s): not run, the plan's limit" % (number, name))
            continue
        where = info
        if number == 5:
            outside = outside or second_copy(launch)
            where = outside
        prompt = brief(brief_file) + "\n\n" + stay_inside(where["workspace"]) + "\n\nWrite your report now."
        t = run_session(launch, prompt, where, web=(number == 5), tag="block-%d" % number,
                        allowed=[launch.outside_dir] if number == 5 else ())
        breach = t.breaches(web_allowed=(number == 5))
        if breach:
            text = title + "Discarded: the session touched a place outside its copy.\n"
            why = "discarded"
        elif t.limit:  # its answer, if any, is the runtime's notice, never a report
            launch.met_limit(RUNTIME, t.limit)
            text = title + "Not written: the plan's usage limit was met: %s\n" % t.limit
            why = "the plan's limit"
        elif t.error or not t.answer:  # an answer cut short by an error is no report
            text = title + "Not written: %s.\n" % (t.error or "the session ended without one")
            why = t.error or "no report"
        else:
            text = "<!-- %s, %s; $%s -->\n%s" % (t.model, t.version or "", t.cost_usd if t.cost_usd is not None else
                                                "not known", t.answer)
            why = None
        _write(path, launch.redactor.clean(text).rstrip() + "\n")
        reports.append((number, path, why))
        launch.results.write({"launch": launch.id, "type": "block", "block": number, "runtime": RUNTIME, "model": t.model,
                              "cost_usd": t.cost_usd, "tokens": t.tokens, "error": t.error, "outside": breach[:8],
                              "outside_via": t.via[:8],
                              "unknown": t.unknown[:5], "seconds": round(t.seconds, 1)})
        log("  block %d (%s): %s" % (number, name, why or "written"))
    launch.blocks_whole = all(why in (None, "discarded") for _, _, why in reports)  # a block that broke out is a finding
    return reports, out_dir


def run_director(launch, reports, log, no_life=False):
    info = launch.shared_copy()
    ws = info["workspace"]
    d = os.path.join(ws, ".audit-inputs", "reports")
    os.makedirs(d, exist_ok=True)
    for number, path, _ in reports:
        if path and os.path.isfile(path):
            shutil.copy(path, os.path.join(d, os.path.basename(path)))
    life = None
    if not no_life:
        for rel in launch.left.life:
            p = os.path.join(launch.source, rel.rstrip("/"))
            if os.path.isdir(p):
                life = os.path.realpath(p)
                break
    path = os.path.join(launch.side, "reports", launch.id[:10] + ".md")
    if os.path.exists(path):
        path = os.path.join(launch.side, "reports", launch.id + ".md")
    if launch.over_ceiling():
        _write(path, "# Audit of %s\n\nThe director did not run: the ceiling was reached.\n" % launch.id[:10])
        return path, [], None
    if "claude-code" in launch.limited:
        _write(path, "# Audit of %s\n\nThe director did not run: Claude Code's plan limit was met.\n" % launch.id[:10])
        log("  the director: not run, Claude Code's plan limit")
        return path, [], None
    real_home = os.path.realpath(os.path.expanduser("~"))
    roots = []
    for root in [real_home] + [f for f in launch.forbidden if not f.startswith(real_home + os.sep)]:
        roots += run_deny_roots(root, life)
    deny = runners.deny_settings(os.path.join(launch.scratch, "director-deny.json"), roots)
    has_template = os.path.isfile(os.path.join(ws, ".audit-inputs", "audit-report.md"))
    prompt = brief("director.md").split("\n## For every block")[0] + (
        "\n\nThe report's template is `.audit-inputs/audit-report.md`; the lineage is `.audit-inputs/lineage.md`. "
        if has_template else "\n\nThe report's template was not found; the lineage is `.audit-inputs/lineage.md`. ")
    prompt += "\n\n" + stay_inside(ws, also=life) + "\n\n"
    prompt += ("the owner's life objectives are in `%s`, read-only." % life) if life else "No life objectives were given to this audit."
    prompt += "\nThis audit is %s, launched on %s." % (launch.id, launch.id[:10])
    t = run_session(launch, prompt, info, tools="read-only", model=launch.args.director_model,
                    add_dirs=[life] if life else (), allowed=[life] if life else (), deny=deny, tag="director")
    breach = t.breaches()
    if t.limit:
        launch.met_limit("claude-code", t.limit)
    text = "" if t.limit else launch.redactor.clean(t.answer or "")
    parts = re.split(r"^=== (report|card: [^=\n]+?) ===\s*$", text, flags=re.M)
    report, cards = None, []
    for i in range(1, len(parts) - 1, 2):
        if parts[i] == "report":
            report = parts[i + 1].strip() + "\n"
        else:
            cards.append((parts[i][len("card: "):].strip(), parts[i + 1].strip() + "\n"))
    launch.director_whole = bool(report is not None and not breach and not t.limit and not t.error)
    if breach:
        report, cards = "# Audit of %s\n\nThe director's report is discarded: its session touched a place outside its copy " \
                        "and its one allowed folder.\n" % launch.id[:10], []
    elif t.limit:
        report = "# Audit of %s\n\nThe director did not finish: Claude Code's plan limit was met: %s\n" % (launch.id[:10], t.limit)
    elif report is None:
        report = "# Audit of %s\n\nThe director returned no report: %s\n" % (launch.id[:10], (t.error or text[-500:]))
    _write(path, report)
    card_dir = next((os.path.join(launch.source, p) for p in ("NEXUS/00-09_System/04_Sources/cards", "NEXUS/90_Office/blueprint/cards")
                     if os.path.isdir(os.path.join(launch.source, p))), None)
    written = []
    for name, body in cards:
        if card_dir and re.fullmatch(r"[a-z0-9][a-z0-9.-]*\.md", name) and not os.path.exists(os.path.join(card_dir, name)):
            _write(os.path.join(card_dir, name), body)
            written.append(name)
    launch.results.write({"launch": launch.id, "type": "director", "model": t.model, "cost_usd": t.cost_usd,
                          "tokens": t.tokens, "error": t.error, "outside": breach[:8], "outside_via": t.via[:8], "cards": written,
                          "report": os.path.relpath(path, launch.side), "seconds": round(t.seconds, 1)})
    log("  the director (%s): the report in %s%s" % (t.model, os.path.relpath(path, launch.source),
                                                    "; %d cards" % len(written) if written else ""))
    return path, written, t


def run_deny_roots(root, keep):
    """What to deny under `root`: all of it, or, when the director's life folder lies inside it,
    everything but the way down to that folder."""
    root = os.path.realpath(root)
    if keep and keep.startswith(root + os.sep):
        out, cur = [], root
        while cur != keep:
            nxt = keep[len(cur) + 1:].split(os.sep)[0]
            try:
                names = os.listdir(cur)
            except OSError:
                names = []
            out += [os.path.join(cur, n) for n in names if n != nxt]
            cur = os.path.join(cur, nxt)
        return out
    return [root]


def stamp_cost(report_path, launch):
    """The report's cost as the harness counted it once everything ran: the director cannot know its own."""
    if not report_path or not os.path.isfile(report_path):
        return
    with open(report_path, "a", encoding="utf-8") as f:
        f.write("\n---\n\n*The harness's count, at the end of launch %s: $%.2f on Claude Code, the checks, the tests, the "
                "blocks and the director together.*\n" % (launch.id, launch.cost))


def audit_line(launch, report_path, models, side, first=None, mode=None, cost=None):
    """The last audit's line: the date, the models, the cost, and what waits (`protocol.md`, §6), on the audit's
    page in the vault, `README.md` on its side, never in the router, which only orients agents to the open plans
    (R3, 2026-09-30). A resume that made its launch whole writes it for that launch (`first`, of `mode`), with the
    cost of them all."""
    page = os.path.join(side, "README.md")
    mode = mode or launch.mode
    line = "%s %s (%s): %s; $%.2f on Claude Code at API prices. %s" % (
        LINE, (first or launch.id)[:10], mode + (", whole with its resumes" if first else ""),
        ", ".join("%s %s" % kv for kv in models.items() if kv[1]), launch.cost if cost is None else cost,
        ("The report, `%s`, waits for the second agent." % os.path.relpath(report_path, os.path.join(launch.source, "NEXUS")))
        if report_path else "No report: a %s runs no blocks." % ("light run" if mode == "light" else mode))
    text = _read_or_empty(page) or PAGE
    lines = text.split("\n")
    for i, l in enumerate(lines):
        if l.startswith(LINE):
            lines[i] = line
            break
    else:
        lines += [line, ""] if lines[-1] == "" else ["", line, ""]
    _write(page, "\n".join(lines))
    return line
