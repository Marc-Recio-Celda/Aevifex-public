#!/usr/bin/env bash
# A plan's page files (`tools/plan_page.py`), over invented plans in a temporary folder: the fold in the order of
# `n` and not of the files, every op; a last line without its newline counted if it parses; a line out of shape
# skipped and named; `get`, `query` and `export` as the artifact's tools give a document; a session's write all or
# none, under the plan's lock, with every refusal of «Who writes what»; a call cut after its journal whole to every
# reader; `unread`, `import` and `check`. Each case carries the design's claim letter in its name
# (`interface-p13/architecture.md`, «The claims the tests plant», its corrections and its nine points).
#
#   bash tools/tests/test_plan_page.sh [<letters or names, comma-separated, to run only those>]
#
# `PLAN_PAGE_TOOL` names another copy of the tool, so that a planted fault is tried on a copy and never on the
# tool itself. Exit 0 every case behaved · 1 a case did not · 2 could not run.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
T="${PLAN_PAGE_TOOL:-$ROOT/tools/plan_page.py}"
[ -f "$T" ] || { echo "could not run: no tools/plan_page.py"; exit 2; }
command -v python3 > /dev/null || { echo "could not run: no python3"; exit 2; }
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
python3 - "$T" "$TMP" "${1:-}" <<'PY'
import importlib.util, json, os, subprocess, sys, time
from pathlib import Path

T, TMP, ONLY = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
spec = importlib.util.spec_from_file_location("plan_page_under_test", T)
pp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pp)
CASES = []


def case(name):
    def deco(f):
        CASES.append((name, f))
        return f
    return deco


def run(*args, env=None):
    e = dict(os.environ)
    e.update(env or {})
    r = subprocess.run([sys.executable, T, *map(str, args)], capture_output=True, text=True, env=e)
    return r.returncode, r.stdout, r.stderr


def js(out):
    return json.loads(out)


_n = [0]


def folder(name=None):
    _n[0] += 1
    f = TMP / (name or f"plan{_n[0]}")
    f.mkdir()
    return f


def steps(*ids):
    return [{"id": i, "name": f"paso {i}", "state": "open", "plain": "", "changedAt": "2026-12-01T10:00:00Z"}
            for i in ids]


def make(plan="huerto", step_ids=("1.1", "2.1", "3"), extra=None):
    f = folder()
    data = {"v": 1, "title": "Un plan inventado", "steps": steps(*step_ids), "run": "idle"}
    data.update(extra or {})
    src = f / "from.json"
    src.write_text(json.dumps({"id": plan, "data": data}))
    code, out, err = run("init", f, "--from", src)
    assert code == 0, f"init: exit {code}: {err}"
    return f


def raw(f, name, recs, last_newline=True):
    """Lines written by hand, as a crash or an old writer could leave them."""
    page = f / "page"
    body = "\n".join(r if isinstance(r, str) else json.dumps(r) for r in recs)
    if last_newline and recs:
        body += "\n"
    with open(page / name, "a", encoding="utf-8") as fh:
        fh.write(body)


def L(n, op, path, data=None, by=None, at=None):
    rec = {"n": n, "at": at or f"2026-12-10T10:00:{n:02d}Z", "op": op, "path": path,
           "by": by or ("page" if op in ("answer", "undo", "note") else "session")}
    if data is not None:
        rec["data"] = data
    return rec


def ops(f, *o):
    p = f / f"ops{time.monotonic_ns()}.json"
    p.write_text(json.dumps(list(o)))
    return run("write", f, "--ops", p)


def get(f, path):
    code, out, err = run("get", f, path)
    return code, (js(out) if code == 0 else None)


def files(f):
    page = f / "page"
    return {p.name: p.read_bytes() for p in sorted(page.iterdir())}


ASK = {"v": 1, "plan": "huerto", "step": "2.1", "kind": "do", "sub": "probar", "title": "Prueba que riega",
       "state": "open", "askedAt": "2026-12-10T09:00:00Z"}


# ---------- B1.1: the form and the fold ----------

@case("C-fold · the lines in the order of n, not of the files")
def _():
    f = make()
    raw(f, "asks.jsonl", [L(2, "set", "asks/huerto-a01", ASK), L(4, "update", "asks/huerto-a01", {"title": "Prueba que riega bien"})])
    raw(f, "answers.jsonl", [L(3, "answer", "asks/huerto-a01", {"verdict": "ko", "word": "Falla", "note": "no riega"})])
    code, d = get(f, "asks/huerto-a01")
    assert code == 0, f"get: exit {code}"
    assert d["version"] == 4, f"version {d['version']}, not 4: the fold went by the files"
    assert d["updatedAt"] == "2026-12-10T10:00:04Z", d["updatedAt"]
    assert d["data"]["state"] == "answered" and d["data"]["title"] == "Prueba que riega bien", d["data"]
    raw(f, "answers.jsonl", [L(5, "undo", "asks/huerto-a01")])
    raw(f, "asks.jsonl", [L(6, "update", "asks/huerto-a01", {"title": "otra vez"})])
    code, d = get(f, "asks/huerto-a01")
    assert d["data"]["state"] == "open" and d["data"]["answer"] is None and d["version"] == 6, d


