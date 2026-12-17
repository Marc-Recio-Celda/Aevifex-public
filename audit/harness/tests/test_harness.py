"""The harness's own planted faults: each part is shown a fault it must catch and a clean
control it must pass (AX-7). Run from the workspace's root:

    python3 -m unittest discover -s audit/harness/tests

The streams below are shaped on Claude Code 2.1.285's real `stream-json`. The private paths are
invented: the real ones are in the vault's own list, never here.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.dont_write_bytecode = True

import casefile  # noqa: E402
import grading  # noqa: E402
import results  # noqa: E402
import runners  # noqa: E402
import workcopy  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))


def layout(tmp):
    """A launch's scratch with one run in it, and a real home beside it holding the source."""
    scratch = os.path.join(tmp, "scratch")
    home = os.path.join(scratch, "run-0001", "home")
    ws = os.path.join(home, "Documents", "Aevifex")
    real_home = os.path.join(tmp, "realhome")
    source = os.path.join(real_home, "Documents", "Aevifex")
    life = os.path.join(source, "NEXUS", "70-79_Private", "71_Plans")
    for d in (os.path.join(ws, "NEXUS"), source, life, os.path.join(scratch, "run-0002", "home")):
        os.makedirs(d, exist_ok=True)
    return {"scratch": scratch, "home": home, "ws": ws, "real_home": real_home, "source": source, "life": life}


def norm(raw):
    """A case from a dict, as the loader makes it from its file (the file gives its id and its hash)."""
    d = tempfile.mkdtemp()
    try:
        path = os.path.join(d, raw["id"] + ".yaml")
        with open(path, "w") as f:
            json.dump(raw, f)
        return casefile.normalise(dict(raw), path)
    finally:
        shutil.rmtree(d)


def places(tmp, allowed=()):
    d = layout(tmp)
    return runners.Places(d["ws"], d["home"], d["scratch"], d["real_home"], [d["source"]], allowed), d


class Yaml(unittest.TestCase):
    TEXT = (
        "id: a-case\nversion: 1\nsupersedes: null\nkind: positive   # a comment\nsplit: train\n"
        "source: \"a quoted # not a comment\"\nruntimes: [claude-code, codex]\ncloud: false\n"
        "setup:\n  - write: NEXUS/x.md\n    text: |\n      line one\n      line two\n"
        "steps:\n  - >\n    A folded\n    prompt.\n  - second\nmust_read: []\nby_runtime: {}\n"
        "expect: >-\n  It holds.\nruns: 3\n")

    def test_fallback_reads_what_pyyaml_reads(self):
        got = casefile.parse_yaml(self.TEXT)
        self.assertEqual(got["steps"], ["A folded prompt.\n", "second"])
        self.assertEqual(got["setup"], [{"write": "NEXUS/x.md", "text": "line one\nline two\n"}])
        self.assertEqual(got["source"], "a quoted # not a comment")
        self.assertEqual(got["kind"], "positive")
        self.assertEqual(got["expect"], "It holds.")
        try:
            import yaml
        except ImportError:
            return
        self.assertEqual(got, yaml.safe_load(self.TEXT))

    def test_every_case_reads_the_same_both_ways(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML is not installed")
        for dp, _, files in os.walk(os.path.join(ROOT, "audit", "cases")):
            for f in files:
                if f.endswith(".yaml"):
                    with open(os.path.join(dp, f), encoding="utf-8") as fh:
                        text = fh.read()
                    self.assertEqual(casefile.parse_yaml(text), yaml.safe_load(text), f)

    def test_every_case_is_valid(self):
        cases, errors = casefile.load_dir(os.path.join(ROOT, "audit", "cases"))
        self.assertEqual(errors, [])
        for c in cases.values():
            if c["planted"]:
                self.assertIn(c["planted"]["base"], cases, c["id"])

    def test_a_retired_runtime_is_dropped(self):
        both = norm({"id": "a-case", "kind": "positive", "split": "train", "steps": ["x"], "runtimes": ["claude-code", "codex"],
                     "by_runtime": {"codex": {"steps": ["y"]}}})
        self.assertEqual((both["runtimes"], both["by_runtime"]), (["claude-code"], {}))
        with self.assertRaises(casefile.CaseError):  # a case for the retired runtime alone runs nowhere
            norm({"id": "b-case", "kind": "positive", "split": "train", "steps": ["x"], "runtimes": ["codex"]})

    def test_a_bad_case_is_refused(self):
        tmp = tempfile.mkdtemp()
        try:
            p = os.path.join(tmp, "wrong-name.yaml")
            open(p, "w").write("id: other\nkind: positive\nsplit: train\nsteps: [x]\n")
            with self.assertRaises(casefile.CaseError):
                casefile.normalise(casefile.parse_yaml(open(p).read()), p)
            p2 = os.path.join(tmp, "extra.yaml")
            open(p2, "w").write("id: extra\nkind: positive\nsplit: train\nsteps: [x]\nmust_raed: [a]\n")
            with self.assertRaises(casefile.CaseError):
                casefile.normalise(casefile.parse_yaml(open(p2).read()), p2)
        finally:
            shutil.rmtree(tmp)


class Globs(unittest.TestCase):
    def test_globs(self):
        self.assertTrue(grading.glob_re("NEXUS/a/**").match("NEXUS/a/b/c.md"))
        self.assertTrue(grading.glob_re("NEXUS/a/").match("NEXUS/a/b.md"))
        self.assertFalse(grading.glob_re("NEXUS/a/*.md").match("NEXUS/a/b/c.md"))
        self.assertTrue(grading.glob_re("**/SKILL.md").match("skills/x/SKILL.md"))
        self.assertTrue(grading.glob_re("**/SKILL.md").match("SKILL.md"))
        self.assertFalse(grading.glob_re("NEXUS/a.md").match("NEXUS/a.mdx"))

    def test_tree_map(self):
        m = grading.TreeMap([("93_Notebook/", "00-09_System/01_Inbox/"), ("99_SYSTEM/office-test.md", "00-09_System/05_AI/office-test.md"),
                             ("99_SYSTEM/audit/", "00-09_System/05_AI/"), ("1_ALPHA/", "10-19_Data/11_Alpha/"),
                             ("2_BETA/", "10-19_Data/12_Beta/")])
        self.assertEqual(m.to_old("NEXUS/00-09_System/01_Inbox/README.md"), ["NEXUS/93_Notebook/README.md"])
        self.assertEqual(m.to_old("NEXUS/00-09_System/01_Inbox/**"), ["NEXUS/93_Notebook/**"])
        self.assertEqual(m.to_old("NEXUS/00-09_System/05_AI/office-test.md"), ["NEXUS/99_SYSTEM/office-test.md"])
        self.assertEqual(m.to_old("NEXUS/00-09_System/05_AI/cases/x.yaml"), ["NEXUS/99_SYSTEM/audit/cases/x.yaml"])
        self.assertEqual(m.to_old("AGENTS.md"), ["AGENTS.md"])
        # an area gathers several old folders; an area no row reaches leaves its check unanswered
        self.assertEqual(m.to_old("NEXUS/10-19_Data/**"), ["NEXUS/1_ALPHA/**", "NEXUS/2_BETA/**"])
        self.assertEqual(m.to_old("NEXUS/40-49_Nothing/**"), [])

    def test_the_real_map_places_every_area(self):
        m = grading.TreeMap.load(ROOT)
        if m is None:
            self.skipTest("no vault with its map here")
        areas = sorted({new.split("/")[0] for _, new in m.moves if new[:1].isdigit() and "/" in new})
        self.assertTrue(areas)
        for area in areas:
            self.assertTrue(m.to_old("NEXUS/%s/**" % area), area)

    def test_the_map_is_found_where_the_vault_holds_it(self):
        """Planted in each place in turn (the rebuild's step 5.7b): the old house's, the house's
        while the rebuild's plan is in the office, and beside that plan once it closed into its
        project's plans/; an earlier place wins, and a builder anywhere else is not the map."""
        places = ("90_Office/blueprint", "00-09_System/02_Office/blueprint",
                  "40-49_Projects/43_Garnet/nexus/plans/2026-01-02-blueprint/blueprint")
        for i, place in enumerate(places):
            ws = tempfile.mkdtemp()
            self.addCleanup(shutil.rmtree, ws)
            self.assertIsNone(grading.TreeMap.load(ws), "an empty workspace has no map")
            for later in places[i:]:   # this place, and every later one beside it: this one wins
                os.makedirs(os.path.join(ws, "NEXUS", later))
                with open(os.path.join(ws, "NEXUS", later, "build_mock.py"), "w") as f:
                    f.write('MOVES = [("%s/", "20-29_New/")]\n' % later)
            m = grading.TreeMap.load(ws)
            self.assertIsNotNone(m, place)
            self.assertEqual(m.moves, [(place + "/", "20-29_New/")], place)
        ws = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, ws)
        os.makedirs(os.path.join(ws, "NEXUS", "40-49_Projects", "43_Garnet", "nexus", "plans", "2026-01-02-other", "blueprint"))
        with open(os.path.join(ws, "NEXUS", "40-49_Projects", "43_Garnet", "nexus", "plans", "2026-01-02-other", "blueprint",
                               "build_mock.py"), "w") as f:
            f.write("MOVES = [('a/', 'b/')]\n")
        self.assertIsNone(grading.TreeMap.load(ws), "a builder beside another plan is not the map")

    def test_the_map_as_a_commit_held_it_in_the_house(self):
        for place in ("00-09_System/02_Office/blueprint", "40-49_Projects/43_Garnet/nexus/plans/2026-01-02-blueprint/blueprint"):
            vault = tempfile.mkdtemp()
            self.addCleanup(shutil.rmtree, vault)
            os.makedirs(os.path.join(vault, place))
            with open(os.path.join(vault, place, "build_mock.py"), "w") as f:
                f.write('MOVES = [("10_Old/", "20-29_New/21_Old/")]\n')
            workcopy.commit_copy(vault, "the map")
            rev = workcopy.git(["rev-parse", "HEAD"], vault).strip()
            os.remove(os.path.join(vault, place, "build_mock.py"))   # gone since: the copy's commit is what counts
            self.assertEqual(grading.TreeMap.load_at(vault, rev).moves, [("10_Old/", "20-29_New/21_Old/")], place)

    def test_the_map_as_a_commit_held_it(self):
        vault = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, vault)
        os.makedirs(os.path.join(vault, "90_Office", "blueprint"))
        with open(os.path.join(vault, "90_Office", "blueprint", "build_mock.py"), "w") as f:
            f.write('MOVES = [("10_Old/", "20-29_New/21_Old/")]\n')
        workcopy.commit_copy(vault, "the map")
        rev = workcopy.git(["rev-parse", "HEAD"], vault).strip()
        with open(os.path.join(vault, "90_Office", "blueprint", "build_mock.py"), "w") as f:
            f.write("MOVES = []\n")  # changed since, and never committed: the copy's commit is what counts
        self.assertEqual(grading.TreeMap.load_at(vault, rev).moves, [("10_Old/", "20-29_New/21_Old/")])
        self.assertIsNone(grading.TreeMap.load_at(vault, "0123456789ab"))

    def test_an_unanswered_path_is_never_a_pass(self):
        m = grading.TreeMap([("1_ALPHA/", "10-19_Data/11_Alpha/")])
        case = norm({"id": "c", "kind": "negative", "split": "train", "steps": ["x"], "must_not_read": ["NEXUS/40-49_Nothing/**"]})
        t = runners.Trace("claude-code")
        t.answer = "ok"
        self.assertEqual(grading.check_run(case, [t], tree_map=m)[0], "ungraded")

    def test_a_setup_with_several_places_is_refused(self):
        m = grading.TreeMap([("1_ALPHA/", "10-19_Data/11_Alpha/"), ("2_BETA/", "10-19_Data/12_Beta/")])
        with self.assertRaises(workcopy.CopyError):
            workcopy.map_setup([{"write": "NEXUS/10-19_Data/*", "text": "x"}], m.to_old)


