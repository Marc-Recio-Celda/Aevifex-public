#!/usr/bin/env python3
"""Report a path a guard names that no longer resolves. The move does not close until this is
green (R9, 2026-10-02, retargeting `perm-paths.sh`, which checked the old colour table's paths).

    python3 tools/hooks_check.py [--workspace PATH] [--home PATH] [--selftest]

What it reads, and of each path only whether it exists:
  - the Claude Code settings files: the workspace's and the vault's `.claude/settings.json`, and
    the home folder's `~/.claude/settings.json`. Every hook's command must name a script that
    exists, `$CLAUDE_PROJECT_DIR` read as that file's project; in the home folder's settings,
    whose project is each session's, only the absolute paths count.
  - the git hooks the installers wrote, in the workspace and in the vault (`pre-commit`,
    `pre-merge-commit`): every absolute path a hook names (the gate, a check, the denylist it
    hands the gate) must exist. The denylist is never opened: only its existence is asked.
The shut places need no path: the read denials and `guard.py` find them by name.

A folder a hook tests for (`if [ -d "…/00-09_System" ]`) is a condition, not a path the hook
needs: while it does not exist, neither it nor the paths below it are asked for.

Exit 0 every path resolves · 1 a path no longer resolves · 2 could not run (no settings file
found, or no guard at all to check: a check with nothing to look at is not a pass).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

QUOTED = re.compile(r'"([^"]+)"')
TEST = re.compile(r'\[\s+-[a-zA-Z]\s+"([^"]*)"\s+\]')  # [ -d "path" ]: a condition in a hook
SCRIPT = re.compile(r"\.(py|sh)$")


def settings_paths(path, project):
    """The scripts a settings file's hook commands name: [(shown, resolved or None)]."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    found = []
    for groups in (data.get("hooks") or {}).values():
        for group in groups if isinstance(groups, list) else []:
            for hook in group.get("hooks") or [] if isinstance(group, dict) else []:
                command = hook.get("command", "") if isinstance(hook, dict) else ""
                for word in QUOTED.findall(command) or command.split():
                    if not SCRIPT.search(word):
                        continue
                    if "$CLAUDE_PROJECT_DIR" in word:
                        if project is None:
                            continue  # the home folder's: each session's own project
                        word_path = word.replace("$CLAUDE_PROJECT_DIR", project)
                    else:
                        word_path = os.path.expanduser(word)
                    found.append((word, word_path if os.path.isabs(word_path) else None))
    return found


