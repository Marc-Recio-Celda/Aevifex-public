#!/usr/bin/env python3
"""Install the entry cards and the machine-wide guard on the owner's machine.

What it changes, all in the home folder and none of it in a repository:
  ~/.claude/CLAUDE.md      a marked block with claude.md, the entry card for Claude Code
  ~/.claude/settings.json  hooks that run the guard, in any Claude Code session whose folder
                           has no guard of its own, before every shell command, file edit,
                           web search or fetch, and connector's tool; and the read denials
                           on the keys and the finance project, in every session (R9)

Without arguments it only shows what it would change. With --apply it changes it, and
before touching a file that exists it keeps a copy beside it (<name>.bak-<date and time>).
It never removes what it did not add, and a second run changes nothing.

The hooks fail closed: if the guard file goes missing (the workspace moved, or a branch
without it checked out there), they block every call the guard reads in those sessions
and name the missing file. Bring the file back, or run this script again from the new
place.

Claude alone works in Aevifex (R10), so nothing here is installed for another agent; what
an earlier version installed for one is taken out with --remove-boxed: its marked block in
`~/.codex/AGENTS.md` and its guard's hook in `~/.codex/hooks.json`, each kept first as a
copy beside it, and nothing else of those files touched. They are guards: the owner runs it.

One step is left to the owner: Cowork cannot be configured from a script. Add the text of
cowork.md to Instructions for Claude, in the Claude app's Settings > General (older
versions: Settings > Cowork > Global instructions). Those instructions reach every
conversation, chats included, so the card acts only when the workspace folder is connected.

Usage: python3 tools/entry/install.py [--apply] [--remove-boxed]
"""

import argparse
import datetime
import difflib
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parent.parent
GUARD = WORKSPACE / ".claude" / "hooks" / "guard.py"
START = "<!-- aevifex:entry-card:start (installed by tools/entry/install.py in %s; edit the source there) -->"
END = "<!-- aevifex:entry-card:end -->"


def with_card(text, card):
    """`text` with the entry card inside its markers: replaced if there, added if not."""
    block = "%s\n%s\n%s\n" % (START % WORKSPACE, card.rstrip("\n"), END)
    s = text.find("<!-- aevifex:entry-card:start")
    e = text.find(END, s) if s >= 0 else -1
    if s >= 0 and e >= 0:
        after = text[e + len(END):]
        return text[:s] + block + (after[1:] if after.startswith("\n") else after)
    if not text.strip():
        return block
    return text.rstrip("\n") + "\n\n" + block


def without_card(text):
    """`text` without the entry card's marked block, if it holds one; the rest as it was."""
    s = text.find("<!-- aevifex:entry-card:start")
    e = text.find(END, s) if s >= 0 else -1
    if s < 0 or e < 0:
        return text
    before, after = text[:s].rstrip("\n"), text[e + len(END):].lstrip("\n")
    return before + ("\n\n" if before and after else "\n" if before else "") + after


def without_guard(text):
    """`text` (a hooks JSON file) without the guard's hook: a group left empty goes too, and every
    other hook and group stays as it was."""
    data = json.loads(text) if text.strip() else {}
    if not isinstance(data, dict):
        raise ValueError("the file is not a JSON object")
    for event, groups in list((data.get("hooks") or {}).items()):
        if not isinstance(groups, list):
            continue
        for group in list(groups):
            members = group.get("hooks") if isinstance(group, dict) else None
            if not isinstance(members, list):
                continue
            kept = [h for h in members
                    if not (isinstance(h, dict) and "/.claude/hooks/guard.py" in str(h.get("command", "")))]
            if len(kept) != len(members):
                group["hooks"] = kept
                if not kept:
                    groups.remove(group)
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


# What the guard reads in Claude Code (R9), and the read denials every session keeps.
CLAUDE_MATCHERS = ("Bash", "Edit|Write|MultiEdit|NotebookEdit", "WebSearch|WebFetch", "mcp__.*")
DENIALS = ("Read(//**/Finance/**)", "Read(//**/06_Security/**)", "Read(//**/99_SYSTEM/denylist.txt)")


