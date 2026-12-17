#!/usr/bin/env python3
"""The accounts and the providers the house launches its agents with: which login a launch uses, by name.

Every coding agent the house starts (an autonomous run, a subapp that drives agents) reads its login from a folder an
environment variable names: Claude Code `CLAUDE_CONFIG_DIR`, Codex `CODEX_HOME`. A *profile* binds a name to one such
folder; a *provider* is the tool, with its variable and the file a login leaves there; a *use* is what launches (the
runs, T3 Code), the providers it can drive and the profile it takes until the owner chooses another.

Two files, outside every repository, in `$AEVIFEX_ACCOUNTS` (default `~/.config/aevifex-agents/`):
  accounts.json  the providers, their profiles and the uses, by hand; a provider known here needs only its profiles
  chosen.json    what the owner chose for each use, written by `choose` (and by the interface's settings), never by hand

No launch ever falls back to a tool's default folder: a profile names its folder, and a folder without a login is
refused, so that a missing login stops the launch instead of spending another account.

  accounts.py list [--json]              every provider, profile and use, with its login's presence and the choice
  accounts.py env <use> [--profile P]    the shell line that binds the use's provider to its profile (`eval` it)
  accounts.py dir <use> [--profile P]    the folder alone
  accounts.py show <use> [--profile P]   `provider/profile`, a tab, its variable, a tab, its folder
  accounts.py choose <use> <provider> <profile>
  accounts.py signin <provider> <profile>  the command that signs a profile in, for the owner to run on his terminal

A login's presence is its file's existence and size; no file of a login is ever read.
Exit 0 done · 1 refused: the message says why · 2 could not run."""

import json
import os
import shlex
import sys
import tempfile
from pathlib import Path

# The providers the house knows: their variable and the file a login leaves in the folder. A provider named in
# accounts.json with another `env` or `login` overrides these; one not here needs both to be launchable.
KNOWN = {
    "claude": {"label": "Claude Code", "env": "CLAUDE_CONFIG_DIR", "login": ".credentials.json",
               "sign_in": "claude auth login"},
    "codex": {"label": "Codex", "env": "CODEX_HOME", "login": "auth.json", "sign_in": "codex login"},
}
NAME = set("abcdefghijklmnopqrstuvwxyz0123456789-_")


class Refused(Exception):
    """A request the registry cannot honour: the message says why."""


def home():
    return Path(os.environ.get("AEVIFEX_ACCOUNTS") or Path.home() / ".config" / "aevifex-agents").expanduser()


def _ok_name(s):
    return isinstance(s, str) and 0 < len(s) <= 40 and set(s) <= NAME