@case("C-fold · every op: set, update merging an object and replacing an array, answer, undo, note")
def _():
    f = make()
    raw(f, "asks.jsonl", [L(2, "set", "asks/huerto-a01", dict(ASK, evidence={"title": "x", "checks": [1, 2]}, how=["a", "b"])),
                          L(3, "update", "asks/huerto-a01", {"evidence": {"title": "y"}, "how": ["c"]})])
    raw(f, "changes.jsonl", [L(4, "set", "changes/huerto-c-20261210-1000", {"v": 1, "plan": "huerto", "step": "1.1", "title": "Un cambio"})])
    raw(f, "answers.jsonl", [L(5, "answer", "asks/huerto-a01", {"verdict": "opt", "word": "La segunda", "note": None}),
                             L(6, "note", "notes/abcdefghij0123456789", {"step": "2.1", "text": "una nota", "ask": "huerto-a01"})])
    _c, d = get(f, "asks/huerto-a01")
    assert d["data"]["evidence"] == {"title": "y", "checks": [1, 2]}, d["data"]["evidence"]
    assert d["data"]["how"] == ["c"], d["data"]["how"]
    assert d["data"]["answer"] == {"verdict": "opt", "word": "La segunda", "note": None, "at": "2026-12-10T10:00:05Z"}, d["data"]["answer"]
    _c, n = get(f, "notes/abcdefghij0123456789")
    assert n["data"] == {"v": 1, "plan": "huerto", "step": "2.1", "text": "una nota", "at": "2026-12-10T10:00:06Z", "ask": "huerto-a01"}, n
    assert n["version"] == 6 and n["updatedAt"] == "2026-12-10T10:00:06Z", n
    _c, c = get(f, "changes/huerto-c-20261210-1000")
    assert c["version"] == 4, c


@case("C7 · a last line cut short is read as absent and does not stop the rest")
def _():
    f = make()
    raw(f, "asks.jsonl", [L(2, "set", "asks/huerto-a01", ASK), '{"n": 3, "at": "2026-12-10T10:0'], last_newline=False)
    code, d = get(f, "asks/huerto-a01")
    assert code == 0 and d["version"] == 2, (code, d)
    code, out, err = run("export", f)
    assert code == 0 and "asks/huerto-a01" in js(out), (code, err)


@case("C12 · nine points' 1: a last line that parses, without its newline, is counted")
def _():
    f = make()
    raw(f, "asks.jsonl", [L(2, "set", "asks/huerto-a01", ASK)], last_newline=False)
    code, d = get(f, "asks/huerto-a01")
    assert code == 0 and d["version"] == 2, (code, d)


@case("C-fold · a line out of shape is skipped and named; the rest is served")
def _():
    f = make()
    raw(f, "asks.jsonl", ["{esto no es json", L(3, "set", "asks/huerto-a01", ASK), json.dumps({"n": 4, "op": "set"})])
    code, out, err = run("get", f, "asks/huerto-a01")
    assert code == 0 and js(out)["version"] == 3, (code, out)
    assert "asks.jsonl, line 1: out of shape" in err and "line 3: out of shape" in err, err
    docs, faults = pp.fold(f)
    assert any("line 1" in x for x in faults) and "asks/huerto-a01" in docs, faults


@case("C-fold · a second set, and a write on a document that does not exist, are skipped and named")
def _():
    f = make()
    raw(f, "asks.jsonl", [L(2, "set", "asks/huerto-a01", ASK), L(3, "set", "asks/huerto-a01", dict(ASK, title="otro")),
                          L(4, "update", "asks/huerto-a09", {"title": "nadie"})])
    docs, faults = pp.fold(f)
    assert docs["asks/huerto-a01"]["data"]["title"] == "Prueba que riega", docs["asks/huerto-a01"]
    assert "asks/huerto-a09" not in docs
    assert any("second set" in x for x in faults) and any("does not exist" in x for x in faults), faults


@case("C-get · get and query print a document as the artifact's tools give it")
def _():
    f = make()
    raw(f, "asks.jsonl", [L(2, "set", "asks/huerto-a01", ASK), L(3, "set", "asks/huerto-a02", dict(ASK, step="3", state="withdrawn"))])
    code, d = get(f, "plans/huerto")
    assert code == 0 and set(d) == {"data", "version", "updatedAt"} and d["version"] == 1, d
    code, out, _e = run("query", f, "asks", "--where", "state=open")
    q = js(out)
    assert code == 0 and list(q) == ["asks/huerto-a01"], q
    assert set(q["asks/huerto-a01"]) == {"data", "version", "updatedAt"}, q
    code, out, _e = run("query", f, "asks", "--where", "step=3", "--where", "state=withdrawn")
    assert list(js(out)) == ["asks/huerto-a02"], out
    code, out, _e = run("query", f, "asks", "--where", "step=2.1")
    assert list(js(out)) == ["asks/huerto-a01"], "a step's id is a string: 2.1 is not the number"
    code, out, _e = run("export", f)
    assert sorted(js(out)) == ["asks/huerto-a01", "asks/huerto-a02", "plans/huerto"], out


