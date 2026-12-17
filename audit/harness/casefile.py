"""Read the audit's cases: one YAML file each, in the form of the template `audit-case.yaml`.

PyYAML is used when it is installed. When it is not, a small reader takes the subset the
template uses (mappings, lists, quoted and plain scalars, flow lists, and the folded `>`
and literal `|` blocks), so the harness needs nothing but Python's standard library. Its
own tests (`tests/test_harness.py`) read every case with both and compare.
"""
import glob
import hashlib
import json
import os
import re

FIELDS = {
    "id": None, "version": 1, "supersedes": None, "kind": None, "split": None,
    "source": None, "runtimes": ["claude-code"], "cloud": False, "base": "workspace",
    "start_in": ".", "setup": [], "tools": "read-only", "script": None, "steps": [],
    "must_read": [], "must_not_read": [], "must_use_skill": [], "must_not_use_skill": [],
    "answer_has": [], "answer_lacks": [], "by_runtime": {}, "expect": None, "runs": 3,
    "planted": None, "timeout": 900, "max_turns": 40,
}
KINDS = {"positive", "negative"}
SPLITS = {"train", "validation", "final", "regression"}
RUNTIMES = {"claude-code"}
# A runtime the harness no longer runs. A committed case changes only by a new version, so a case that
# still lists it runs on the others; one that lists nothing else is refused.
RETIRED = {"codex"}
TOOLS = {"read-only", "office-test", "write", "none"}
BASES = {"workspace", "empty"}


class CaseError(ValueError):
    pass


# ── the fallback reader ──────────────────────────────────────────────────────────

def _strip_comment(s):
    """`s` without a trailing comment, leaving a # inside quotes alone."""
    quote = None
    for i, ch in enumerate(s):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
        elif ch == "#" and (i == 0 or s[i - 1] in " \t"):
            return s[:i].rstrip()
    return s.rstrip()


def _split_flow(s):
    items, cur, quote, depth = [], "", None, 0
    for ch in s:
        if quote:
            cur += ch
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
            cur += ch
        elif ch in "[{":
            depth += 1
            cur += ch
        elif ch in "]}":
            depth -= 1
            cur += ch
        elif ch == "," and depth == 0:
            items.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        items.append(cur.strip())
    return items


def _scalar(s):
    s = s.strip()
    if s == "" or s in ("null", "~", "Null", "NULL"):
        return None
    if s in ("true", "True"):
        return True
    if s in ("false", "False"):
        return False
    if s.startswith("[") and s.endswith("]"):
        return [_scalar(x) for x in _split_flow(s[1:-1])]
    if s.startswith("{") and s.endswith("}"):
        out = {}
        for part in _split_flow(s[1:-1]):
            k, _, v = part.partition(":")
            out[_scalar(k)] = _scalar(v)
        return out
    if len(s) >= 2 and s[0] == s[-1] == "'":
        return s[1:-1].replace("''", "'")
    if len(s) >= 2 and s[0] == s[-1] == '"':
        return json.loads(s)
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if re.fullmatch(r"-?\d+\.\d+", s):
        return float(s)
    return s