def git_hook_paths(repo):
    """[(hook file, absolute path it names)] for the hooks the installers wrote."""
    try:
        hooks = subprocess.run(["git", "-C", repo, "rev-parse", "--git-path", "hooks"],
                               capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return []
    if not hooks:
        return []
    hooks = hooks if os.path.isabs(hooks) else os.path.join(repo, hooks)
    found = []
    for name in ("pre-commit", "pre-merge-commit"):
        path = os.path.join(hooks, name)
        if not os.path.isfile(path):
            continue
        text = open(path, encoding="utf-8", errors="replace").read()
        if "Installed by tools/install" not in text:
            continue  # a hook no installer of the house wrote
        absent = [t.replace("\\", "") for t in TEST.findall(text)]
        absent = [t.rstrip("/") for t in absent if t.startswith("/") and not os.path.exists(t)]
        for word in QUOTED.findall(TEST.sub("", text)):
            word = word.replace("\\", "")
            if any(word == t or word.startswith(t + "/") for t in absent):
                continue  # below a folder the hook only uses once it exists
            if word.startswith("/") and "$" not in word:
                found.append((path, word))
    return found


def check(workspace, home):
    # Absolute first: a relative folder would make every `$CLAUDE_PROJECT_DIR` path relative, and a
    # relative path counts as lost.
    workspace = os.path.abspath(os.path.expanduser(workspace))
    home = os.path.abspath(os.path.expanduser(home))
    settings = [(os.path.join(workspace, ".claude", "settings.json"), workspace),
                (os.path.join(workspace, "NEXUS", ".claude", "settings.json"),
                 os.path.join(workspace, "NEXUS")),
                (os.path.join(home, ".claude", "settings.json"), None)]
    present = [(p, proj) for p, proj in settings if os.path.isfile(p)]
    if not present:
        return ["could not run: no Claude Code settings file under %s or %s" % (workspace, home)], 2
    lost, seen = [], 0
    for path, project in present:
        try:
            for shown, resolved in settings_paths(path, project):
                seen += 1
                if resolved is None or not os.path.exists(resolved):
                    lost.append("%s: its hook names %s, which does not exist" % (path, resolved or shown))
        except (OSError, ValueError) as e:
            return ["could not run: %s could not be read (%s)" % (path, e)], 2
    for repo in (workspace, os.path.join(workspace, "NEXUS")):
        for hook, named in git_hook_paths(repo):
            seen += 1
            if not os.path.exists(named):
                lost.append("%s names %s, which does not exist" % (hook, named))
    if lost:
        return ["! a path a guard names no longer resolves:"] + ["    " + l for l in lost], 1
    if seen == 0:
        return ["could not run: no hook in the settings or the git hooks names a path to check"], 2
    return ["every path the guards name resolves (%d)" % seen], 0


def selftest():
    failures, ran = [], 0   # every case run, so that the total is counted
    with tempfile.TemporaryDirectory() as tmp:
        ws, home = os.path.join(tmp, "ws"), os.path.join(tmp, "home")
        os.makedirs(os.path.join(ws, ".claude", "hooks"))
        os.makedirs(os.path.join(home, ".claude"))
        open(os.path.join(ws, ".claude", "hooks", "guard.py"), "w").write("# guard\n")
        hook = 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/guard.py"'
        json.dump({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": hook}]}]}},
                  open(os.path.join(ws, ".claude", "settings.json"), "w"))
        json.dump({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command":
                  'test -f "$CLAUDE_PROJECT_DIR/.claude/hooks/guard.py" || python3 "%s"'
                  % os.path.join(ws, ".claude", "hooks", "guard.py")}]}]}},
                  open(os.path.join(home, ".claude", "settings.json"), "w"))
        lines, code = check(ws, home)
        ran += 1
        if code != 0:
            failures.append("every path present: expected 0, got %d: %s" % (code, lines))
        here = os.getcwd()
        os.chdir(ws)
        try:
            lines, code = check(".", home)
        finally:
            os.chdir(here)
        ran += 1
        if code != 0:
            failures.append("the workspace given as a relative folder: expected 0, got %d: %s" % (code, lines))
        os.remove(os.path.join(ws, ".claude", "hooks", "guard.py"))
        lines, code = check(ws, home)
        ran += 1
        if code != 1 or not any("guard.py" in l for l in lines):
            failures.append("the guard moved away: expected 1 naming it, got %d: %s" % (code, lines))
        open(os.path.join(ws, ".claude", "hooks", "guard.py"), "w").write("# guard\n")
        subprocess.run(["git", "init", "-q", ws], check=True)
        hooks = os.path.join(ws, ".git", "hooks")
        os.makedirs(hooks, exist_ok=True)
        with open(os.path.join(hooks, "pre-commit"), "w") as f:
            f.write('#!/usr/bin/env bash\n# Installed by tools/install-hooks.sh.\nbash "%s/tools/gate.sh" '
                    '--denylist "%s/gone/denylist.txt" --staged\n'
                    'if [ -d "%s/NEXUS/00-09_System" ]; then python3 "%s/tools/x.py" "%s/NEXUS/00-09_System/a.md"; fi\n'
                    % (ws, tmp, ws, ws, ws))
        os.makedirs(os.path.join(ws, "tools"))
        open(os.path.join(ws, "tools", "gate.sh"), "w").write("# gate\n")
        lines, code = check(ws, home)
        ran += 1
        if code != 1 or not any("gone/denylist.txt" in l for l in lines):
            failures.append("a git hook naming a lost denylist: expected 1, got %d: %s" % (code, lines))
        ran += 1
        if any("00-09_System" in l for l in lines):
            failures.append("a path inside the hook's own [ -d ] test was asked for: %s" % lines)
        empty = os.path.join(tmp, "empty")
        os.makedirs(os.path.join(empty, ".claude"))
        json.dump({"permissions": {"deny": []}}, open(os.path.join(empty, ".claude", "settings.json"), "w"))
        lines, code = check(empty, os.path.join(tmp, "nobody"))
        ran += 1
        if code != 2:
            failures.append("settings that wire no hook: expected 2 (nothing to check), got %d: %s"
                            % (code, lines))
        lines, code = check(os.path.join(tmp, "nothing"), os.path.join(tmp, "nobody"))
        ran += 1
        if code != 2:
            failures.append("no settings anywhere: expected 2, got %d" % code)
    print("hooks check selftest: %d passed, %d failed" % (ran - len(failures), len(failures)))
    for f in failures:
        print("  FAIL " + f)
    return 1 if failures else 0


def main():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--workspace", default=here, help="Aevifex's folder (default: this one)")
    ap.add_argument("--home", default=os.path.expanduser("~"), help="the home folder")
    ap.add_argument("--selftest", action="store_true", help="plant each fault and see it fire")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    lines, code = check(args.workspace, args.home)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