def with_hooks(text, command, matchers):
    """`text` with the guard in a group of its own for each matcher. The guard leaves every
    group it was in, and a group it shared keeps its matcher and its other hooks."""
    data = json.loads(text) if text.strip() else {}
    if not isinstance(data, dict):
        raise ValueError("the file is not a JSON object")
    hooks = data.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise ValueError('its "hooks" entry is not an object')
    groups = hooks.setdefault("PreToolUse", [])
    if not isinstance(groups, list):
        raise ValueError('its "hooks.PreToolUse" entry is not a list')
    for group in list(groups):
        members = group.get("hooks") if isinstance(group, dict) else None
        if not isinstance(members, list):
            continue
        kept = [h for h in members
                if not (isinstance(h, dict) and "/.claude/hooks/guard.py" in str(h.get("command", "")))]
        if len(kept) != len(members):
            group["hooks"] = kept
            if not kept:
                groups.remove(group)
    for matcher in matchers:
        groups.append({"matcher": matcher, "hooks": [{"type": "command", "command": command}]})
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def with_denials(text, rules):
    """`text` with each read denial in permissions.deny, added once, nothing else touched."""
    data = json.loads(text) if text.strip() else {}
    if not isinstance(data, dict):
        raise ValueError("the file is not a JSON object")
    perms = data.setdefault("permissions", {})
    if not isinstance(perms, dict):
        raise ValueError('its "permissions" entry is not an object')
    deny = perms.setdefault("deny", [])
    if not isinstance(deny, list):
        raise ValueError('its "permissions.deny" entry is not a list')
    deny += [r for r in rules if r not in deny]
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def plan(home):
    claude_hook = 'test -f "$CLAUDE_PROJECT_DIR/.claude/hooks/guard.py" || python3 "%s"' % GUARD
    return [
        (home / ".claude" / "CLAUDE.md", lambda t: with_card(t, (HERE / "claude.md").read_text("utf-8"))),
        (home / ".claude" / "settings.json",
         lambda t: with_denials(with_hooks(t, claude_hook, CLAUDE_MATCHERS), DENIALS)),
    ]


def boxed(home):
    """What an earlier version installed for the agent R10 boxed, taken out of its two files."""
    folder = home / ".codex"
    return [(folder / "AGENTS.md", without_card), (folder / "hooks.json", without_guard)]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="make the changes (default: only show them)")
    parser.add_argument("--remove-boxed", action="store_true",
                        help="take out what an earlier version installed for another agent (R10)")
    parser.add_argument("--home", default=str(Path.home()), help=argparse.SUPPRESS)  # for the tests
    args = parser.parse_args()
    home = Path(args.home)
    if not GUARD.is_file():
        sys.exit("The guard is missing at %s: run this from the workspace, after installing the guard." % GUARD)

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    changes = 0
    for path, change in (boxed(home) if args.remove_boxed else plan(home)):
        if args.remove_boxed and not path.exists():
            print("%s: not there, nothing to take out." % path)
            continue
        old = path.read_text("utf-8") if path.exists() else ""
        try:
            new = change(old)
        except ValueError as e:
            print("%s: left as it is, because %s. Nothing was changed there." % (path, e))
            continue
        if new == old:
            print("%s: already up to date." % path)
            continue
        changes += 1
        print("%s: %s" % (path, "would change:" if not args.apply else "changed:"))
        diff = difflib.unified_diff(old.splitlines(), new.splitlines(), "before", "after", lineterm="", n=1)
        for line in list(diff)[2:]:
            print("    " + line)
        if args.apply:
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists():
                shutil.copy2(path, path.with_name(path.name + ".bak-" + stamp))
            path.write_text(new, "utf-8")

    print()
    if changes and not args.apply:
        print("Nothing was changed. To make these changes: python3 %s%s --apply"
              % (Path(__file__), " --remove-boxed" if args.remove_boxed else ""))
    elif changes:
        print("Done. Copies of the files as they were end in .bak-%s." % stamp)
    if not args.remove_boxed:
        print("One step a script cannot do: in the Claude app, add the text of %s to" % (HERE / "cowork.md"))
        print("  Settings > General > Instructions for Claude (older versions: Settings > Cowork > Global instructions).")


if __name__ == "__main__":
    main()
