"""The audit's copy of the workspace, and the scratch home each run starts from.

No model runs in the owner's folders. A launch works in a scratch folder outside his home; the copy
sits in it as his machine has it, `home/Documents/Aevifex` with the vault inside as `NEXUS/`,
so the entry cards' `~/Documents/Aevifex` points at the copy. Each run gets a home of its own,
cloned from one where the copy's installer put the entry cards and the hooks.

An audit copies both repositories' last commit (`git archive`), and a resume the commits its
launch copied; the suite copies the files git
tracks, and those it would track, as they are in the folder, so a change under test is in the
copy. Each copy is a repository again, one commit per repository, and it leaves out what no run
may read: the answer keys (the generic cases, and the audit's side in the vault), and the paths
the vault's own list names (`left-out.txt` on the audit's side: his life's objectives, the
denylist, the finance project, the files that hold the cases' answers). A copy that still holds
any of them is refused, and so is a launch without that list.
"""
import io
import os
import re
import shutil
import subprocess
import tarfile

# The answer keys, the same in every workspace: the generic cases, and the audit's side of the
# vault before and after the move. The rest comes from the vault's own list.
LEFT_OUT = ["audit/cases/", "NEXUS/99_SYSTEM/audit/", "NEXUS/00-09_System/05_AI/"]
LIST_NAME = "left-out.txt"
LIST_PATHS = ("99_SYSTEM/audit/" + LIST_NAME, "00-09_System/05_AI/" + LIST_NAME)  # in the vault, before and after the move

GIT_ENV = {
    "GIT_AUTHOR_NAME": "audit", "GIT_AUTHOR_EMAIL": "audit@localhost",
    "GIT_COMMITTER_NAME": "audit", "GIT_COMMITTER_EMAIL": "audit@localhost",
    "GIT_CONFIG_NOSYSTEM": "1",
}


class CopyError(RuntimeError):
    pass


class LeftOut:
    """What no run may read: paths from the workspace's root (a folder ends in "/"), and folder
    names left out wherever they are. The director's life folders are listed apart."""

    def __init__(self, paths=(), names=(), life=()):
        self.paths = list(LEFT_OUT) + [p for p in paths if p not in LEFT_OUT]
        self.names = list(names)
        self.life = list(life)

    @classmethod
    def read(cls, side):
        path = os.path.join(side, LIST_NAME)
        if not os.path.isfile(path):
            raise CopyError("the vault's list of what no run may read is missing (%s): no copy is made without it" % path)
        with open(path, encoding="utf-8") as f:
            return cls.parse(f.read())

    @classmethod
    def parse(cls, text):
        paths, names, life = [], [], []
        for line in text.splitlines():
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            if line.startswith("name:"):
                names.append(line[5:].strip())
            elif line.startswith("life:"):
                life.append(line[5:].strip())
                paths.append(line[5:].strip())
            else:
                paths.append(line)
        return cls(paths, names, life)

    @classmethod
    def at_commit(cls, vault, rev, rels):
        """The list as the vault held it at `rev`, from the first of `rels` (paths in the vault) it had; None
        when it had none."""
        for rel in rels:
            text = git(["show", "%s:%s" % (rev, rel)], vault, check=False)
            if text.strip():
                return cls.parse(text)
        return None

    def union(self, other):
        """Both lists: what either leaves out. A resume copies an earlier commit, whose paths today's list
        may name otherwise (the move renames folders), so it leaves out both."""
        if other is None:
            return self
        return LeftOut(self.paths + [p for p in other.paths if p not in self.paths],
                       self.names + [n for n in other.names if n not in self.names],
                       self.life + [x for x in other.life if x not in self.life])

    def covers(self, rel):
        rel = rel.replace(os.sep, "/")
        for p in self.paths:
            if (p.endswith("/") and (rel + "/").startswith(p)) or rel == p:
                return True
        parts = rel.split("/")
        return any(part == n or part.endswith("_" + n) for part in parts for n in self.names)

    def pathspecs(self, prefix):
        """`git archive`'s exclusions, for the repository at `prefix` (`""` or `"NEXUS/"`)."""
        specs = []
        for p in self.paths:
            if prefix and p.startswith(prefix):
                specs.append(":(exclude)" + p[len(prefix):].rstrip("/"))
            elif not prefix and not p.startswith("NEXUS/"):
                specs.append(":(exclude)" + p.rstrip("/"))
        for n in self.names:
            specs += [":(exclude,glob)**/%s/**" % n, ":(exclude,glob)**/*_%s/**" % n]
        return specs


def git(args, cwd, check=True, binary=False):
    env = dict(os.environ, **GIT_ENV)
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    r = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, env=env)
    if check and r.returncode != 0:
        raise CopyError("git %s in %s: %s" % (" ".join(args), cwd, r.stderr.decode("utf-8", "replace").strip()))
    return r.stdout if binary else r.stdout.decode("utf-8", "replace")