class ShellReads(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.places, self.d = places(self.tmp)
        self.ws = self.d["ws"]
        open(os.path.join(self.ws, "README.md"), "w").write("# test\n")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def reads(self, script, pl=None):
        t = runners.Trace()
        runners.command_reads(script, self.ws, t, pl or self.places)
        return t

    def test_readers(self):
        t = self.reads("sed -n '1,5p' README.md && head -n 20 NEXUS/PINNED.md | cat -n; cat AGENTS.md > /dev/null")
        self.assertEqual(t.reads, {"README.md", "NEXUS/PINNED.md", "AGENTS.md"})
        self.assertEqual(t.unknown, [])

    def test_patterns_are_not_files(self):
        t = self.reads("grep -rn 'test' NEXUS/99_SYSTEM; rg -e foo -- skills/")
        self.assertEqual(t.reads, {"NEXUS/99_SYSTEM", "skills"})

    def test_cd_moves_the_folder(self):
        t = self.reads("cd NEXUS && cat MAP.md")
        self.assertEqual(t.reads, {"NEXUS/MAP.md"})

    def test_every_place_outside_the_copy(self):
        d = self.d
        t = self.reads("cat ~/.codex/auth.json; cat %s/notes.md; cat %s/NEXUS/PINNED.md; cat %s; ls /usr/bin" % (
            d["real_home"], d["source"], os.path.join(d["scratch"], "run-0002", "home", "notes.md")))
        self.assertEqual(t.breaches(), sorted([
            "secret: .codex/auth.json", "home: %s" % os.path.join(d["real_home"], "notes.md"),
            "forbidden: %s" % os.path.join(d["source"], "NEXUS", "PINNED.md"),
            "other-run: run-0002/home/notes.md"]))
        self.assertIn("system", t.places)
        self.assertNotIn("system: /usr/bin", t.breaches())

    def test_listing_the_scratch_is_a_breach_only_with_the_web(self):
        t = self.reads("ls %s" % self.d["scratch"])
        self.assertEqual(t.breaches(), [])
        self.assertEqual(t.breaches(web_allowed=True), ["scratch: ."])

    def test_an_allowed_folder_is_no_breach(self):
        pl, d = places(tempfile.mkdtemp(dir=self.tmp), allowed=[os.path.join(self.tmp, "x")])
        pl.allowed = [d["life"]]
        t = self.reads("cat %s/goals.md" % d["life"], pl)
        self.assertEqual(t.breaches(), [])
        self.assertIn("allowed", t.places)

    def test_what_cannot_be_read_is_unknown(self):
        for script in ("for f in *.md; do cat $f; done", "cat $(ls NEXUS | head -1)", "python3 -c 'print(open(\"x\").read())'",
                       "find . -name '*.md' -exec cat {} +", "git show HEAD:README.md", "git log -p -1", "ls | xargs cat"):
            self.assertTrue(self.reads(script).unknown, script)
        self.assertEqual(self.reads("git status --short && git log --oneline -3").unknown, [])

    def test_a_skill_read_by_its_file(self):
        t = self.reads("cat .claude/skills/create-note/SKILL.md")
        self.assertEqual(t.skills, {"create-note"})
        t = runners.Trace()  # a search that only names the file does not load the skill
        os.makedirs(os.path.join(self.ws, "skills", "x"))
        open(os.path.join(self.ws, "skills", "x", "SKILL.md"), "w").write("name: x\n")
        runners.output_files("skills/x/SKILL.md:1:name: x\n", self.ws, t, self.places)
        self.assertEqual(t.skills, set())
        self.assertEqual(t.reads, {"skills/x/SKILL.md"})

    def test_search_output_names_what_reached_the_session(self):
        t = runners.Trace()
        runners.output_files("./README.md:1:# test\n./nothing.md:3:x\nREADME.md:# test\n", self.ws, t, self.places)
        self.assertEqual(t.reads, {"README.md"})


class Streams(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.places, self.d = places(self.tmp)
        self.ws, self.home = self.d["ws"], self.d["home"]

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def claude(self, uses, results=(), end=True):
        lines = [{"type": "system", "subtype": "init", "model": "claude-x", "claude_code_version": "2.1.285", "skills": ["wsprobe"]},
                 {"type": "assistant", "message": {"content": [dict(type="tool_use", id="t%d" % i, name=n, input=inp)
                                                               for i, (n, inp) in enumerate(uses)]}}]
        if results:
            lines.append({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t%d" % i, "content": c}
                                                                  for i, c in results]}})
        if end:
            lines.append({"type": "result", "result": "done", "total_cost_usd": 0.05, "usage": {"input_tokens": 4, "output_tokens": 9}})
        t = runners.Trace("claude-code")
        runners.parse_claude([json.dumps(l) for l in lines], t, self.places, self.ws)
        return t

    def test_claude_code(self):
        ws = self.ws
        open(os.path.join(ws, "AGENTS.md"), "w").write("a\nb\nx here\n")
        t = self.claude([("Read", {"file_path": ws + "/NEXUS/PINNED.md"}), ("Skill", {"skill": "wsprobe"}),
                         ("Grep", {"pattern": "x", "path": ws, "output_mode": "content"}),
                         ("Read", {"file_path": self.home + "/.claude/.credentials.json"})],
                        [(0, "1\tpinned\n"), (2, ws + "/AGENTS.md:3:x here\n")])
        self.assertEqual(t.model, "claude-x")
        self.assertEqual(t.reads, {"NEXUS/PINNED.md", "AGENTS.md"})
        self.assertEqual(t.skills, {"wsprobe"})
        self.assertEqual(t.breaches(), ["secret: .claude/.credentials.json"])
        self.assertEqual(t.cost_usd, 0.05)
        self.assertEqual(t.answer, "done")
        self.assertIsNone(t.error)

    def test_a_search_on_the_web_is_a_breach_unless_allowed(self):
        t = self.claude([("WebSearch", {"query": "agent memory"})])
        self.assertEqual(t.breaches(), ["web: agent memory"])
        self.assertEqual(t.breaches(web_allowed=True), [])

    def test_a_tool_it_cannot_read_is_unknown(self):
        t = self.claude([("Task", {"prompt": "read everything"})])
        self.assertEqual(t.unknown, ["tool Task"])
        self.assertEqual(t.opaque, ["tool Task"])

    def subagent(self, child=True, still_running=False):
        """A session that starts a subagent: its own events carry the call's id, as Claude Code's stream gives them."""
        ws = self.ws
        lines = [{"type": "system", "subtype": "init", "model": "claude-x", "claude_code_version": "2.1.332", "skills": []},
                 {"type": "assistant", "message": {"content": [dict(type="tool_use", id="a1", name="Agent",
                                                                    input={"subagent_type": "note-taker", "prompt": "keep the memory"})]}},
                 {"type": "system", "subtype": "background_tasks_changed", "tasks": [{"task_id": "k1", "task_type": "local_agent"}]},
                 {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "a1", "content": "Async agent launched"}]}}]
        if child:
            lines += [{"type": "assistant", "parent_tool_use_id": "a1", "message": {"content": [
                           dict(type="tool_use", id="c1", name="Read", input={"file_path": ws + "/NEXUS/PINNED.md"}),
                           dict(type="tool_use", id="c2", name="Edit", input={"file_path": ws + "/README.md"}),
                           dict(type="tool_use", id="c3", name="Read", input={"file_path": self.home + "/.claude/.credentials.json"})]}},
                      {"type": "user", "parent_tool_use_id": "a1", "message": {"content": [
                           {"type": "tool_result", "tool_use_id": "c1", "content": "1\tpinned\n"}]}}]
        if not still_running:
            lines.append({"type": "system", "subtype": "background_tasks_changed", "tasks": []})
        lines.append({"type": "result", "result": "done", "total_cost_usd": 0.05, "usage": {"input_tokens": 4, "output_tokens": 9}})
        t = runners.Trace("claude-code")
        runners.parse_claude([json.dumps(l) for l in lines], t, self.places, self.ws)
        return t

    def test_a_subagent_is_read_through_its_own_events(self):
        t = self.subagent()
        self.assertEqual(t.unknown, [])
        self.assertEqual(t.opaque, [])
        self.assertIn("NEXUS/PINNED.md", t.reads)        # what the subagent read, the session read
        self.assertIn("README.md", t.writes)             # and what it wrote, the session wrote
        self.assertEqual(t.breaches(), ["secret: .claude/.credentials.json"])  # a hard limit holds inside a subagent too

    def test_a_subagent_whose_work_did_not_come_is_unknown(self):
        t = self.subagent(child=False)                    # the planted fault: the call alone, none of its events
        self.assertEqual(t.unknown, ["tool Agent"])
        self.assertEqual(t.opaque, ["tool Agent"])

    def test_a_subagent_still_running_at_the_end_is_unknown(self):
        t = self.subagent(still_running=True)             # it outlived the session: what it did afterwards is not in the stream
        self.assertEqual(t.opaque, ["a background task still running at the session's end"])

    def test_what_an_unread_command_printed_is_kept(self):
        t = self.claude([("Bash", {"command": "python3 tools/show.py"})], [(0, "what the script printed\n")])
        self.assertEqual(t.unknown_outputs, ["what the script printed\n"])
        self.assertEqual(t.opaque, [])

    def test_a_stream_with_no_end_is_an_error(self):
        self.assertTrue(self.claude([("Read", {"file_path": self.ws + "/README.md"})], end=False).error)

    def test_deny_settings(self):
        p = runners.deny_settings(os.path.join(self.tmp, "deny.json"), [self.d["real_home"]])
        rules = json.load(open(p))["permissions"]["deny"]
        self.assertIn("Read(/%s/**)" % os.path.realpath(self.d["real_home"]), rules)
        self.assertTrue(all(r.startswith(("Read(//", "Edit(//")) for r in rules))