def load(where=None):
    """The registry as the code reads it: providers merged with KNOWN, the uses, and the choices. A missing
    accounts.json is said, never guessed."""
    where = Path(where) if where else home()
    f = where / "accounts.json"
    try:
        raw = json.loads(f.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise Refused(f"no registry of accounts at {f}: write it first (tools/accounts.py's docstring)")
    except (OSError, ValueError) as e:
        raise Refused(f"the registry at {f} cannot be read: {e}")
    providers = {}
    for pid, p in (raw.get("providers") or {}).items():
        if not _ok_name(pid) or not isinstance(p, dict):
            raise Refused(f"{f}: the provider {pid!r} is not a short lower-case name with an object")
        base = KNOWN.get(pid, {})
        profiles = {}
        for qid, q in (p.get("profiles") or {}).items():
            if not _ok_name(qid) or not isinstance(q, dict) or not isinstance(q.get("dir"), str) or not q["dir"]:
                raise Refused(f"{f}: the profile {pid}/{qid} needs a short name and its folder, `dir`")
            profiles[qid] = {"label": str(q.get("label") or qid), "dir": q["dir"], "note": str(q.get("note") or "")}
        env, login = p.get("env", base.get("env")), p.get("login", base.get("login"))
        providers[pid] = {"label": str(p.get("label") or base.get("label") or pid), "env": env or None,
                          "login": login or None, "sign_in": str(p.get("sign_in") or base.get("sign_in") or ""), "profiles": profiles, "note": str(p.get("note") or "")}
    uses = {}
    for uid, u in (raw.get("uses") or {}).items():
        if not _ok_name(uid) or not isinstance(u, dict):
            raise Refused(f"{f}: the use {uid!r} is not a short lower-case name with an object")
        can = [x for x in (u.get("providers") or []) if x in providers]
        d = u.get("default") or {}
        if d.get("provider") not in can or d.get("profile") not in providers[d["provider"]]["profiles"]:
            raise Refused(f"{f}: the use {uid}'s default must be a profile of a provider it names")
        uses[uid] = {"label": str(u.get("label") or uid), "providers": can,
                     "default": {"provider": d["provider"], "profile": d["profile"]}, "note": str(u.get("note") or "")}
    try:
        chosen = json.loads((where / "chosen.json").read_text(encoding="utf-8"))
        if not isinstance(chosen, dict):
            chosen = {}
    except (OSError, ValueError):
        chosen = {}
    return {"where": where, "providers": providers, "uses": uses, "chosen": chosen}


def folder(reg, provider, profile):
    return Path(os.path.expanduser(reg["providers"][provider]["profiles"][profile]["dir"]))


def login_state(reg, provider, profile):
    """`ready`, `no-login` (the folder or its login file absent or empty) or `unlaunchable` (the provider names no
    variable or no login file the house can bind)."""
    p = reg["providers"][provider]
    if not p["env"] or not p["login"]:
        return "unlaunchable"
    f = folder(reg, provider, profile) / p["login"]
    try:
        return "ready" if f.is_file() and f.stat().st_size > 0 else "no-login"
    except OSError:
        return "no-login"


def choice(reg, use):
    """The provider and profile a use takes: the owner's choice while it still names a profile the use can drive, else
    the use's default."""
    if use not in reg["uses"]:
        raise Refused(f"no use named {use!r}; the registry names {', '.join(sorted(reg['uses'])) or 'none'}")
    u = reg["uses"][use]
    c = reg["chosen"].get(use) or {}
    if c.get("provider") in u["providers"] and c.get("profile") in reg["providers"][c["provider"]]["profiles"]:
        return {"provider": c["provider"], "profile": c["profile"], "chosen": True}
    return {**u["default"], "chosen": False}


def resolve(reg, use, profile=None):
    """What a launch of the use binds: its provider, profile, variable and folder; refused when the profile has no
    login, so that nothing falls back to another account."""
    c = choice(reg, use)
    provider = c["provider"]
    if profile:
        hits = [p for p in reg["uses"][use]["providers"] if profile in reg["providers"][p]["profiles"]]
        if not hits:
            raise Refused(f"no profile {profile!r} of a provider the use {use} drives")
        provider = c["provider"] if c["provider"] in hits else hits[0]
    else:
        profile = c["profile"]
    state = login_state(reg, provider, profile)
    if state == "unlaunchable":
        raise Refused(f"{reg['providers'][provider]['label']} names no variable or login file the house can bind yet")
    d = folder(reg, provider, profile)
    if state != "ready":
        env = reg["providers"][provider]["env"]
        how = reg["providers"][provider]["sign_in"] or f"{provider}'s own sign-in"
        raise Refused(f"the profile {provider}/{profile} has no login in {d}; sign in there first: "
                      f"{env}={shlex.quote(str(d))} {how}")
    return {"use": use, "provider": provider, "profile": profile, "env": reg["providers"][provider]["env"],
            "dir": str(d), "chosen": c["chosen"] or bool(profile and profile != c["profile"])}


def choose(reg, use, provider, profile):
    """Writes the owner's choice for a use, through a temporary name of its own; refused for a profile the use cannot
    drive. A profile without a login may be chosen: its launches are refused until it has one."""
    if use not in reg["uses"]:
        raise Refused(f"no use named {use!r}")
    if provider not in reg["uses"][use]["providers"]:
        raise Refused(f"the use {use} does not drive {provider!r}")
    if profile not in reg["providers"][provider]["profiles"]:
        raise Refused(f"{provider} has no profile {profile!r}")
    if login_state(reg, provider, profile) == "unlaunchable":
        raise Refused(f"{reg['providers'][provider]['label']} cannot be launched by the house yet")
    chosen = dict(reg["chosen"])
    chosen[use] = {"provider": provider, "profile": profile}
    where = Path(reg["where"])
    where.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".chosen.", dir=where)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(chosen, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp, where / "chosen.json")
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    reg["chosen"] = chosen
    return chosen[use]