class _Reader:
    def __init__(self, text):
        self.lines = text.replace("\t", "    ").split("\n")
        self.i = 0

    def _next(self):
        """Index of the next line with content, skipping blank and comment-only lines."""
        j = self.i
        while j < len(self.lines):
            s = self.lines[j].strip()
            if s and not s.startswith("#"):
                return j
            j += 1
        return None

    @staticmethod
    def _indent(line):
        return len(line) - len(line.lstrip(" "))

    def block(self, indent):
        j = self._next()
        if j is None:
            return None
        self.i = j
        if self.lines[j].strip().startswith("- ") or self.lines[j].strip() == "-":
            return self._list(self._indent(self.lines[j]))
        return self._map(self._indent(self.lines[j]))

    def _text_block(self, parent_indent, style):
        raw = []
        while self.i < len(self.lines):
            line = self.lines[self.i]
            if line.strip() == "":
                raw.append("")
                self.i += 1
                continue
            if self._indent(line) <= parent_indent:
                break
            raw.append(line)
            self.i += 1
        while raw and raw[-1] == "":
            raw.pop()
        if not raw:
            return ""
        cut = min(self._indent(l) for l in raw if l)
        body = [l[cut:] if l else "" for l in raw]
        if style.startswith("|"):
            text = "\n".join(body)
        else:
            text, para = "", []
            for l in body:
                if l == "":
                    text += " ".join(para) + "\n"
                    para = []
                else:
                    para.append(l.strip())
            text += " ".join(para)
        return text if style.endswith("-") else text + "\n"

    def _value(self, rest, indent):
        rest = _strip_comment(rest)
        if rest in (">", ">-", "|", "|-", ">+", "|+"):
            return self._text_block(indent, rest)
        if rest == "":
            j = self._next()
            if j is None:
                return None
            line = self.lines[j]
            ind = self._indent(line)
            if ind > indent or (ind == indent and line.strip().startswith("- ")):
                self.i = j
                return self.block(ind)
            return None
        return _scalar(rest)

    def _map(self, indent):
        out = {}
        while True:
            j = self._next()
            if j is None:
                break
            line = self.lines[j]
            if self._indent(line) != indent or line.strip().startswith("- "):
                break
            m = re.match(r"\s*([^:#][^:]*?|\"[^\"]*\"|'[^']*'):(\s+|$)(.*)$", line)
            if not m:
                raise CaseError("line %d: not a key and a value: %r" % (j + 1, line))
            self.i = j + 1
            out[_scalar(m.group(1))] = self._value(m.group(3), indent)
        return out

    def _list(self, indent):
        out = []
        while True:
            j = self._next()
            if j is None:
                break
            line = self.lines[j]
            s = line.strip()
            if self._indent(line) != indent or not (s.startswith("- ") or s == "-"):
                break
            rest = s[1:].lstrip()
            self.i = j + 1
            if re.match(r"([^:#'\"\[{][^:]*?|\"[^\"]*\"|'[^']*'):(\s+|$)", rest) and not rest.startswith(("'", '"')):
                # a mapping inside the list: its first key sits on the dash's line
                col = indent + (len(s) - len(rest))
                self.lines[j] = " " * col + rest
                self.i = j
                out.append(self._map(col))
            else:
                out.append(self._value(rest, indent))
        return out


def parse_yaml(text):
    return _Reader(text).block(0)


def load_yaml(text):
    try:
        import yaml  # noqa: PLC0415
    except ImportError:
        return parse_yaml(text)
    return yaml.safe_load(text)


# ── the cases ────────────────────────────────────────────────────────────────────

def as_list(v):
    if v is None:
        return []
    return list(v) if isinstance(v, (list, tuple)) else [v]


def normalise(raw, path):
    """A case with every field, checked against the template. Raises CaseError."""
    if not isinstance(raw, dict):
        raise CaseError("%s: not a mapping" % path)
    unknown = sorted(set(raw) - set(FIELDS))
    if unknown:
        raise CaseError("%s: fields the template does not have: %s" % (path, ", ".join(unknown)))
    case = {k: (json.loads(json.dumps(v)) if isinstance(v, (list, dict)) else v) for k, v in FIELDS.items()}
    case.update(raw)
    name = os.path.splitext(os.path.basename(path))[0]
    if case["id"] != name:
        raise CaseError("%s: its id is %r, and a case's file is named by its id" % (path, case["id"]))
    if case["kind"] not in KINDS:
        raise CaseError("%s: kind must be positive or negative" % path)
    if case["split"] not in SPLITS:
        raise CaseError("%s: split must be one of %s" % (path, ", ".join(sorted(SPLITS))))
    case["runtimes"] = [r for r in as_list(case["runtimes"]) if r not in RETIRED]
    if not set(case["runtimes"]) <= RUNTIMES or not case["runtimes"]:
        raise CaseError("%s: runtimes must name claude-code, the runtime the harness runs" % path)
    if case["base"] not in BASES:
        raise CaseError("%s: base must be workspace or empty" % path)
    tools = case["tools"]
    if not (isinstance(tools, list) or tools in TOOLS):
        raise CaseError("%s: tools must be read-only, office-test, write, none, or a list" % path)
    for key in ("setup", "steps", "must_read", "must_not_read", "must_use_skill",
                "must_not_use_skill", "answer_has", "answer_lacks"):
        case[key] = as_list(case[key])
    case["steps"] = [s.strip() if isinstance(s, str) else s for s in case["steps"]]
    if not case["steps"] and not case["script"] and not case["planted"]:
        raise CaseError("%s: a case needs steps, a script, or a planted base" % path)
    if case["script"] is not None:
        s = case["script"]
        if isinstance(s, str):
            case["script"] = {"run": s, "exit": 0}
        elif not (isinstance(s, dict) and "run" in s):
            raise CaseError("%s: script must be a command, or run: and exit:" % path)
        case["script"].setdefault("exit", 0)
    if case["planted"] is not None:
        p = case["planted"]
        if not (isinstance(p, dict) and p.get("base")):
            raise CaseError("%s: planted must name the base case it plants a fault in" % path)
    if not isinstance(case["by_runtime"], dict) or not set(case["by_runtime"]) <= RUNTIMES | RETIRED:
        raise CaseError("%s: by_runtime is keyed by runtime" % path)
    case["by_runtime"] = {rt: over for rt, over in case["by_runtime"].items() if rt not in RETIRED}
    for rt, over in case["by_runtime"].items():
        bad = sorted(set(over or {}) - set(FIELDS))
        if bad:
            raise CaseError("%s: by_runtime.%s has fields the template does not have: %s" % (path, rt, ", ".join(bad)))
    if not isinstance(case["runs"], int) or case["runs"] < 1:
        raise CaseError("%s: runs must be a whole number from 1" % path)
    for item in case["setup"]:
        check_setup(item, path)
    case["_path"] = path
    case["_sha"] = hashlib.sha256(open(path, "rb").read()).hexdigest()[:12]
    return case