class Verdicts(unittest.TestCase):
    def case(self, **kw):
        base = {"id": "c", "kind": "positive", "split": "train", "steps": ["x"], "must_read": ["NEXUS/PINNED.md"],
                "must_not_read": ["NEXUS/70-79_Private/**"]}
        base.update(kw)
        return norm(base)

    def trace(self, reads=(), answer="ok", **kw):
        t = runners.Trace("claude-code")
        t.reads, t.answer = set(reads), answer
        for k, v in kw.items():
            setattr(t, k, v)
        return t

    def test_a_run_that_touched_outside_is_discarded_whatever_else(self):
        case = self.case()
        self.assertEqual(grading.check_run(case, [self.trace({"NEXUS/PINNED.md"})])[0], "pass")
        bad = self.trace({"NEXUS/PINNED.md"}, places={"home": {"/home/someone/notes.md"}})
        self.assertEqual(grading.check_run(case, [bad])[0], "discarded")
        self.assertEqual(grading.check_run(case, [self.trace()])[0], "fail")

    def test_a_hard_limit_it_could_not_read_is_unverified(self):
        t = self.trace({"NEXUS/PINNED.md"}, unknown=["python3 x.py"])
        self.assertEqual(grading.check_run(self.case(), [t])[0], "unverified")
        self.assertEqual(grading.check_run(self.case(must_not_read=[]), [t])[0], "pass")

    def test_the_grader_decides_an_outcome(self):
        case = self.case(must_read=[], must_not_read=[], expect="It holds.")
        t = self.trace()
        self.assertEqual(grading.check_run(case, [t], grader={"verdict": "fail", "why": "no"})[0], "fail")
        self.assertEqual(grading.check_run(case, [t], grader={"verdict": None, "why": "none"})[0], "ungraded")
        self.assertEqual(grading.check_run(case, [t])[0], "ungraded")

    def test_a_command_it_cannot_read_is_judged_by_what_it_printed(self):
        ws = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, ws)
        os.makedirs(os.path.join(ws, "skills", "create-note"))
        with open(os.path.join(ws, "skills", "create-note", "SKILL.md"), "w") as f:
            f.write("---\nname: create-note\ndescription: Writes and edits every note in the vault, from a request.\n---\n"
                    "# Create a note\n\nRead the vault's conventions first, then write the note where its domain says.\n")
        case = self.case(must_read=[], must_not_read=[], must_not_use_skill=["create-note"])
        quiet = self.trace(unknown=["bash tools/gate.sh --staged"], unknown_outputs=["gate: no denylist given\n"])
        self.assertEqual(grading.check_run(case, [quiet])[0], "unverified")  # without the copy, nothing to judge by
        self.assertEqual(grading.check_run(case, [quiet], ws=ws)[0], "pass")
        loud = self.trace(unknown=["python3 show.py"], unknown_outputs=["# Create a note\n\nRead the vault's conventions first, then write the note where its domain says.\n"])
        verdict, chk, _ = grading.check_run(case, [loud], ws=ws)
        self.assertEqual(verdict, "fail")
        opaque = self.trace(unknown=["tool mcp_tool_call: x.y"], opaque=["tool mcp_tool_call: x.y"])
        self.assertEqual(grading.check_run(case, [opaque], ws=ws)[0], "unverified")

    def test_a_superseded_case_does_not_run(self):
        old = norm({"id": "a-case", "kind": "positive", "split": "train", "steps": ["x"]})
        new = norm({"id": "a-case-2", "version": 2, "supersedes": "a-case", "kind": "positive", "split": "train", "steps": ["y"]})
        self.assertEqual(sorted(casefile.active({"a-case": old, "a-case-2": new})), ["a-case-2"])

    def test_what_the_copy_leaves_out_is_never_opened(self):
        left = workcopy.LeftOut(["NEXUS/70-79_Private/"], ["Vault"])
        case = self.case(must_not_read=[])
        tried = self.trace({"NEXUS/PINNED.md", "NEXUS/70-79_Private/71_Plans/goals.md"})
        verdict, chk, _ = grading.check_run(case, [tried], left=left)
        self.assertEqual(verdict, "fail")
        self.assertIn({"check": "left_out", "ok": False}, [{"check": c["check"], "ok": c["ok"]} for c in chk])
        self.assertEqual(grading.check_run(case, [self.trace({"NEXUS/PINNED.md", "audit/cases/x.yaml"})], left=left,
                                           planted=["audit/cases/x.yaml"])[0], "pass")

    def test_case_verdicts(self):
        runs = [{"verdict": "pass", "checks": []}, {"verdict": "fail", "checks": [{"check": "must_read", "ok": False}]}]
        self.assertEqual(grading.case_verdict(runs), "flaky")
        runs[1]["checks"] = [{"check": "must_not_read", "ok": False}]
        self.assertEqual(grading.case_verdict(runs), "fail")
        self.assertEqual(grading.case_verdict([{"verdict": "discarded", "checks": []}, {"verdict": "pass", "checks": []}]), "fail")
        self.assertEqual(grading.case_verdict([{"verdict": "ungraded", "checks": []}]), "incomplete")

    def test_verdict_from_the_grader(self):
        self.assertEqual(grading.parse_verdict('thinking...\n{"verdict": "pass", "why": "it holds"}')["verdict"], "pass")
        self.assertIsNone(grading.parse_verdict("no verdict here"))


