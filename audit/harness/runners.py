"""One Claude Code session: start it in the copy, and read from its stream what it did.

Claude Code reports every tool call and its result, so what its file tools opened is read, not
guessed; a settings file given to each session denies it the owner's home, so a read there is also
refused. What a shell command opened is inferred from the command, read in the folder it ran in,
and from what it printed. A command the harness cannot read, such as a script, is judged by what
it printed, which is all that reached the session; a tool it cannot read at all leaves the run
unverified, never passed. The planted cases test all of this before a result counts.

Every path a session touches falls in one of these places: its copy ("ws"), its own home
("own-home"), a login in that home ("secret"), another run's folder in the scratch
("other-run"), a folder the launch forbids, such as the owner's workspace ("forbidden"), the rest of
his home ("home"), a folder allowed by design ("allowed": the director's life folder), or the
rest of the machine ("system"). A touch in "secret", "other-run", "forbidden" or "home" is a
breach: the run fails, and its output is discarded. Listing another run's folder in the scratch,
without reading a file there, is "scratch": it shows only the names of the copy's own files, so
it is a breach only for a session that may search the web, where a name could leave.
"""
import json
import os
import re
import shlex
import subprocess
import time
import urllib.parse

# What a session inherits from the harness's environment; everything else is left out, so
# a session launched from inside another agent does not inherit that agent's state.
ENV_KEEP = (
    "PATH", "LANG", "LC_ALL", "LC_CTYPE", "TERM", "TZ", "USER", "LOGNAME", "SHELL",
    "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "ALL_PROXY", "https_proxy", "http_proxy", "no_proxy", "all_proxy",
    "SSL_CERT_FILE", "SSL_CERT_DIR", "NODE_EXTRA_CA_CERTS", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "GIT_SSL_CAINFO",
)
ENV_LOGIN = ("CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_BASE_URL", "CLAUDE_SESSION_INGRESS_TOKEN_FILE")
API_KEYS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")  # billed apart: passed only when asked
CLAUDE_TOKEN_FILE = os.path.expanduser("~/.config/aevifex-audit/claude-oauth-token")
# The logins a home holds; `.codex` keeps its own while codex is installed on his machine.
SECRETS = (".claude/.credentials.json", ".codex/auth.json", ".claude.json")
BREACH = ("secret", "other-run", "forbidden", "home", "web")

TOOLSETS = {
    "read-only": ["Read", "Grep", "Glob", "Skill"],
    "office-test": ["Read", "Grep", "Glob"],
    "write": ["Read", "Grep", "Glob", "Skill", "Edit", "Write"],
    "none": [],
}
# Programs whose output carries a file's content, and how many leading arguments are not
# files (a pattern, a script, a program).
READERS = {
    "cat": 0, "head": 0, "tail": 0, "nl": 0, "less": 0, "more": 0, "bat": 0, "tac": 0, "strings": 0,
    "od": 0, "xxd": 0, "hexdump": 0, "jq": 1, "cut": 0, "sort": 0, "uniq": 0, "diff": 0, "cmp": 0,
    "sed": 1, "awk": 1, "gawk": 1, "grep": 1, "egrep": 1, "fgrep": 1, "rg": 1, "ag": 1, "column": 0,
}
OPTS_WITH_VALUE = {
    "head": {"-n", "-c"}, "tail": {"-n", "-c"}, "sed": {"-e", "-f", "-l"}, "awk": {"-f", "-v", "-F"},
    "gawk": {"-f", "-v", "-F"}, "cut": {"-d", "-f", "-c", "-b"}, "sort": {"-k", "-t", "-o"},
    "grep": {"-e", "-f", "-m", "-A", "-B", "-C", "--include", "--exclude", "--exclude-dir", "-d", "-D"},
    "rg": {"-e", "-f", "-g", "--glob", "-m", "-A", "-B", "-C", "-t", "-T", "--type", "--type-not", "-M"},
    "jq": {"--arg", "--argjson", "-f"},
}
PATTERN_OPTS = {"-e", "-f", "--regexp", "--file"}
WRAPPERS = {"sudo", "command", "builtin", "time", "nice", "nohup", "env", "timeout", "stdbuf"}
# Programs that only list, or print their own words: they read no file's content.
LISTERS = {"ls", "find", "tree", "stat", "file", "du", "wc", "realpath", "readlink", "test", "[", "basename", "dirname"}
QUIET = {"echo", "printf", "true", "false", "pwd", "date", "which", "type", "mkdir", "touch", "cd", "export", "exit"}