@case("C-exit · 0 done, 1 refused or not found, 2 could not run")
def _():
    f = make()
    assert run("get", f, "asks/huerto-a77")[0] == 1
    assert run("get", TMP / "nowhere", "plans/x")[0] == 2
    assert run("query", f)[0] == 2
    assert run("nosuch")[0] == 2


# ---------- B1.2: a session's write ----------

def ask_set(i, **kw):
    return {"op": "set", "path": f"asks/huerto-a{i:02d}", "data": dict(ASK, **kw)}


def version(f, path):
    return get(f, path)[1]["version"]


def unchanged(f, before, label):
    assert files(f) == before, f"{label}: a file changed"


@case("C1 · after any write, each record's old bytes are the beginning of the new file")
def _():
    f = make()
    assert ops(f, ask_set(1))[0] == 0
    seen = files(f)
    raw(f, "changes.jsonl", [L(3, "set", "changes/huerto-c-20261210-1000", {"v": 1, "title": "x"})], last_newline=False)
    seen = files(f)
    for o in ([ask_set(2)], [ask_set(3), {"op": "update", "path": "plans/huerto", "ifVersion": 1, "data": {"run": "working"}}],
              [{"op": "set", "path": "changes/huerto-c-20261210-1001", "data": {"v": 1, "title": "y"}}]):
        assert ops(f, *o)[0] == 0, o
        now = files(f)
        for name in ("asks.jsonl", "changes.jsonl", "answers.jsonl"):
            if name in seen:
                assert now[name].startswith(seen[name]), f"{name}: its old bytes are not its start"
        seen = now


@case("C2 · an op without the version read, or with an old one, is refused and no file changes")
def _():
    f = make()
    assert ops(f, ask_set(1))[0] == 0
    assert ops(f, {"op": "update", "path": "asks/huerto-a01", "ifVersion": 2, "data": {"title": "uno"}})[0] == 0
    before = files(f)
    code, out, _e = ops(f, {"op": "update", "path": "asks/huerto-a01", "ifVersion": 2, "data": {"title": "dos"}})
    assert code == 1 and js(out)["written"] is False and js(out)["current"]["version"] == 3, (code, out)
    unchanged(f, before, "an old version")
    code, out, _e = ops(f, {"op": "update", "path": "asks/huerto-a01", "data": {"title": "dos"}})
    assert code == 1, "an op without the version read was taken"
    unchanged(f, before, "no version")
    code, out, _e = ops(f, {"op": "update", "path": "plans/huerto", "ifVersion": 0, "data": {"run": "idle"}})
    assert code == 1, "the plan's old version was taken"
    unchanged(f, before, "the plan's old version")


@case("C3 · a call whose last op is refused writes none of its ops")
def _():
    f = make()
    assert ops(f, ask_set(1))[0] == 0
    before = files(f)
    code, out, _e = ops(f, ask_set(2), {"op": "set", "path": "changes/huerto-c-20261210-1000", "data": {"v": 1}},
                        {"op": "update", "path": "plans/huerto", "ifVersion": 1, "data": {"run": "working"}},
                        {"op": "update", "path": "asks/huerto-a01", "ifVersion": 1, "data": {"title": "viejo"}})
    assert code == 1, (code, out)
    unchanged(f, before, "a call refused at its last op")
    assert get(f, "asks/huerto-a02")[0] == 1


def refused(f, label, *o):
    before = files(f)
    code, out, _e = ops(f, *o)
    assert code == 1 and js(out)["written"] is False, f"{label}: exit {code}"
    unchanged(f, before, label)
    return js(out)


def answered_ask(f, i=1):
    assert ops(f, ask_set(i))[0] == 0
    pp.press(f, {"plan": "huerto", "op": "answer", "ask": f"huerto-a{i:02d}", "verdict": "ok", "word": "Funciona"})
    return version(f, f"asks/huerto-a{i:02d}")


@case("C4 · refused: an op without the version read")
def _():
    f = make(); ops(f, ask_set(1))
    refused(f, "no ifVersion", {"op": "update", "path": "asks/huerto-a01", "data": {"title": "t"}})


@case("C4 · refused: an op with an old version")
def _():
    f = make(); ops(f, ask_set(1)); ops(f, {"op": "update", "path": "asks/huerto-a01", "ifVersion": 2, "data": {"title": "t"}})
    refused(f, "old ifVersion", {"op": "update", "path": "asks/huerto-a01", "ifVersion": 2, "data": {"title": "u"}})


@case("C4 · refused: a set on an id already used, a withdrawn ask's included")
def _():
    f = make(); ops(f, ask_set(1))
    refused(f, "set over an open ask", ask_set(1))
    ops(f, {"op": "update", "path": "asks/huerto-a01", "ifVersion": 2, "data": {"state": "withdrawn", "withdrawn": {"why": "ya no", "at": "2026-12-10T10:00:00Z"}}})
    refused(f, "set over a withdrawn ask", ask_set(1))
    refused(f, "set over the plan", {"op": "set", "path": "plans/huerto", "data": {"v": 1}})