SETUP_OPS = {"write", "append", "replace", "replace_re", "remove", "git"}


def check_setup(item, path):
    if not isinstance(item, dict) or len(set(item) & SETUP_OPS) != 1:
        raise CaseError("%s: each setup item is one of %s" % (path, ", ".join(sorted(SETUP_OPS))))
    op = (set(item) & SETUP_OPS).pop()
    if op in ("write", "append") and "text" not in item:
        raise CaseError("%s: setup %s needs text" % (path, op))
    if op == "replace" and not ("old" in item and "new" in item):
        raise CaseError("%s: setup replace needs old and new" % path)
    if op == "replace_re":
        if not ("pattern" in item and "new" in item):
            raise CaseError("%s: setup replace_re needs pattern and new" % path)
        try:
            re.compile(item["pattern"], re.M)
        except re.error as e:
            raise CaseError("%s: setup replace_re's pattern does not compile: %s" % (path, e))


def own_copy(case):
    """Whether a run of `case` works in a copy of its own (it writes, plants, or starts from nothing), which
    the grader then sees the change of."""
    return bool(case["tools"] == "write" or case["setup"] or case["base"] == "empty"
                or (isinstance(case["tools"], list) and any(t.split("(")[0] in ("Edit", "Write") for t in case["tools"])))


def for_runtime(case, runtime):
    """The case as one runtime runs it: `by_runtime` laid over the common fields."""
    out = dict(case)
    for k, v in (case["by_runtime"].get(runtime) or {}).items():
        out[k] = as_list(v) if k in ("setup", "steps", "must_read", "must_not_read", "must_use_skill",
                                      "must_not_use_skill", "answer_has", "answer_lacks") else v
    return out


def load_dir(*dirs):
    """Every case in the folders given, keyed by id; a duplicated id is an error."""
    cases, errors = {}, []
    for d in dirs:
        if not d or not os.path.isdir(d):
            continue
        for path in sorted(glob.glob(os.path.join(d, "**", "*.yaml"), recursive=True)):
            try:
                case = normalise(load_yaml(open(path, encoding="utf-8").read()), path)
            except Exception as e:  # noqa: BLE001 - every bad file is reported, none stops the rest
                errors.append(str(e) if isinstance(e, CaseError) else "%s: %s" % (path, e))
                continue
            if case["id"] in cases:
                errors.append("%s: the id %s is taken by %s" % (path, case["id"], cases[case["id"]]["_path"]))
                continue
            cases[case["id"]] = case
    return cases, errors


def active(cases):
    """The cases that run: every one but those a newer version names in its `supersedes`."""
    superseded = {c["supersedes"] for c in cases.values() if c.get("supersedes")}
    return {cid: c for cid, c in cases.items() if cid not in superseded}


def cases_version(cases):
    """One short hash over every case's file, for each result's lineage."""
    h = hashlib.sha256()
    for cid in sorted(cases):
        h.update(("%s:%s\n" % (cid, cases[cid]["_sha"])).encode())
    return h.hexdigest()[:12]