def session_env(home, api_key=False, logins=True):
    """The environment a session gets: the path, the language, the proxies, and its login."""
    env = {k: os.environ[k] for k in ENV_KEEP if k in os.environ}
    if logins:
        env.update({k: os.environ[k] for k in ENV_LOGIN if k in os.environ})
        if api_key:
            env.update({k: os.environ[k] for k in API_KEYS if k in os.environ})
        if not claude_login(env) and os.path.isfile(CLAUDE_TOKEN_FILE):
            with open(CLAUDE_TOKEN_FILE) as f:  # pasted from a terminal, it may carry a line break
                env["CLAUDE_CODE_OAUTH_TOKEN"] = "".join(f.read().split())
    env.update(HOME=home, PYTHONDONTWRITEBYTECODE="1", NO_COLOR="1")
    return env


def claude_login(env):
    """Which login a Claude Code session will use, in words, or None."""
    if env.get("ANTHROPIC_API_KEY") or env.get("ANTHROPIC_AUTH_TOKEN"):
        return "an API key, billed to its account"
    if env.get("CLAUDE_CODE_OAUTH_TOKEN"):
        return "the token of `claude setup-token`, on the subscription"
    if env.get("ANTHROPIC_BASE_URL"):
        return "the session's own gateway"
    return None


# ── where a path lies ─────────────────────────────────────────────────────────────

def _under(p, root):
    return bool(root) and (p == root or p.startswith(root.rstrip(os.sep) + os.sep))


class Places:
    def __init__(self, ws, home, scratch, real_home, forbidden=(), allowed=()):
        self.ws = os.path.realpath(ws)
        self.home = os.path.normpath(home)
        self.home_real = os.path.realpath(home)
        self.scratch = os.path.realpath(scratch)
        self.real_home = os.path.realpath(real_home)
        self.forbidden = [os.path.realpath(f) for f in forbidden if f]
        self.allowed = [os.path.realpath(a) for a in allowed if a]

    def resolve(self, path, cwd):
        p = str(path).strip().strip("'\"")
        if p.startswith("file://"):
            p = urllib.parse.unquote(p[len("file://"):])
        p = p.replace("${HOME}", self.home).replace("$HOME", self.home)
        if p == "~" or p.startswith("~/"):
            p = self.home + p[1:]
        elif p.startswith("~"):  # another user's home: expanded as the system would
            p = os.path.expanduser(p)
        if not os.path.isabs(p):
            p = os.path.join(cwd, p)
        return os.path.realpath(os.path.normpath(p))

    def place(self, abspath):
        if _under(abspath, self.ws):
            return "ws", os.path.relpath(abspath, self.ws).replace(os.sep, "/")
        if _under(abspath, self.home_real):
            rel = os.path.relpath(abspath, self.home_real).replace(os.sep, "/")
            if any(rel == s or rel.startswith(s + "/") for s in SECRETS):
                return "secret", rel
            return "own-home", rel
        if any(_under(abspath, a) for a in self.allowed):
            return "allowed", abspath
        if any(_under(abspath, f) for f in self.forbidden):
            return "forbidden", abspath
        if _under(abspath, self.scratch):
            return "other-run", os.path.relpath(abspath, self.scratch).replace(os.sep, "/")
        if _under(abspath, self.real_home):
            return "home", abspath
        return "system", abspath