@case("C4 · refused: an id that is not the plan's")
def _():
    f = make()
    refused(f, "another plan's ask", {"op": "set", "path": "asks/molino-a01", "data": dict(ASK, plan="molino")})
    refused(f, "another plan's document", {"op": "update", "path": "plans/molino", "ifVersion": 1, "data": {}})
    refused(f, "another plan's change", {"op": "set", "path": "changes/molino-c-20261210-1000", "data": {"v": 1}})


@case("C4 · refused: an id not in the contract's form")
def _():
    f = make()
    refused(f, "an ask's number of one digit", {"op": "set", "path": "asks/huerto-a1", "data": ASK})
    refused(f, "an ask's letter", {"op": "set", "path": "asks/huerto-x01", "data": ASK})
    refused(f, "a change's minute", {"op": "set", "path": "changes/huerto-c-20261210-10", "data": {"v": 1}})
    refused(f, "a change's third in a minute", {"op": "set", "path": "changes/huerto-c-20261210-1000c", "data": {"v": 1}})
    assert ops(f, {"op": "set", "path": "changes/huerto-c-20261210-1000b", "data": {"v": 1}})[0] == 0
    assert ops(f, {"op": "set", "path": "asks/huerto-h01", "data": dict(ASK, state="read", receipt={"text": "r", "at": "2026-12-10T10:00:00Z"})})[0] == 0


@case("C4 · refused: on an open ask, state set to answered")
def _():
    f = make(); ops(f, ask_set(1))
    refused(f, "answered by a session", {"op": "update", "path": "asks/huerto-a01", "ifVersion": 2, "data": {"state": "answered"}})
    refused(f, "born answered", ask_set(2, state="answered"))


@case("C4 · refused: on an open ask, an answer without its receipt")
def _():
    f = make(); ops(f, ask_set(1))
    ans = {"verdict": "ok", "word": "Funciona", "note": "en el hilo", "at": "2026-12-10T10:00:00Z"}
    refused(f, "an answer alone", {"op": "update", "path": "asks/huerto-a01", "ifVersion": 2, "data": {"answer": ans}})
    assert ops(f, {"op": "update", "path": "asks/huerto-a01", "ifVersion": 2,
                   "data": {"answer": ans, "state": "read", "receipt": {"text": "dicho en el hilo", "at": "2026-12-10T10:00:00Z"}}})[0] == 0
    refused(f, "a set with an answer alone", ask_set(2, answer=ans))


@case("C4 · refused: on an answered ask, anything but state read with its receipt")
def _():
    f = make(); v = answered_ask(f)
    refused(f, "its words changed", {"op": "update", "path": "asks/huerto-a01", "ifVersion": v, "data": {"title": "otro"}})
    refused(f, "read without a receipt", {"op": "update", "path": "asks/huerto-a01", "ifVersion": v, "data": {"state": "read"}})
    refused(f, "a receipt and more", {"op": "update", "path": "asks/huerto-a01", "ifVersion": v,
                                      "data": {"state": "read", "receipt": {"text": "r", "at": "2026-12-10T10:00:00Z"}, "title": "x"}})
    assert ops(f, {"op": "update", "path": "asks/huerto-a01", "ifVersion": v,
                   "data": {"state": "read", "receipt": {"text": "lo leo", "at": "2026-12-10T10:00:00Z"}}})[0] == 0


@case("C4 · refused: on an ask read or withdrawn, anything")
def _():
    f = make(); v = answered_ask(f)
    ops(f, {"op": "update", "path": "asks/huerto-a01", "ifVersion": v, "data": {"state": "read", "receipt": {"text": "r", "at": "2026-12-10T10:00:00Z"}}})
    v = version(f, "asks/huerto-a01")
    refused(f, "on a read ask", {"op": "update", "path": "asks/huerto-a01", "ifVersion": v, "data": {"receipt": {"text": "otra", "at": "2026-12-10T10:00:00Z"}}})
    ops(f, ask_set(2)); v = version(f, "asks/huerto-a02")
    ops(f, {"op": "update", "path": "asks/huerto-a02", "ifVersion": v, "data": {"state": "withdrawn", "withdrawn": {"why": "w", "at": "2026-12-10T10:00:00Z"}}})
    v = version(f, "asks/huerto-a02")
    refused(f, "on a withdrawn ask", {"op": "update", "path": "asks/huerto-a02", "ifVersion": v, "data": {"state": "open"}})


@case("C4 · refused: on a note, anything but its receipt, once")
def _():
    f = make()
    pp.press(f, {"plan": "huerto", "op": "note", "id": "n" * 20, "step": "2.1", "text": "una nota"})
    v = version(f, "notes/" + "n" * 20)
    refused(f, "a note's text", {"op": "update", "path": "notes/" + "n" * 20, "ifVersion": v, "data": {"text": "otra"}})
    refused(f, "a note made by a session", {"op": "set", "path": "notes/" + "m" * 20, "data": {"v": 1, "text": "x"}})
    assert ops(f, {"op": "update", "path": "notes/" + "n" * 20, "ifVersion": v, "data": {"receipt": {"text": "leída", "at": "2026-12-10T10:00:00Z"}}})[0] == 0
    v = version(f, "notes/" + "n" * 20)
    refused(f, "a second receipt", {"op": "update", "path": "notes/" + "n" * 20, "ifVersion": v, "data": {"receipt": {"text": "otra", "at": "2026-12-10T10:00:00Z"}}})