def view(reg):
    """The registry as a page may see it: names, labels, login states and choices; never a folder."""
    return {
        "providers": [{"id": pid, "label": p["label"], "note": p["note"],
                       "launchable": bool(p["env"] and p["login"]),
                       "profiles": [{"id": qid, "label": q["label"], "note": q["note"],
                                     "login": login_state(reg, pid, qid)} for qid, q in p["profiles"].items()]}
                      for pid, p in reg["providers"].items()],
        "uses": [{"id": uid, "label": u["label"], "note": u["note"], "providers": u["providers"],
                  "default": u["default"], "current": {k: v for k, v in choice(reg, uid).items()}}
                 for uid, u in reg["uses"].items()],
    }


def main(argv):
    args = argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if args else 2
    cmd, rest = args[0], args[1:]
    profile = None
    if "--profile" in rest:
        i = rest.index("--profile")
        if i + 1 >= len(rest):
            print("  could not run: --profile needs a name", file=sys.stderr)
            return 2
        profile = rest[i + 1]
        rest = rest[:i] + rest[i + 2:]
    if not ((cmd == "list") or (cmd in ("env", "dir", "show") and len(rest) == 1) or (cmd == "choose" and len(rest) == 3)
            or (cmd == "signin" and len(rest) == 2)):
        print(f"  could not run: unknown command {' '.join(args)!r}; see --help", file=sys.stderr)
        return 2
    try:
        reg = load()
        if cmd == "list":
            v = view(reg)
            if "--json" in rest:
                print(json.dumps(v, ensure_ascii=False, indent=2))
                return 0
            for p in v["providers"]:
                print(f"{p['id']}  {p['label']}{'' if p['launchable'] else '  (not launchable yet)'}")
                for q in p["profiles"]:
                    print(f"  {q['id']:<12} {q['login']:<12} {q['label']}")
            for u in v["uses"]:
                c = u["current"]
                print(f"use {u['id']}: {c['provider']}/{c['profile']}{' (chosen)' if c['chosen'] else ' (default)'}")
            return 0
        if cmd in ("env", "dir", "show") and len(rest) == 1:
            r = resolve(reg, rest[0], profile)
            print({"env": f"export {r['env']}={shlex.quote(r['dir'])}", "dir": r["dir"],
                   "show": f"{r['provider']}/{r['profile']}\t{r['env']}\t{r['dir']}"}[cmd])
            return 0
        if cmd == "signin":
            pv, pf = rest
            if pf not in (reg["providers"].get(pv) or {}).get("profiles", {}):
                raise Refused(f"no profile {pv}/{pf}")
            p = reg["providers"][pv]
            if not p["env"] or not p["sign_in"]:
                raise Refused(f"{p['label']} names no variable or sign-in the house knows")
            d = folder(reg, pv, pf)
            print(f"mkdir -p {shlex.quote(str(d))} && {p['env']}={shlex.quote(str(d))} {p['sign_in']}")
            return 0
        if cmd == "choose" and len(rest) == 3:
            c = choose(reg, *rest)
            print(f"  {rest[0]} now launches with {c['provider']}/{c['profile']}")
            return 0
    except Refused as e:
        print(f"  refused: {e}", file=sys.stderr)
        return 1
    print(f"  could not run: unknown command {' '.join(args)!r}; see --help", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