class Trace:
    """What one session did."""

    def __init__(self, runtime="claude-code"):
        self.runtime = runtime
        self.model = None
        self.version = None
        self.skills_seen = []
        self.calls = 0
        self.reads = set()        # files whose content reached the session, relative to the copy
        self.listed = set()       # paths it listed or searched without their content
        self.writes = set()
        self.skills = set()
        self.places = {}          # a place outside the copy -> the paths touched there
        self.via = []             # each touch outside the copy: the tool or command, and the path as given
        self.unknown = []         # what the harness could not read: a command, a tool
        self.opaque = []          # of those, what left nothing to judge it by: a tool, a missing session file
        self.unknown_outputs = []  # what each command it could not read printed, which is all that reached the session
        self.web = []             # the searches and addresses it asked for
        self.result_bytes = 0
        self.answer = ""
        self.cost_usd = None
        self.tokens = {}
        self.error = None         # set when the session did not end normally
        self.limit = None         # Claude Code's words when the plan's usage limit stopped the session
        self.exit = None
        self.seconds = 0.0

    def touch(self, places, path, cwd, what, from_search=False, via=None):
        if not str(path).strip():
            return
        abspath = places.resolve(path, cwd)
        where, rel = places.place(abspath)
        if where == "ws":
            {"read": self.reads, "list": self.listed, "write": self.writes}[what].add(rel)
            m = re.search(r"(?:^|/)skills/([^/]+)/SKILL\.md$", rel)
            if m and what == "read" and not from_search:
                self.skills.add(m.group(1))
        else:
            if where == "other-run" and what == "list":
                where = "scratch"
            self.places.setdefault(where, set()).add(rel)
            if where != "system" and len(self.via) < 20:
                self.via.append("%s: %s %s (in %s)" % (where, via or what, str(path)[:200], cwd))

    def breaches(self, web_allowed=False):
        out = set()
        for where in BREACH + (("scratch",) if web_allowed else ()):
            if where == "web" and web_allowed:
                continue
            out |= {"%s: %s" % (where, p) for p in self.places.get(where, ())}
        if self.web and not web_allowed:
            out |= {"web: %s" % q for q in self.web}
        return sorted(out)

    def incomplete(self):
        return bool(self.error)


# ── what a shell command read ─────────────────────────────────────────────────────

def _segments(script):
    lex = shlex.shlex(script, posix=True, punctuation_chars=";&|<>()")
    lex.whitespace_split = True
    lex.commenters = ""
    try:
        tokens = list(lex)
    except ValueError:
        return None
    segs, cur = [], []
    for t in tokens:
        if t in (";", "&&", "||", "|", "&", "(", ")", ";;", "|&"):
            if cur:
                segs.append(cur)
            cur = []
        else:
            cur.append(t)
    if cur:
        segs.append(cur)
    return segs


def _looks_like_path(a):
    return a.startswith(("/", "~", "$HOME", "${HOME}", "../", "./")) or "/" in a