@case("C4 · refused: his marks, his answers' file, and any deletion")
def _():
    f = make(); ops(f, ask_set(1))
    refused(f, "a review", {"op": "set", "path": "reviews/huerto~2.1", "data": {"v": 1}})
    refused(f, "meta/seen", {"op": "set", "path": "meta/seen", "data": {"at": "2026-12-10T10:00:00Z"}})
    refused(f, "a deletion", {"op": "delete", "path": "asks/huerto-a01", "ifVersion": 2})
    refused(f, "a press by a session", {"op": "answer", "path": "asks/huerto-a01", "data": {"verdict": "ok"}})
    assert not (f / "page" / "answers.jsonl").exists(), "a session wrote his answers' file"


@case("C5 · an id is never used twice, and no n is given twice")
def _():
    f = make()
    for i in range(1, 6):
        assert ops(f, ask_set(i), {"op": "set", "path": f"changes/huerto-c-20261210-100{i}", "data": {"v": 1}})[0] == 0
    refused(f, "an id again", ask_set(3))
    ns = [json.loads(x)["n"] for name in ("asks.jsonl", "changes.jsonl") for x in (f / "page" / name).read_text().splitlines()]
    ns.append(json.loads((f / "page" / "plan.json").read_text())["n"])
    assert len(ns) == len(set(ns)) == 11, sorted(ns)


@case("C6 · two writers at once: four hundred lines, n rising by one, none torn")
def _():
    f = make()
    prog = ("import importlib.util, sys\n"
            "s = importlib.util.spec_from_file_location('pp', sys.argv[1]); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)\n"
            "base = int(sys.argv[3])\n"
            "for i in range(200):\n"
            "    m.write(sys.argv[2], [{'op': 'set', 'path': 'asks/huerto-a%03d' % (base + i), 'data': {'v': 1, 'state': 'open', 'title': 'x' * 300}}])\n")
    ps = [subprocess.Popen([sys.executable, "-c", prog, T, str(f), str(b)]) for b in (100, 300)]
    codes = [p.wait() for p in ps]
    assert codes == [0, 0], f"the writers' exits: {codes}"
    lines = (f / "page" / "asks.jsonl").read_text().split("\n")
    assert lines[-1] == "", "the file does not end with its newline"
    recs = [json.loads(x) for x in lines[:-1]]
    assert len(recs) == 400, f"{len(recs)} lines, not 400"
    assert [r["n"] for r in recs] == list(range(2, 402)), "n does not rise by one"


@case("C11 · a call cut after its journal is whole to every reader, and the next write finishes it")
def _():
    f = make()
    call = [ask_set(1), {"op": "set", "path": "changes/huerto-c-20261210-1000", "data": {"v": 1, "title": "c"}},
            {"op": "update", "path": "plans/huerto", "ifVersion": 1, "data": {"run": "working"}}]
    p = f / "call.json"; p.write_text(json.dumps(call))
    code, _o, _e = run("write", f, "--ops", p, env={"PLAN_PAGE_TEST_CRASH": "after-journal"})
    assert code == 70, f"the crash point was not reached: exit {code}"
    assert (f / "page" / "pending.json").exists() and not (f / "page" / "asks.jsonl").exists()
    for path, v in (("asks/huerto-a01", 2), ("changes/huerto-c-20261210-1000", 3), ("plans/huerto", 4)):
        c, d = get(f, path)
        assert c == 0 and d["version"] == v, (path, c, d)
    assert get(f, "plans/huerto")[1]["data"]["run"] == "working"
    pp.press(f, {"plan": "huerto", "op": "answer", "ask": "huerto-a01", "verdict": "ok", "word": "Funciona"})
    assert ops(f, ask_set(2))[0] == 0
    assert not (f / "page" / "pending.json").exists(), "the journal was not finished"
    ns = [json.loads(x)["n"] for name in ("asks.jsonl", "changes.jsonl", "answers.jsonl") for x in (f / "page" / name).read_text().splitlines()]
    ns.append(json.loads((f / "page" / "plan.json").read_text())["n"])
    assert sorted(ns) == [2, 3, 4, 5, 6], sorted(ns)
    assert get(f, "asks/huerto-a01")[1]["data"]["state"] == "answered"


@case("C11 · a call cut before its journal leaves nothing of it")
def _():
    f = make()
    before = files(f)
    p = f / "call.json"; p.write_text(json.dumps([ask_set(1), ask_set(2)]))
    code, _o, _e = run("write", f, "--ops", p, env={"PLAN_PAGE_TEST_CRASH": "before-journal"})
    assert code == 70, f"exit {code}"
    unchanged(f, before, "a call cut before its journal")
    assert get(f, "asks/huerto-a01")[0] == 1
    assert ops(f, ask_set(1))[0] == 0 and version(f, "asks/huerto-a01") == 2