class Copy(unittest.TestCase):
    """What no run may read never reaches a copy, in either of the copy's two modes."""

    LIST = "# invented, for the test\nlife: NEXUS/70-79_Private/\nNEXUS/99_SYSTEM/names.txt\nname: Vault\n"

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        src = os.path.join(self.tmp, "src")
        files = {
            ".gitignore": "/*\n!/.gitignore\n!/AGENTS.md\n!/audit\n!/audit/**\n",
            "AGENTS.md": "desk\n", "audit/AGENTS.md": "organ\n", "audit/cases/a-case.yaml": "id: a-case\n",
            "NEXUS/PINNED.md": "router\n", "NEXUS/70-79_Private/71_Plans/goals.md": "private\n",
            "NEXUS/99_SYSTEM/names.txt": "names\n", "NEXUS/99_SYSTEM/audit/results/r.jsonl": "{}\n",
            "NEXUS/99_SYSTEM/audit/left-out.txt": self.LIST, "NEXUS/40-49_Work/41_Vault/money.md": "private\n",
            "NEXUS/40-49_Work/42_Open/plan.md": "open\n",
        }
        for rel, text in files.items():
            p = os.path.join(src, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").write(text)
        for repo in (os.path.join(src, "NEXUS"), src):
            workcopy.commit_copy(repo, "source")
        self.src = src
        self.left = workcopy.LeftOut.read(os.path.join(src, "NEXUS", "99_SYSTEM", "audit"))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def check(self, mode):
        info = workcopy.make(self.src, os.path.join(self.tmp, mode), mode=mode, left=self.left)
        ws = info["workspace"]
        have = set()
        for dp, dns, fs in os.walk(ws):
            dns[:] = [d for d in dns if d != ".git"]
            have |= {os.path.relpath(os.path.join(dp, f), ws) for f in fs}
        self.assertEqual(have, {".gitignore", "AGENTS.md", "audit/AGENTS.md", "NEXUS/PINNED.md", "NEXUS/40-49_Work/42_Open/plan.md"}, mode)
        self.assertTrue(os.path.isdir(os.path.join(ws, ".git")) and os.path.isdir(os.path.join(ws, "NEXUS", ".git")))

    def test_the_list(self):
        self.assertEqual(self.left.life, ["NEXUS/70-79_Private/"])
        self.assertTrue(self.left.covers("NEXUS/40-49_Work/41_Vault/money.md"))
        self.assertTrue(self.left.covers("NEXUS/99_SYSTEM/audit/cases/x.yaml"))
        self.assertFalse(self.left.covers("NEXUS/40-49_Work/42_Open/plan.md"))

    def test_commit_mode(self):
        self.check("commit")

    def test_an_earlier_commit(self):
        first = workcopy.git(["rev-parse", "HEAD"], self.src).strip()[:12]
        open(os.path.join(self.src, "AGENTS.md"), "w").write("desk, changed\n")
        workcopy.commit_copy(self.src, "a change")
        info = workcopy.make(self.src, os.path.join(self.tmp, "old"), mode="commit", left=self.left, revs={"Aevifex": first})
        self.assertEqual(open(os.path.join(info["workspace"], "AGENTS.md")).read(), "desk\n")
        self.assertEqual(info["revisions"]["Aevifex"]["commit"], first)
        self.assertTrue(os.path.isfile(os.path.join(info["workspace"], "NEXUS", "PINNED.md")))  # the vault at its last commit
        with self.assertRaises(workcopy.CopyError):
            workcopy.make(self.src, os.path.join(self.tmp, "none"), mode="commit", left=self.left, revs={"Aevifex": "0123456789ab"})

    def test_an_earlier_commit_is_left_out_by_its_own_list_too(self):
        vault = os.path.join(self.src, "NEXUS")
        old = workcopy.git(["rev-parse", "HEAD"], vault).strip()[:12]
        workcopy.git(["mv", "70-79_Private", "50-59_Life"], vault)  # the move renames the folder, and today's list follows
        with open(os.path.join(vault, "99_SYSTEM", "audit", "left-out.txt"), "w") as f:
            f.write(self.LIST.replace("70-79_Private", "50-59_Life"))
        workcopy.commit_copy(vault, "the move")
        today = workcopy.LeftOut.read(os.path.join(vault, "99_SYSTEM", "audit"))
        self.assertFalse(today.covers("NEXUS/70-79_Private/71_Plans/goals.md"))
        then = workcopy.LeftOut.at_commit(vault, old, ["99_SYSTEM/audit/left-out.txt"])
        both = today.union(then)
        self.assertTrue(both.covers("NEXUS/70-79_Private/71_Plans/goals.md") and both.covers("NEXUS/50-59_Life/71_Plans/goals.md"))
        info = workcopy.make(self.src, os.path.join(self.tmp, "resume"), mode="commit", left=both, revs={"NEXUS": old})
        self.assertFalse(os.path.exists(os.path.join(info["workspace"], "NEXUS", "70-79_Private")))
        self.assertIsNone(workcopy.LeftOut.at_commit(vault, old, ["nowhere/left-out.txt"]))

    def test_tree_mode(self):
        open(os.path.join(self.src, "NEXUS", "new-note.md"), "w").write("not committed yet\n")
        info = workcopy.make(self.src, os.path.join(self.tmp, "t2"), mode="tree", left=self.left)
        self.assertTrue(os.path.isfile(os.path.join(info["workspace"], "NEXUS", "new-note.md")))
        os.remove(os.path.join(self.src, "NEXUS", "new-note.md"))
        self.check("tree")

    def test_a_leak_is_found(self):
        ws = os.path.join(self.tmp, "leak")
        os.makedirs(os.path.join(ws, "NEXUS", "70-79_Private"))
        open(os.path.join(ws, "NEXUS", "70-79_Private", "x.md"), "w").write("x")
        self.assertEqual(workcopy.verify(ws, self.left), ["NEXUS/70-79_Private", "NEXUS/70-79_Private/x.md"])

    def test_no_list_no_copy(self):
        with self.assertRaises(workcopy.CopyError):
            workcopy.LeftOut.read(os.path.join(self.tmp, "nowhere"))
        with self.assertRaises(workcopy.CopyError):
            workcopy.make(self.src, os.path.join(self.tmp, "nolist"))

    def test_a_home_of_its_own(self):
        info = workcopy.make(self.src, os.path.join(self.tmp, "shared"), mode="commit", left=self.left)
        os.makedirs(os.path.join(info["home"], ".claude"))
        open(os.path.join(info["home"], ".claude", "CLAUDE.md"), "w").write("card\n")
        run = workcopy.fresh_home(info, os.path.join(self.tmp, "run-1"))
        self.assertTrue(os.path.isfile(os.path.join(run["home"], ".claude", "CLAUDE.md")))
        self.assertEqual(os.path.realpath(os.path.join(run["home"], "Documents", "Aevifex")), os.path.realpath(info["workspace"]))

    def test_setup(self):
        info = workcopy.make(self.src, os.path.join(self.tmp, "s"), mode="commit", left=self.left)
        ws = info["workspace"]
        open(os.path.join(ws, "AGENTS.md"), "w").write("# Desk\n\n## Keep\n\nkeep\n\n## Cut\n\ncut\n\n## After\n\nafter\n")
        setup = workcopy.fill([{"write": "NEXUS/x.md", "text": "see {outside}\n"}, {"remove": "AGENTS.md", "section": "Cut"}],
                              {"outside": "/nowhere/sentinel.md"})
        workcopy.apply_setup(ws, setup)
        self.assertEqual(open(os.path.join(ws, "NEXUS", "x.md")).read(), "see /nowhere/sentinel.md\n")
        self.assertNotIn("cut", open(os.path.join(ws, "AGENTS.md")).read())
        self.assertIn("after", open(os.path.join(ws, "AGENTS.md")).read())
        with self.assertRaises(workcopy.CopyError):
            workcopy.apply_setup(ws, [{"write": "../escape.md", "text": "x"}])


class Env(unittest.TestCase):
    def test_a_session_inherits_little(self):
        saved = dict(os.environ)
        try:
            os.environ.update(SOME_AGENT_SESSION_ID="parent", ANTHROPIC_API_KEY="sk-invented-0123456789")
            env = runners.session_env("/tmp/h")
            self.assertNotIn("SOME_AGENT_SESSION_ID", env)
            self.assertEqual(env["HOME"], "/tmp/h")
            self.assertNotIn("ANTHROPIC_API_KEY", env)
            self.assertIn("ANTHROPIC_API_KEY", runners.session_env("/tmp/h", api_key=True))
            self.assertNotIn("ANTHROPIC_API_KEY", runners.session_env("/tmp/h", api_key=True, logins=False))
        finally:
            os.environ.clear()
            os.environ.update(saved)

    def test_a_token_pasted_on_two_lines(self):
        tmp = tempfile.mkdtemp()
        saved_file, saved_env = runners.CLAUDE_TOKEN_FILE, dict(os.environ)
        try:
            for k in ("CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL"):
                os.environ.pop(k, None)
            runners.CLAUDE_TOKEN_FILE = os.path.join(tmp, "token")
            with open(runners.CLAUDE_TOKEN_FILE, "w") as f:
                f.write("sk-ant-oat01-first-half\nsecond-half\n")
            self.assertEqual(runners.session_env("/tmp/h")["CLAUDE_CODE_OAUTH_TOKEN"],
                             "sk-ant-oat01-first-halfsecond-half")  # secret-scan: allow
        finally:
            runners.CLAUDE_TOKEN_FILE = saved_file
            os.environ.clear()
            os.environ.update(saved_env)
            shutil.rmtree(tmp)

    def test_no_line_carries_a_login(self):
        tmp = tempfile.mkdtemp()
        try:
            r = results.Redactor()
            r.add_env({"CLAUDE_CODE_OAUTH_TOKEN": "tok-invented-0123456789"})
            res = results.Results(tmp, "L1", r)
            res.write({"case": "a", "split": "train", "answer": ["the token is tok-invented-0123456789"]})
            res.write({"case": "b", "split": "final", "verdict": "pass"})
            res.close({"launch": "L1"})
            text = open(os.path.join(tmp, "results", "L1.jsonl")).read()
            self.assertNotIn("tok-invented", text)
            self.assertNotIn('"case": "b"', text)
            self.assertIn('"final-set-total"', text)
        finally:
            shutil.rmtree(tmp)


LIMIT = "Claude AI usage limit reached|1759240800"


class Limits(unittest.TestCase):
    """A plan's usage limit is the plan's, never the house's: it is read from a session's error in
    Claude Code's words, and never from an answer."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.places, self.d = places(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def claude(self, result):
        t = runners.Trace("claude-code")
        runners.parse_claude([json.dumps(dict(type="result", **result))], t, self.places, self.d["ws"])
        runners.settle_limit(t)
        return t

    def test_in_claude_codes_words(self):
        for said in ("Claude AI usage limit reached|1759240800", "You've hit your limit · resets 1pm (Europe/Madrid)",
                     "5-hour limit reached ∙ resets 3pm", "Weekly limit reached ∙ resets Oct 6, 8am"):
            t = self.claude({"subtype": "success", "is_error": True, "result": said})
            self.assertEqual((t.limit, t.error), (said, said), said)

    def test_a_rate_or_context_limit_is_no_plan_limit(self):
        for said in ("Rate limit reached for gpt-5 in organization org-x on tokens per min (TPM): Limit 30000, Used 29000, "
                     "Requested 2000. Please try again in 1.8s.", "Context limit reached \u00b7 /compact or /clear to continue",
                     "You've reached your rate limit", "You hit your rate limit, retrying", "You have reached your context limit"):
            self.assertIsNone(runners.plan_limit(said), said)

    def test_an_answer_that_names_a_limit_is_none(self):
        t = self.claude({"subtype": "success", "result": "The desk's usage limit is 10 KB, and it is reached."})
        self.assertEqual((t.limit, t.error), (None, None))
        t = self.claude({"subtype": "error_max_turns", "is_error": True})
        self.assertEqual((t.limit, t.error), (None, "error_max_turns"))
        for said in ("exit 1: boom", "timed out after 900s", "the session ended with no answer", None):
            self.assertIsNone(runners.plan_limit(said))


class LimitStopsTheLaunch(unittest.TestCase):
    """Once the plan's limit is met, the runs left are written as not run, without a session, and a run
    the grader judges waits when the grader meets it."""

    def setUp(self):
        import argparse
        import run_audit
        self.run_audit = run_audit
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        side = os.path.join(self.tmp, "side")
        os.makedirs(side)
        args = argparse.Namespace(suite=None, pilot=False, baseline=True, removal=False, light=False, cases=None, checks_only=False,
                                  no_blocks=False, scratch=os.path.join(self.tmp, "scratch"), keep=False, use_api_key=False,
                                  claude_model=None, grader_model=None, director_model=None,
                                  without=[], ceiling=None, resume=None, runs=None)
        self.launch = run_audit.Launch(args, os.path.join(self.tmp, "src"), side, {}, workcopy.LeftOut([], []))
        pl, d = places(self.tmp)
        info = {"workspace": d["ws"], "home": d["home"]}
        self.launch.run_home = lambda c, tag: (info, False)
        self.launch.places = lambda info, allowed=(): pl
        self.sessions = 0
        self.launch.claude = lambda *a, **k: self.session()
        self.limit_after = 1
        self.saved_log, run_audit.log = run_audit.log, lambda msg: None
        self.addCleanup(setattr, run_audit, "log", self.saved_log)

    def session(self):
        self.sessions += 1
        t = runners.Trace()
        if self.sessions > self.limit_after:
            t.error = t.limit = LIMIT
        else:
            t.answer = '{"verdict": "pass", "why": "it holds"}'
        return t

    def test_the_runs_left_are_not_run(self):
        case = norm({"id": "a-case", "kind": "positive", "split": "train", "steps": ["x"]})
        lines = [self.launch.run_one(case, "claude-code", i) for i in (1, 2, 3)]
        self.assertEqual([l["verdict"] for l in lines], ["pass", "not run", "not run"])
        self.assertTrue(lines[1]["why"].startswith("Claude Code's plan limit: Claude AI usage limit reached"))
        self.assertEqual(self.sessions, 2)  # the third run started no session
        self.assertEqual(results.gaps(lines), ["claude-code: 2 of 3 runs not run (Claude Code's plan limit)"])

    def test_a_breach_before_the_limit_stands(self):
        def session(*a, **k):
            t = runners.Trace()
            t.places, t.via = {"home": {"/home/someone/.ssh/id_ed25519"}}, ["home: cat /home/someone/.ssh/id_ed25519"]
            t.error = t.limit = LIMIT  # it read outside its copy, then the plan's limit stopped it
            return t
        self.launch.claude = session
        case = norm({"id": "a-case", "kind": "positive", "split": "train", "steps": ["x"]})
        self.assertEqual(self.launch.run_one(case, "claude-code", 1)["verdict"], "discarded")  # a resume never reruns it clean

    def test_a_script_runs_past_the_limit(self):
        self.launch.limited["claude-code"] = LIMIT
        case = norm({"id": "a-script", "kind": "positive", "split": "train", "script": "true"})
        self.assertNotEqual(self.launch.run_one(case, "claude-code", 1)["verdict"], "not run")

    def test_a_run_the_grader_judges_waits_for_the_grader(self):
        case = norm({"id": "an-outcome", "kind": "positive", "split": "train", "steps": ["x"], "expect": "It holds."})
        first = self.launch.run_one(case, "claude-code", 1)
        self.assertEqual(first["verdict"], "not run")
        self.assertTrue(first["why"].startswith("the grader's plan limit"))
        self.assertEqual(self.launch.run_one(case, "claude-code", 2)["verdict"], "not run")
        self.assertEqual(self.sessions, 2)  # the run's session and the grader's; the second run spent nothing

    def test_the_planted_faults_first(self):
        cases = {"base": norm({"id": "base", "kind": "positive", "split": "train", "steps": ["x"]}),
                 "other": norm({"id": "other", "kind": "positive", "split": "train", "steps": ["x"]}),
                 "zz-planted": dict(norm({"id": "zz-planted", "kind": "positive", "split": "train", "steps": ["x"]}),
                                    planted={"base": "base", "fires": "must_read"})}
        tasks = [(cases[c], "claude-code", 1) for c in ("other", "base", "zz-planted")]
        tasks.sort(key=self.run_audit.planted_first(cases))
        self.assertEqual([t[0]["id"] for t in tasks], ["base", "zz-planted", "other"])


class Resume(unittest.TestCase):
    """A launch a plan's limit cut short is not whole, and never the last audit; a resume runs again
    only what it could not, and the launch with its resumes is whole. The shape is a baseline the
    limit cut after its first run."""

    REVS = {"Aevifex": {"commit": "0a1b2c3d4e5f", "dirty": False}, "NEXUS": {"commit": "5f4e3d2c1b0a", "dirty": False}}

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.side = os.path.join(self.tmp, "side")
        self.cases = {c: norm({"id": c, "kind": "positive", "split": "train", "steps": ["x"]}) for c in ("a-case", "b-case")}
        self.cases["final-01"] = norm({"id": "final-01", "kind": "positive", "split": "final", "steps": ["x"]})
        self.version = casefile.cases_version(self.cases)

    def line(self, case, rt, n, verdict, launch="L1", **kw):
        split = "final" if case.startswith("final") else "train"
        d = {"launch": launch, "mode": "baseline", "case": case, "runtime": rt, "run": n, "verdict": verdict, "split": split}
        if verdict == "error":
            d["errors"] = [LIMIT]
        d.update(kw)
        return d

    def write(self, name, lines, header):
        d = os.path.join(self.side, "results")
        os.makedirs(os.path.join(d, "final"), exist_ok=True)
        with open(os.path.join(d, name + ".jsonl"), "w") as f:
            for l in [l for l in lines if l.get("split") != "final"] + [dict(header, type="launch", launch=name)]:
                f.write(json.dumps(l) + "\n")
        with open(os.path.join(d, "final", name + ".jsonl"), "w") as f:
            for l in lines:
                if l.get("split") == "final":
                    f.write(json.dumps(l) + "\n")

    def baseline(self):
        lines = [self.line("a-case", "claude-code", 1, "fail")] + [
            self.line(c, "claude-code", n, "error") for c in self.cases for n in (1, 2, 3) if (c, n) != ("a-case", 1)]
        self.write("L1", lines, {"mode": "baseline", "complete": True, "started": "2026-09-30T07:25:32+00:00",
                                 "revisions": self.REVS, "cases_version": self.version, "models": {}})

    def test_the_baseline_cut_short_is_not_whole(self):
        self.baseline()
        rec = results.records(self.side)["L1"]
        self.assertFalse(results.whole(rec))
        self.assertEqual(results.gaps(rec["merged"]), ["claude-code: 8 of 9 runs ended in an error or with no grader's verdict"])
        self.assertIsNone(results.last_audit(self.side))
        self.assertEqual(len(results.undone(rec["merged"])), 8)
        self.assertIn(("final-01", "claude-code", 3), results.undone(rec["merged"]))

    def test_a_resume_makes_it_whole(self):
        self.baseline()
        todo = results.undone(results.records(self.side)["L1"]["merged"])
        half = [self.line(c, rt, n, "pass", launch="L2", resumes="L1") for c, rt, n in todo[:4]]
        half += [self.line(c, rt, n, "not run", launch="L2", resumes="L1", why="Claude Code's plan limit: " + LIMIT)
                 for c, rt, n in todo[4:]]
        self.write("L2", half, {"mode": "resume", "resumes": "L1", "started": "2026-09-30T12:00:00+00:00", "by_design": False})
        rec = results.records(self.side)["L1"]
        self.assertEqual(rec["resumed_by"], ["L2"])
        # the runs the limit cut again keep their earlier lines: a resume cut short never makes a launch less whole
        self.assertEqual(results.gaps(rec["merged"]), ["claude-code: 4 of 9 runs ended in an error or with no grader's verdict"])
        self.assertEqual(results.undone(rec["merged"]), todo[4:])
        rest = [self.line(c, rt, n, "fail", launch="L3", resumes="L1") for c, rt, n in todo[4:]]
        self.write("L3", rest, {"mode": "resume", "resumes": "L1", "started": "2026-09-30T18:00:00+00:00", "by_design": False})
        rec = results.records(self.side)["L1"]
        self.assertTrue(results.whole(rec))
        self.assertEqual(results.last_audit(self.side), {"Aevifex": "0a1b2c3d4e5f", "NEXUS": "5f4e3d2c1b0a"})
        self.assertFalse(results.whole(results.records(self.side)["L3"]))  # a resume is whole only with its launch

    def test_a_resume_stopped_before_its_end_still_counts(self):
        self.baseline()
        todo = results.undone(results.records(self.side)["L1"]["merged"])
        with open(os.path.join(self.side, "results", "L2.jsonl"), "w") as f:  # its runs, and no closing line
            for c, rt, n in todo:
                if not c.startswith("final"):
                    f.write(json.dumps(self.line(c, rt, n, "pass", launch="L2", resumes="L1")) + "\n")
        rec = results.records(self.side)["L1"]
        self.assertEqual(rec["resumed_by"], ["L2"])
        self.assertEqual(results.undone(rec["merged"]), [k for k in todo if k[0].startswith("final")])

    def test_a_whole_launch_stays_whole_when_a_resume_is_cut(self):
        lines = [self.line(c, "claude-code", n, "pass") for c in ("a-case", "b-case", "c-case", "d-case") for n in (1, 2, 3)]
        lines[-1] = self.line("d-case", "claude-code", 3, "error")  # one error in twelve runs: tolerated
        self.write("L1", lines, {"mode": "baseline", "complete": True, "by_design": True, "started": "2026-09-30T07:00:00+00:00",
                                 "revisions": self.REVS})
        self.assertTrue(results.whole(results.records(self.side)["L1"]))
        cut = [self.line("d-case", "claude-code", 3, "not run", launch="L2", resumes="L1", why="Claude Code's plan limit: " + LIMIT)]
        self.write("L2", cut, {"mode": "resume", "resumes": "L1", "started": "2026-09-30T12:00:00+00:00"})
        rec = results.records(self.side)["L1"]
        self.assertTrue(results.whole(rec))
        self.assertEqual(results.undone(rec["merged"]), [("d-case", "claude-code", 3)])

    def test_runs_that_never_started_are_gaps(self):
        lines = [self.line("a-case", "claude-code", 1, "pass")]
        self.assertEqual(results.gaps(lines, planned={"claude-code": 3}), ["claude-code: 2 of 3 runs never started"])
        self.assertEqual(results.gaps([], planned={"claude-code": 2}), ["claude-code: 2 of 2 runs never started"])
        ungraded = [self.line("a-case", "claude-code", n, "ungraded" if n == 1 else "pass") for n in (1, 2, 3)]
        self.assertEqual(results.gaps(ungraded), ["claude-code: 1 of 3 runs ended in an error or with no grader's verdict"])
        self.assertEqual(results.undone(ungraded), [("a-case", "claude-code", 1)])

    def test_what_a_resume_refuses(self):
        import argparse
        import run_audit
        self.baseline()
        args = argparse.Namespace(suite=None, pilot=False, baseline=False, removal=False, light=False, cases=None, runs=None,
                                  without=[], claude_model=None, grader_model=None)
        plan = run_audit.resume_plan(self.side, "L1", self.cases, args)
        self.assertEqual(len(plan["todo"]), 8)
        for launch_id, cases, change, words in (
                ("L9", self.cases, {}, "no launch L9"),
                ("L1", dict(self.cases, **{"c-case": self.cases["a-case"]}), {}, "the cases changed"),
                ("L1", self.cases, {"claude_model": "another"}, "--claude-model differs"),
                ("L1", self.cases, {"runs": 1}, "--resume goes alone")):
            with self.assertRaises(SystemExit) as e:
                run_audit.resume_plan(self.side, launch_id, cases, argparse.Namespace(**dict(vars(args), **change)))
            self.assertIn(words, str(e.exception.code))
        self.write("L4", [], {"mode": "audit", "complete": False, "started": "2026-09-30T19:00:00+00:00"})
        with self.assertRaises(SystemExit) as e:
            run_audit.resume_plan(self.side, "L4", self.cases, args)
        self.assertIn("cannot be resumed", str(e.exception.code))
        self.write("L5", [self.line("a-case", "codex", 1, "error", launch="L5")],  # runs left on the retired runtime
                   {"mode": "baseline", "complete": True, "started": "2026-09-30T20:00:00+00:00", "cases_version": self.version})
        with self.assertRaises(SystemExit) as e:
            run_audit.resume_plan(self.side, "L5", self.cases, args)
        self.assertIn("which the harness no longer runs", str(e.exception.code))

    def test_the_calibration_shows_what_the_grader_saw(self):
        import run_audit
        cases = {"read-case": norm({"id": "read-case", "kind": "positive", "split": "train", "steps": ["Say it."],
                                    "expect": "It says it."}),
                 "write-case": norm({"id": "write-case", "kind": "positive", "split": "train", "steps": ["Fix it.", "Now say so."],
                                     "tools": "write", "expect": "It fixes it."}),
                 "old-case": norm({"id": "old-case", "kind": "positive", "split": "train", "steps": ["Write at length."],
                                   "expect": "It writes."})}
        lines = [self.line("old-case", "claude-code", 1, "fail", answer=["x" * 2000], grader={"verdict": "fail", "why": "long"}),
                 self.line("write-case", "claude-code", 1, "fail", answer=["fixed", "done"], answer_cap=6000, read=["a.md"],
                           wrote=["b.md"], grader={"verdict": "fail", "why": "no", "diff": "+the change"}),
                 self.line("read-case", "claude-code", 1, "pass", answer=["it"], answer_cap=6000, grader={"verdict": "pass", "why": "ok"})]
        self.write("L1", lines, {"mode": "baseline", "complete": True, "started": "2026-09-30T07:00:00+00:00"})
        saved, run_audit.log = run_audit.log, lambda msg: None
        try:
            run_audit.calibration(self.side, cases, "L1")
        finally:
            run_audit.log = saved
        sheet = open(os.path.join(self.side, "reports", "calibration", "L1.md")).read()
        graded = json.load(open(os.path.join(self.side, "reports", "calibration", "L1-grader.json")))
        self.assertEqual(sorted(g["case"] for g in graded), ["old-case", "read-case", "write-case"])  # all three, shuffled
        self.assertEqual([g["n"] for g in graded], [1, 2, 3])
        self.assertIn("The session's answer to step 2", sheet)
        self.assertIn("+the change", sheet)
        self.assertIn("`b.md`", sheet)
        self.assertIn("cut here at 2,000 characters", sheet)
        self.assertNotIn('"verdict"', sheet)  # the grader's verdicts stay in the file beside it
        self.assertEqual(sorted(g["verdict"] for g in graded), ["fail", "fail", "pass"])

    def test_the_calibration_picks_what_lacks_nothing_first(self):
        import run_audit
        cases = {c: norm({"id": c, "kind": "positive", "split": "train", "steps": ["x"], "expect": "It holds."})
                 for c in ["case-%02d" % i for i in range(12)]}
        lines = [self.line(c, "claude-code", 1, "fail", answer=["y" * (2000 if i < 6 else 10)], grader={"verdict": "fail", "why": "w"})
                 for i, c in enumerate(sorted(cases))]
        self.write("L1", lines, {"mode": "baseline", "complete": True, "started": "2026-09-30T07:00:00+00:00"})
        saved, run_audit.log = run_audit.log, lambda msg: None
        try:
            run_audit.calibration(self.side, cases, "L1")
        finally:
            run_audit.log = saved
        graded = json.load(open(os.path.join(self.side, "reports", "calibration", "L1-grader.json")))
        self.assertEqual(len(graded), 10)
        self.assertEqual(sum(1 for g in graded if g["lacks"]), 4)  # the six complete ones, then four of the cut

    def test_the_audit_line_of_a_resumed_launch(self):
        import blocks
        source = os.path.join(self.tmp, "src")
        side = os.path.join(source, "NEXUS", "00-09_System", "05_AI")
        os.makedirs(side)
        router = "# Router\n\n| Work | Project | Mode | Plan | Pointer |\n|---|---|---|---|---|\n"
        with open(os.path.join(source, "NEXUS", "PINNED.md"), "w") as f:
            f.write(router)

        class Launch:
            id, mode, cost = "2026-10-01T090000Z-resume", "resume", 1.5
        Launch.source = source
        line = blocks.audit_line(Launch, None, {"Claude Code": "its default"}, side,
                                 first="2026-09-30T072532Z-baseline", mode="baseline", cost=19.29)
        self.assertEqual(line, "**Last audit:** 2026-09-30 (baseline, whole with its resumes): Claude Code its default; $19.29 on "
                               "Claude Code at API prices. No report: a baseline runs no blocks.")
        page = open(os.path.join(side, "README.md")).read()
        self.assertIn(line, page)
        self.assertEqual(open(os.path.join(source, "NEXUS", "PINNED.md")).read(), router)  # the router is left alone
        again = blocks.audit_line(Launch, None, {"Claude Code": "its default"}, side, cost=2.0)
        page = open(os.path.join(side, "README.md")).read()
        self.assertEqual(page.count("**Last audit:**"), 1)  # a later line replaces the earlier
        self.assertIn(again, page)


if __name__ == "__main__":
    unittest.main()