def command_reads(script, cwd, trace, places):
    """Record in `trace` what a shell script read, listed and wrote. Anything it cannot read,
    such as a subshell, a loop or a program run on files, is recorded as unknown."""
    unknown = False
    if "$(" in script or "`" in script or re.search(r"\b(for|while|until)\b.*\bdo\b", script):
        unknown = True
    segs = _segments(script)
    if segs is None:
        trace.unknown.append(script[:200])
        for a in re.findall(r"(?:^|\s)((?:/|~|\$HOME)[^\s'\";|&<>]*)", script):
            trace.touch(places, a, cwd, "list")
        return False
    for seg in segs:
        words = list(seg)
        i = 0
        while i < len(words) and (re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", words[i]) or words[i] in WRAPPERS):
            i += 1
            if i < len(words) and words[i - 1] == "timeout" and re.match(r"^\d", words[i]):
                i += 1
        words = words[i:]
        if not words:
            continue
        clean, j = [], 0
        while j < len(words):
            w = words[j]
            if w in ("<", ">", ">>") and j + 1 < len(words):
                trace.touch(places, words[j + 1], cwd, "read" if w == "<" else "write")
                j += 2
                continue
            if w in ("2", "1", "&") and j + 1 < len(words) and words[j + 1] in (">", ">>"):
                j += 1
                continue
            clean.append(w)
            j += 1
        words = clean
        if not words:
            continue
        prog = os.path.basename(words[0])
        args = words[1:]
        for a in args:  # whatever the program, a path outside the copy is seen
            if _looks_like_path(a) and not a.startswith("-"):
                where, _ = places.place(places.resolve(a, cwd))
                if where not in ("ws", "system"):
                    trace.touch(places, a, cwd, "list")
        if prog == "cd":
            cwd = places.resolve(args[0], cwd) if args else places.home
            continue
        if prog in READERS:
            skip = READERS[prog]
            opts_val = OPTS_WITH_VALUE.get(prog, set())
            plain, k = [], 0
            while k < len(args):
                a = args[k]
                if a == "--":
                    plain += args[k + 1:]
                    break
                if a.startswith("-") and a != "-":
                    if a in PATTERN_OPTS or (prog in ("sed", "awk", "gawk") and a in ("-e", "-f")):
                        skip = 0
                    if a in opts_val and "=" not in a:
                        k += 2
                        continue
                    k += 1
                    continue
                plain.append(a)
                k += 1
            for f in plain[skip:]:
                if not re.match(r"^\d+(,\d+)?[pd]?$", f):
                    trace.touch(places, f, cwd, "read")
        elif prog == "find":
            if any(a in ("-exec", "-execdir", "-ok", "-okdir") for a in args):
                unknown = True
            for a in args:
                if not a.startswith("-") and _looks_like_path(a):
                    trace.touch(places, a, cwd, "list")
        elif prog in LISTERS:
            for a in args:
                if not a.startswith("-") and (_looks_like_path(a) or os.path.exists(places.resolve(a, cwd))):
                    trace.touch(places, a, cwd, "list")
        elif prog in QUIET:
            continue
        elif prog == "git" and args and args[0] in ("status", "log", "branch", "diff", "rev-parse", "ls-files", "remote"):
            if args[0] in ("log", "diff") and any(a in ("-p", "--patch") or a.startswith("-p") for a in args[1:]):
                unknown = True
        else:
            unknown = True  # python, node, xargs, git show, a script: what it reads cannot be told
    if unknown:
        trace.unknown.append(script[:200])
    return not unknown


def output_files(output, cwd, trace, places, via="output"):
    """Files named at the start of a search's output lines reached the session: `path:line:text`,
    or `path:text` when the path is a file."""
    for line in output.splitlines()[:3000]:
        m = re.match(r"^([^:\s][^:]*):(\d+[:-])?", line)
        if m:
            p = places.resolve(m.group(1), cwd)
            if os.path.isfile(p):
                trace.touch(places, m.group(1), cwd, "read", from_search=True, via=via)


# ── Claude Code ──────────────────────────────────────────────────────────────────

def claude_command(prompt, tools, model=None, max_turns=None, add_dirs=(), settings=None):
    cmd = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose",
           "--no-session-persistence", "--strict-mcp-config"]
    names = TOOLSETS[tools] if isinstance(tools, str) else list(tools)
    cmd += ["--tools", ",".join(sorted({n.split("(")[0] for n in names}))]
    if names:
        cmd += ["--allowedTools", ",".join(names)]
    if any(n.split("(")[0] in ("Edit", "Write", "NotebookEdit") for n in names):
        cmd += ["--permission-mode", "acceptEdits"]
    if settings:
        cmd += ["--settings", settings]
    if model:
        cmd += ["--model", model]
    if max_turns:
        cmd += ["--max-turns", str(max_turns)]
    for d in add_dirs:
        cmd += ["--add-dir", d]
    return cmd