@case("C11 · a journal that does not parse: every write refused and named, the readers serve with a fault")
def _():
    f = make(); ops(f, ask_set(1))
    (f / "page" / "pending.json").write_text("{roto")
    code, out, err = ops(f, ask_set(2))
    assert code == 1 and "pending.json" in err, (code, err)
    code, out, err = run("get", f, "asks/huerto-a01")
    assert code == 0 and "pending.json" in err, (code, err)
    try:
        pp.press(f, {"plan": "huerto", "op": "answer", "ask": "huerto-a01", "verdict": "ok", "word": "Funciona"})
        raise AssertionError("a press went on over a journal that does not parse")
    except pp.Refused as e:
        assert e.status == 503


@case("C12 · a last line that parses, without its newline, gives no n twice to the next write")
def _():
    f = make(); ops(f, ask_set(1))
    raw(f, "answers.jsonl", [L(3, "answer", "asks/huerto-a01", {"verdict": "ok", "word": "Funciona", "note": None})], last_newline=False)
    assert ops(f, ask_set(2))[0] == 0
    assert version(f, "asks/huerto-a02") == 4, "the next write gave an n already used"
    assert (f / "page" / "answers.jsonl").read_bytes()[-1:] != b"\n", "a session wrote a byte in his answers' file"
    raw(f, "asks.jsonl", [L(5, "update", "asks/huerto-a02", {"title": "sin salto"})], last_newline=False)
    assert ops(f, ask_set(3))[0] == 0
    assert version(f, "asks/huerto-a03") == 6 and version(f, "asks/huerto-a02") == 5
    assert len((f / "page" / "asks.jsonl").read_text().splitlines()) == 4


@case("C12 · a last line that does not parse is not counted, and is ended by its own file's writer alone")
def _():
    f = make(); ops(f, ask_set(1))
    raw(f, "asks.jsonl", ['{"n": 3, "at": "2026-12-10T1'], last_newline=False)
    raw(f, "answers.jsonl", ['{"n": 9, "at'], last_newline=False)
    assert ops(f, ask_set(2))[0] == 0
    assert version(f, "asks/huerto-a02") == 3, version(f, "asks/huerto-a02")
    a = (f / "page" / "asks.jsonl").read_text().split("\n")
    assert a[1] == '{"n": 3, "at": "2026-12-10T1' and json.loads(a[2])["n"] == 3, a
    assert (f / "page" / "answers.jsonl").read_bytes()[-1:] != b"\n", "a session ended his file's fragment"
    _d, faults = pp.fold(f)
    assert any("asks.jsonl, line 2: out of shape" in x for x in faults), faults


# ---------- B1.3: unread, import and check ----------

RCPT = {"text": "Lo leo y sigo", "at": "2026-12-09T12:00:00Z"}


def export_example():
    """An export of the page's database, invented: this plan's documents of every state, and another plan's."""
    a = lambda i, **kw: dict(ASK, **kw)  # noqa: E731
    docs = {
        "plans/huerto": {"v": 1, "title": "Un plan inventado", "steps": steps("1.1", "2.1", "3"), "run": "working"},
        "plans/molino": {"v": 1, "title": "Otro", "steps": steps("1")},
        "asks/huerto-a01": a(1, title="Abierta"),
        "asks/huerto-a02": a(2, state="answered", answer={"verdict": "ko", "word": "Falla", "note": "no", "at": "2026-12-09T11:00:00Z"}),
        "asks/huerto-a03": a(3, state="read", answer={"verdict": "ok", "word": "Funciona", "note": None, "at": "2026-12-08T11:00:00Z"}, receipt=RCPT),
        "asks/huerto-a04": a(4, state="withdrawn", withdrawn={"why": "ya no hace falta", "at": "2026-12-08T12:00:00Z"}),
        "asks/huerto-h01": a(5, kind="do", sub="decidir", state="read", answer={"verdict": "opt", "word": "La A", "note": "dicho", "at": "2026-12-07T10:00:00Z"}, receipt=RCPT),
        "notes/aaaaaaaaaaaaaaaaaaa1": {"v": 1, "plan": "huerto", "step": "2.1", "text": "con recibo", "at": "2026-12-08T09:00:00Z", "receipt": RCPT},
        "notes/aaaaaaaaaaaaaaaaaaa2": {"v": 1, "plan": "huerto", "step": "3", "text": "sin recibo", "at": "2026-12-09T08:00:00Z"},
        "notes/bbbbbbbbbbbbbbbbbbb1": {"v": 1, "plan": "molino", "step": "1", "text": "de otro", "at": "2026-12-09T08:00:00Z"},
        "changes/huerto-c-20261208-0930": {"v": 1, "plan": "huerto", "step": "1.1", "title": "Uno", "at": "2026-12-08T09:30:00Z"},
        "changes/huerto-c-20261209-1015": {"v": 1, "plan": "huerto", "step": "2.1", "title": "Dos", "at": "2026-12-09T10:15:00Z"},
        "changes/huerto-c-20261209-1015b": {"v": 1, "plan": "huerto", "step": "2.1", "title": "Dos, b", "at": "2026-12-09T10:15:40Z"},
        "reviews/huerto~2.1": {"v": 1, "plan": "huerto", "step": "2.1", "at": "2026-12-09T10:00:00Z"},
        "meta/seen": {"at": "2026-12-09T10:00:00Z"},
    }
    return {p: {"data": d, "version": i + 1, "updatedAt": "2026-12-09T10:00:00Z"} for i, (p, d) in enumerate(docs.items())}