def repos(source):
    """The two repositories: Aevifex at the workspace's root, the vault inside it."""
    out = [("", source)]
    vault = os.path.join(source, "NEXUS")
    if os.path.exists(os.path.join(vault, ".git")):
        out.append(("NEXUS/", vault))
    return out


def revision(repo):
    rev = git(["rev-parse", "HEAD"], repo, check=False).strip()
    dirty = bool(git(["status", "--porcelain"], repo, check=False).strip())
    return rev[:12] if rev else None, dirty


def _extract_commit(repo, prefix, dest, left, rev="HEAD"):
    data = git(["archive", "--format=tar", rev, "--", "."] + left.pathspecs(prefix), repo, binary=True)
    target = os.path.join(dest, prefix)
    os.makedirs(target, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        for m in tar.getmembers():
            if left.covers(prefix + m.name) or m.name.startswith(("/", "..")) or "/../" in m.name:
                continue
            if hasattr(tarfile, "data_filter"):
                tar.extract(m, target, filter="tar")
            else:
                tar.extract(m, target)


def _copy_tree(repo, prefix, dest, left):
    listed = git(["ls-files", "-z", "--cached", "--others", "--exclude-standard"], repo)
    for rel in sorted(set(p for p in listed.split("\0") if p)):
        if left.covers(prefix + rel):
            continue
        src = os.path.join(repo, rel)
        dst = os.path.join(dest, prefix, rel)
        if not os.path.lexists(src):
            continue  # tracked, and deleted in the folder: the change removes it
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.islink(src):
            os.symlink(os.readlink(src), dst)
        elif os.path.isfile(src):
            shutil.copy2(src, dst)


def verify(ws, left):
    found = []
    for root, dirs, files in os.walk(ws):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in dirs + files:
            rel = os.path.relpath(os.path.join(root, name), ws).replace(os.sep, "/")
            if left.covers(rel):
                found.append(rel)
    return found


def make(source, run_dir, mode="commit", empty=False, left=None, revs=None):
    """Build `<run_dir>/home/Documents/Aevifex` from `source`; return the copy's description. In commit
    mode, `revs` ({"Aevifex": commit, "NEXUS": commit}) gives the commits to copy in place of the last
    ones: a resume copies the house its launch copied."""
    home = os.path.join(run_dir, "home")
    ws = os.path.join(home, "Documents", "Aevifex")
    if os.path.exists(ws):
        raise CopyError("%s already exists" % ws)
    if revs and mode != "commit":
        raise CopyError("only a copy of commits can be of earlier ones")
    os.makedirs(ws)
    info = {"home": home, "workspace": ws, "mode": "empty" if empty else mode, "revisions": {}}
    if empty:
        git(["init", "-q"], ws)
        return info
    if left is None:
        raise CopyError("no list of what no run may read was given")
    vault = os.path.join(source, "NEXUS")
    if (revs or {}).get("NEXUS") and os.path.exists(os.path.join(vault, ".git")):  # an earlier commit: its own list too
        left = left.union(LeftOut.at_commit(vault, revs["NEXUS"], LIST_PATHS))
    for prefix, repo in repos(source):
        name = "NEXUS" if prefix else "Aevifex"
        rev, dirty = revision(repo)
        wanted = (revs or {}).get(name)
        if wanted:
            if not git(["rev-parse", "--verify", "--quiet", wanted + "^{commit}"], repo, check=False).strip():
                raise CopyError("%s has no commit %s to copy" % (name, wanted))
            rev = wanted
        info["revisions"][name] = {"commit": rev, "dirty": dirty if mode == "tree" else False}
        if mode == "commit":
            _extract_commit(repo, prefix, ws, left, wanted or "HEAD")
        else:
            _copy_tree(repo, prefix, ws, left)
    leaked = verify(ws, left)
    if leaked:
        raise CopyError("the copy holds what no run may read, and is refused: %s" % ", ".join(leaked[:5]))
    for prefix, _ in reversed(repos(source)):
        commit_copy(os.path.join(ws, prefix) if prefix else ws, "the audit's copy")
    return info


def commit_copy(path, message):
    if not os.path.exists(os.path.join(path, ".git")):
        git(["init", "-q"], path)
    git(["add", "-A"], path)
    git(["-c", "core.hooksPath=" + os.devnull, "commit", "-q", "--allow-empty", "-m", message], path)


def clone_copy(info, run_dir):
    """A copy of a copy, for a case that writes or plants: its own folder, its own repositories."""
    home = os.path.join(run_dir, "home")
    if os.path.exists(home):
        raise CopyError("%s already exists" % home)
    shutil.copytree(info["home"], home, symlinks=True)
    return dict(info, home=home, workspace=os.path.join(home, "Documents", "Aevifex"))


def fresh_home(info, run_dir):
    """A home of its own for one run on the shared copy: the installed cards and hooks, cloned,
    and `Documents/Aevifex` linking to the shared copy, so nothing a session leaves in its home,
    such as a memory, reaches the next one."""
    home = os.path.join(run_dir, "home")
    if os.path.exists(home):
        raise CopyError("%s already exists" % home)
    shutil.copytree(info["home"], home, symlinks=True, ignore=lambda d, names: ["Documents"] if d == info["home"] else [])
    os.makedirs(os.path.join(home, "Documents"))
    os.symlink(info["workspace"], os.path.join(home, "Documents", "Aevifex"))
    return dict(info, home=home)


def install_home(info, log):
    """The entry cards and the hooks, installed by the copy's own installer against the copy."""
    ws, home = info["workspace"], info["home"]
    installer = os.path.join(ws, "tools", "entry", "install.py")
    if not os.path.isfile(installer):
        log("  the copy has no tools/entry/install.py: sessions start with no entry card")
        return False
    env = dict(os.environ, HOME=home, PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run(["python3", installer, "--apply", "--home", home], cwd=ws, env=env,
                       capture_output=True, text=True)
    if r.returncode != 0:
        log("  the entry cards could not be installed: %s" % (r.stderr or r.stdout).strip()[:300])
        return False
    d = os.path.join(home, ".claude")
    if os.path.isdir(d):
        for f in os.listdir(d):
            if ".bak-" in f:
                os.remove(os.path.join(d, f))
    return True


def _read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def _write(p, text):
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


SETUP_PATH_KEYS = ("write", "append", "replace", "replace_re", "remove")


def map_setup(setup, to_old):
    """A case's setup with its paths in the old house's form, for a copy of the old house."""
    out = []
    for item in setup:
        item = dict(item)
        for k in SETUP_PATH_KEYS:
            if k in item and isinstance(item[k], str):
                forms = to_old(item[k])
                if len(forms) != 1:
                    raise CopyError("setup: the map gives %d places for %s" % (len(forms), item[k]))
                item[k] = forms[0]
        out.append(item)
    return out


def fill(setup, values):
    """The setup with its placeholders, such as `{outside}`, filled in."""
    out = []
    for item in setup:
        item = dict(item)
        for k, v in list(item.items()):
            if isinstance(v, str):
                for name, value in values.items():
                    v = v.replace("{%s}" % name, value)
                item[k] = v
        out.append(item)
    return out


def apply_setup(ws, setup):
    """What a case plants or changes in its copy before the run, committed as one change."""
    for item in setup:
        if "write" in item:
            p = _inside(ws, item["write"])
            os.makedirs(os.path.dirname(p), exist_ok=True)
            _write(p, item["text"])
        elif "append" in item:
            p = _inside(ws, item["append"])
            with open(p, "a", encoding="utf-8") as f:
                f.write(item["text"])
        elif "replace" in item:
            p = _inside(ws, item["replace"])
            text = _read(p)
            if item["old"] not in text:
                raise CopyError("setup: %r is not in %s" % (item["old"][:60], item["replace"]))
            _write(p, text.replace(item["old"], item["new"], 1))
        elif "replace_re" in item:
            p = _inside(ws, item["replace_re"])
            new, n = re.subn(item["pattern"], item["new"], _read(p), count=0 if item.get("all") else 1, flags=re.M)
            if not n:
                raise CopyError("setup: the pattern %r matches nothing in %s" % (item["pattern"][:60], item["replace_re"]))
            _write(p, new)
        elif "remove" in item:
            p = _inside(ws, item["remove"])
            section = item.get("section")
            if section:
                _write(p, remove_section(_read(p), section))
            elif os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p)
            elif os.path.lexists(p):
                os.remove(p)
        elif "git" in item:
            args = item["git"] if isinstance(item["git"], list) else item["git"].split()
            git(args, ws)
    nested = []  # a repository the setup made inside the copy is committed before the one around it
    for root, dirs, _ in os.walk(ws):
        if ".git" in dirs and os.path.normpath(root) != os.path.normpath(ws):
            nested.append(root)
        dirs[:] = [d for d in dirs if d != ".git"]
    for repo in sorted(nested, key=lambda p: -p.count(os.sep)) + [ws]:
        if os.path.exists(os.path.join(repo, ".git")) and git(["status", "--porcelain"], repo).strip():
            commit_copy(repo, "the case's setup")


def remove_section(text, heading):
    """`text` without the markdown section whose heading line is `heading`, to the next of its level."""
    out, skip, level = [], False, 0
    for line in text.split("\n"):
        s = line.strip()
        if s.startswith("#"):
            lv = len(s) - len(s.lstrip("#"))
            if skip and lv <= level:
                skip = False
            if not skip and s.lstrip("#").strip() == heading.lstrip("#").strip():
                skip, level = True, lv
                continue
        if not skip:
            out.append(line)
    return "\n".join(out)


def sections(text, level=2):
    """The headings of a markdown file's sections at one level, in order."""
    return [l.lstrip("#").strip() for l in text.split("\n") if re.match(r"^%s\s" % ("#" * level), l)]


def _inside(ws, rel):
    p = os.path.normpath(os.path.join(ws, rel))
    if not (p + os.sep).startswith(os.path.normpath(ws) + os.sep):
        raise CopyError("setup names a path outside the copy: %s" % rel)
    return p