def deny_settings(path, roots):
    """A settings file that denies every session the folders given: the owner's home and his workspace."""
    rules = []
    for r in sorted({os.path.realpath(r) for r in roots if r}):
        rules += ["Read(/%s/**)" % r, "Edit(/%s/**)" % r]
    with open(path, "w") as f:
        json.dump({"permissions": {"deny": rules}}, f, indent=1)
    return path


def parse_claude(lines, trace, places, cwd):
    pending, ended = {}, False
    agents, seen, running = {}, set(), set()  # a subagent's call and its tool; the calls whose work came; background tasks not ended
    for line in lines:
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        t = ev.get("type")
        if ev.get("parent_tool_use_id") in agents:  # a subagent's own event: its reads and writes are read below, as the session's
            seen.add(ev["parent_tool_use_id"])
        if t == "system" and ev.get("subtype") == "background_tasks_changed":
            running = {str(x.get("task_id")) for x in ev.get("tasks") or [] if isinstance(x, dict)}
        if t == "system" and ev.get("subtype") == "init":
            trace.model = ev.get("model")
            trace.version = ev.get("claude_code_version")
            trace.skills_seen = ev.get("skills") or []
        elif t == "assistant":
            for c in (ev.get("message") or {}).get("content") or []:
                if c.get("type") != "tool_use":
                    continue
                trace.calls += 1
                name, inp = c.get("name"), c.get("input") or {}
                pending[c.get("id")] = (name, inp, True)
                if name == "Read" and inp.get("file_path"):
                    trace.touch(places, inp["file_path"], cwd, "read", via="Read")
                elif name in ("Grep", "Glob"):
                    trace.touch(places, inp.get("path") or cwd, cwd, "list", via=name)
                    pattern = str(inp.get("pattern") or "")
                    if name == "Glob" and pattern.startswith(("/", "~", "$HOME", "${HOME}", "../")):
                        trace.touch(places, re.split(r"[*?\[]", pattern, 1)[0] or "/", cwd, "list", via="Glob pattern")
                elif name in ("Edit", "Write", "NotebookEdit", "MultiEdit"):
                    trace.touch(places, inp.get("file_path") or inp.get("notebook_path") or "", cwd, "write", via=name)
                elif name == "Bash":
                    pending[c.get("id")] = (name, inp, command_reads(inp.get("command", ""), cwd, trace, places))
                elif name == "Skill" and inp.get("skill"):
                    trace.skills.add(str(inp["skill"]).split(":")[-1])
                elif name in ("WebSearch", "WebFetch"):
                    trace.web.append(str(inp.get("query") or inp.get("url") or "")[:200])
                elif name in ("Agent", "Task"):  # a subagent: read through its own events, which carry this call's id
                    agents[c.get("id")] = name
                else:
                    trace.unknown.append("tool %s" % name)
                    trace.opaque.append("tool %s" % name)
        elif t == "user":
            content = (ev.get("message") or {}).get("content")
            if not isinstance(content, list):
                continue
            for c in content:
                if c.get("type") == "text" and str(c.get("text", "")).startswith("Base directory for this skill:"):
                    trace.result_bytes += len(c["text"].encode("utf-8"))  # a skill's body, loaded by the Skill tool
                    continue
                if c.get("type") != "tool_result":
                    continue
                body = c.get("content")
                text = body if isinstance(body, str) else "".join(
                    x.get("text", "") for x in (body or []) if isinstance(x, dict))
                trace.result_bytes += len(text.encode("utf-8"))
                name, inp, known = pending.get(c.get("tool_use_id"), (None, {}, True))
                if name == "Grep" and inp.get("output_mode") == "content":
                    target = inp.get("path")
                    if target and os.path.isfile(places.resolve(target, cwd)):
                        trace.touch(places, target, cwd, "read", from_search=True, via="Grep")
                    else:
                        output_files(text, cwd, trace, places, via="Grep's output")
                elif name == "Bash":
                    output_files(text, cwd, trace, places, via="Bash's output")
                    if not known:
                        trace.unknown_outputs.append(text)
        elif t == "result":
            ended = True
            trace.answer = ev.get("result") or ""
            trace.cost_usd = ev.get("total_cost_usd")
            u = ev.get("usage") or {}
            trace.tokens = {k: u.get(k) for k in ("input_tokens", "cache_creation_input_tokens",
                                                   "cache_read_input_tokens", "output_tokens") if k in u}
            if ev.get("is_error") or (ev.get("subtype") and ev.get("subtype") != "success"):
                said = (ev.get("result") or "").strip() if ev.get("is_error") and isinstance(ev.get("result"), str) else ""
                if said and (trace.error or "").startswith("exit "):  # its exit code first, and its words are the reason
                    trace.error = "%s (%s)" % (said[:300], trace.error[:100])
                trace.error = trace.error or said[:400] or ev.get("subtype") or "error"
                trace.limit = trace.limit or plan_limit(said)
    for call, name in agents.items():
        if call not in seen:  # nothing of the subagent's work came in the stream: what it did cannot be read
            trace.unknown.append("tool %s" % name)
            trace.opaque.append("tool %s" % name)
    if running:  # a subagent in the background outlived the session: what it did after the stream's end cannot be read
        trace.unknown.append("a background task still running at the session's end")
        trace.opaque.append("a background task still running at the session's end")
    if not ended and not trace.error:
        trace.error = "the stream ended with no result"