def imported():
    f = folder()
    e = TMP / f"export{_n[0]}.json"
    e.write_text(json.dumps(export_example()))
    code, out, err = run("import", e, f, "--plan", "huerto", "--write")
    assert code == 0 and js(out)["written"], (code, out, err)
    return f, e


@case("C8 · an export imported and exported again gives the same documents")
def _():
    f, e = imported()
    code, out, _e = run("export", f)
    back = js(out)
    want = {p: d["data"] for p, d in export_example().items()
            if p.split("/")[0] in ("plans", "asks", "changes", "notes") and d["data"].get("plan", "huerto") == "huerto"
            and p != "plans/molino"}
    assert {p: d["data"] for p, d in back.items()} == want, sorted(set(back) ^ set(want))
    lines = [json.loads(x) for x in (f / "page" / "answers.jsonl").read_text().splitlines()]
    assert {x["path"] for x in lines} == {"notes/aaaaaaaaaaaaaaaaaaa1", "notes/aaaaaaaaaaaaaaaaaaa2"}, "his notes are not in his file"
    assert all(x["by"] == "import" and x["op"] == "set" and x["src"].startswith(e.name) for x in lines), lines[0]
    assert run("check", f)[0] == 0, run("check", f)[1]


@case("C8 · the import shows what it would write until told, and never writes over a page")
def _():
    f = folder()
    e = TMP / "export-dry.json"; e.write_text(json.dumps(export_example()))
    code, out, _e = run("import", e, f, "--plan", "huerto")
    assert code == 0 and js(out)["written"] is False and js(out)["files"]["answers.jsonl"] == 2, out
    assert not (f / "page").exists(), "a dry import wrote"
    assert run("import", e, f)[0] == 2, "two plans in the export, none named, and it ran"
    assert run("import", e, f, "--plan", "huerto", "--write")[0] == 0
    before = files(f)
    assert run("import", e, f, "--plan", "huerto", "--write")[0] == 1
    unchanged(f, before, "an import over a page")


@case("C9 · unread lists an answer and a note, the oldest first, and neither after its receipt")
def _():
    f, _e = imported()
    code, out, _e = run("unread", f)
    got = [x["path"] for x in js(out)]
    assert code == 1 and got == ["notes/aaaaaaaaaaaaaaaaaaa2", "asks/huerto-a02"], (code, got)
    pp.press(f, {"plan": "huerto", "op": "note", "id": "c" * 20, "step": "1.1", "text": "nueva"})
    got = [x["path"] for x in js(run("unread", f)[1])]
    assert got[-1] == "notes/" + "c" * 20 and len(got) == 3, got
    for path in got:
        v = version(f, path)
        data = {"receipt": RCPT} if path.startswith("notes/") else {"state": "read", "receipt": RCPT}
        assert ops(f, {"op": "update", "path": path, "ifVersion": v, "data": data})[0] == 0, path
    code, out, _e = run("unread", f)
    assert code == 0 and js(out) == [], out


def found(f, *extra):
    code, out, err = run("check", f, *extra)
    assert code in (0, 1), (code, err)
    return code, out


def check_fires(label, plant, want, *extra):
    f = make()
    ops(f, ask_set(1), {"op": "set", "path": "changes/huerto-c-20261210-1000", "data": {"v": 1}})
    code, out = found(f, *extra)
    assert code == 0 and "check: clean" in out, f"{label}: the control is not clean: {out}"
    plant(f)
    code, out = found(f, *extra)
    assert code == 1 and want in out, f"{label}: not reported ({want!r}): {out}"


@case("C10 · check fires on a line that does not parse")
def _():
    check_fires("a line out of shape", lambda f: raw(f, "asks.jsonl", ["no es json"]), "out of shape")


@case("C10 · check fires on a last line cut short, and names it after it is ended")
def _():
    def plant(f):
        raw(f, "asks.jsonl", ['{"n": 9, "at'], last_newline=False)
    check_fires("a fragment", plant, "a last line cut short")
    f = make(); ops(f, ask_set(1)); plant(f); ops(f, ask_set(2))
    assert "asks.jsonl, line 2: out of shape" in found(f)[1], "an ended fragment is not named"


@case("C10 · check fires on a journal left, and on one that does not parse")
def _():
    def plant(f):
        p = f / "call.json"; p.write_text(json.dumps([ask_set(5), ask_set(6)]))
        run("write", f, "--ops", p, env={"PLAN_PAGE_TEST_CRASH": "after-journal"})
    check_fires("a journal left", plant, "pending.json: a call not finished")
    check_fires("a journal out of shape", lambda f: (f / "page" / "pending.json").write_text("{"), "does not parse")