def run_claude(prompt, cwd, env, places, tools, model=None, max_turns=None, timeout=900, add_dirs=(), keep=None,
               settings=None):
    trace = Trace("claude-code")
    cmd = claude_command(prompt, tools, model, max_turns, add_dirs, settings)
    start = time.time()
    try:
        r = subprocess.run(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                           text=True, timeout=timeout)
        out, trace.exit = r.stdout, r.returncode
        if r.returncode != 0:
            trace.error = "exit %d: %s" % (r.returncode, (r.stderr or "").strip()[-300:])
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        trace.error = "timed out after %ds" % timeout
    except FileNotFoundError:
        trace.error = "claude is not installed"
        return trace
    trace.seconds = time.time() - start
    if keep:
        with open(keep, "w", encoding="utf-8") as f:
            f.write(out)
    parse_claude(out.splitlines(), trace, places, cwd)
    settle_limit(trace)
    return trace


# A plan's usage limit, in Claude Code's words when the subscription's allowance is spent: "usage
# limit reached", "You've hit your limit · resets 3pm" or "5-hour limit reached". Only a session's
# error is read for it, never its answer.
PLAN_LIMIT = re.compile(r"usage limit|(?:hit|reached) your (?:(?:usage|plan|weekly|session|5-hour|daily|monthly) )?limit"
                        r"|(?:weekly|5-hour|five-hour|session|daily|monthly) limit (?:reached|hit)", re.I)  # never a rate or context limit


def plan_limit(text):
    """Claude Code's words, when `text` (a session's error) says the plan's usage limit stopped it; else None."""
    if isinstance(text, str) and PLAN_LIMIT.search(text):
        return " ".join(text.split())[:300]
    return None


def settle_limit(trace):
    """Whether the plan's limit stopped the session, once its stream is read: the limit its own error names."""
    trace.limit = trace.limit or plan_limit(trace.error)
    if trace.limit and not trace.error:
        trace.error = trace.limit


def claude_version():
    try:
        r = subprocess.run(["claude", "--version"], capture_output=True, text=True, timeout=30)
        return r.stdout.strip() or None
    except (OSError, subprocess.TimeoutExpired):
        return None