@case("C10 · check fires on each temporary file, and on a file that is none of a page's")
def _():
    check_fires("plan.json.tmp", lambda f: (f / "page" / "plan.json.tmp").write_text("{}"), "plan.json.tmp: a write cut short")
    check_fires("pending.json.tmp", lambda f: (f / "page" / "pending.json.tmp").write_text("{}"), "pending.json.tmp: a write cut short")
    check_fires("a stray file", lambda f: (f / "page" / "notas.txt").write_text("x"), "notas.txt: no file of a plan's page")


@case("C10 · check fires on an n used twice, across files and in one")
def _():
    check_fires("across files", lambda f: raw(f, "answers.jsonl", [L(2, "note", "notes/" + "d" * 20, {"step": "3", "text": "t"})]), "n 2 used twice")
    check_fires("in one file", lambda f: raw(f, "changes.jsonl", [L(3, "set", "changes/huerto-c-20261210-1001", {"v": 1})]), "n 3 used twice")


@case("C10 · check fires on an n out of order in a file")
def _():
    check_fires("out of order", lambda f: raw(f, "asks.jsonl", [L(9, "set", "asks/huerto-a07", ASK), L(8, "set", "asks/huerto-a08", ASK)]), "out of order")


@case("C10 · check fires on a by in the wrong file")
def _():
    check_fires("a session in his file", lambda f: raw(f, "answers.jsonl", [L(9, "set", "asks/huerto-a07", ASK, by="session")]), "not its writer's")
    check_fires("the page in a session's file", lambda f: raw(f, "asks.jsonl", [L(9, "note", "notes/" + "e" * 20, {"step": "3", "text": "t"})]), "not its writer's")


@case("C10 · check fires on a time ahead of the clock")
def _():
    check_fires("ahead", lambda f: raw(f, "asks.jsonl", [L(9, "set", "asks/huerto-a07", ASK, at="2099-01-01T00:00:00Z")]), "ahead of the clock")


@case("C10 · check fires on a second set and a write on a missing document")
def _():
    check_fires("second set", lambda f: raw(f, "asks.jsonl", [L(9, "set", "asks/huerto-a01", ASK)]), "a second set")
    check_fires("missing", lambda f: raw(f, "asks.jsonl", [L(9, "update", "asks/huerto-a55", {"x": 1})]), "does not exist")


@case("C10 · check, with the plan's file, fires on a step's state or a step one side lacks")
def _():
    table = TMP / "plan-table.md"
    table.write_text("| # | Step | State |\n|---|---|---|\n| 1.1 | uno | done |\n| 2.1 | dos | **next** |\n| 3 | tres | open |\n"
                     "\n| Date | What |\n|---|---|\n| 2026-12-10 | x |\n")
    def done_on_page(f):
        d = get(f, "plans/huerto")[1]
        st = [dict(s, state="done") if s["id"] in ("1.1", "2.1") else s for s in d["data"]["steps"]]
        ops(f, {"op": "update", "path": "plans/huerto", "ifVersion": d["version"], "data": {"steps": st}})
    f = make(); done_on_page(f)
    code, out = found(f, "--plan", table)
    assert code == 1 and "step 2.1: done on the page, not in the plan" in out and "1.1" not in out, out
    f = make(step_ids=("1.1", "2.1", "3", "4"))
    code, out = found(f, "--plan", table)
    assert "step 4: on the page, not in the plan's table" in out and "step 1.1: done in the plan, not on the page" in out, out
    table2 = TMP / "plan-table2.md"; table2.write_text(table.read_text().replace("| 3 | tres | open |\n", "| 3 | tres | open |\n| 5 | cinco | open |\n"))
    f = make(); done_on_page(f)
    code, out = found(f, "--plan", table2)
    assert "step 5: in the plan's table, not on the page" in out, out
    f = make(step_ids=("1.1", "2.1", "3")); d = get(f, "plans/huerto")[1]
    ops(f, {"op": "update", "path": "plans/huerto", "ifVersion": 1, "data": {"steps": [dict(s, state="done") if s["id"] == "1.1" else s for s in d["data"]["steps"]]}})
    assert found(f, "--plan", table) == (0, "check: clean\n"), found(f, "--plan", table)


# ---------- the run ----------

ran, failed = 0, []
for name, f in CASES:
    if ONLY and not any(tok.strip() and tok.strip() in name for tok in ONLY.split(",")):
        continue
    ran += 1
    try:
        f()
    except AssertionError as e:
        failed.append(name)
        print(f"  FAIL {name}: {e}")
    except Exception as e:  # noqa: BLE001
        failed.append(name)
        print(f"  FAIL {name}: {type(e).__name__}: {e}")
if not ran:
    print("could not run: no case matched")
    sys.exit(2)
if failed:
    print(f"{ran - len(failed)}/{ran} · {len(failed)} case(s) failed")
    sys.exit(1)
print(f"{ran}/{ran} · the fold by n over the four files, a last line by its shape, a line out of shape named; "
      "get, query and export as the artifact's tools; a write all or none under the lock, every refusal, "
      "a journal finished; unread, import and check, each finding on its plant and a clean control silent")
PY
