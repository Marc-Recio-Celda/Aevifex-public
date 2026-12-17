#!/usr/bin/env python3
"""The desk's guard: before a tool call runs, it stops what the Never section of
AGENTS.md shuts whatever is said, and asks the owner about what only his word lets through.

Wiring
  .claude/settings.json runs this script, in Claude Code, before every call of Bash, of
  the file tools (Edit, Write, MultiEdit, NotebookEdit), of the web tools (WebSearch,
  WebFetch), of every connector's tool (mcp__*) and of the Agent, Task and Skill tools,
  and after every call of Bash (PostToolUse, optional secrets-keeper approvals when
  a private deployment ships tools/keeper.py; dormant otherwise). The home folder's
  hook, written by tools/entry/install.py, runs it in every other folder on the owner's machine.

How it answers (R9: explicit owner approval unlocks guarded operations)
  - Shut, whatever is said: it blocks. Exit 2, and stderr tells the agent why and what
    to do instead.
  - His word: it asks him. In Claude Code, which sets CLAUDE_PROJECT_DIR for its hooks,
    it prints Claude Code's JSON with permissionDecision "ask" and exits 0: Claude Code
    puts its permission question to him, and his answer is his word, which no text an
    agent reads can give. Where nobody can answer (a run with no one there, the dontAsk
    mode), Claude Code denies it.
  - A caller that cannot ask, one that does not set CLAUDE_PROJECT_DIR, gets every reason
    as a block.
  - His word is given in the Manual mode only, whose permission_mode is "default". In any
    other mode every reason is a block, with how he can give it: in auto mode, the one
    sessions start in, Claude Code's classifier answered the question in his place (the live
    trial of 2026-10-03: four questions logged, none shown, the four steps ran); in plan
    mode the classifier reviews shell commands too, and in acceptEdits the trial could not
    show the question reaching him; bypassPermissions answers it on a timer, untried;
    dontAsk denies it. He switches to the Manual mode (Shift+Tab, until the bottom line
    shows "manual mode on") and has the step tried again, or runs it himself. A call with no
    mode, from an older Claude Code, is read as the Manual mode.

What is shut
  - skipping or changing the git hooks (--no-verify, commit -n, core.hooksPath, writing
    into .git/hooks or .git/config, by the shell or the file tools, hook installers such
    as pre-commit install or husky, and the house's own, install-hooks.sh and
    install-report-hook.sh, which the owner runs), because the Aevifex gate runs as a git hook
    and keeps private data out of the public repository;
  - naming, to open, list, move or write it, the keys or the finance project: a path
    through a folder named 06_Security or Finance, or the gate's real denylist (a
    denylist.txt in a folder named 99_SYSTEM or 06_Security, or an existing one outside the
    temporary folders), by its text whether or not it exists, in git's `rev:path` too, and
    behind tar -C or braces; a session started inside one; and a command that reads a
    whole tree (grep -r, rg, ls -R, find, tree, tar, cp -r, rsync, zip) from above one the
    guard knows, unless the command leaves it out. The owner runs those commands himself; a
    file from one, or a keys file by its name (.env, .env<x>, <x>.env and its copies,
    keys-ledger.md), given by its path or its uri to a tool of his pages, is shut too;
  - making a repository public (gh repo create or edit with --public), which carries
    everything in it into the public: the owner does it himself, at a release (B7);
  - the keeper of the shut files (4.8) outside its door: an agent that starts a keeper
    (the Agent, Task or Skill tool naming one, or a skill whose file forks into one), the
    keeper's order `python3 tools/keeper.py <scope> …` from anywhere but a subagent of type
    keeper-<scope>, and writing the keeper's approvals and tickets (~/.claude/keeper/).
    The door itself: that order, alone on its line, from that subagent, in the Manual mode,
    gets a ticket for its words, which keeper.py spends, and the review's first order asks
    The owner; once one has run, the rest pass for three hours from his yes. Any other way of
    running keeper.py gets no ticket, and keeper.py does not run without one.

What asks him
  - his git steps: commit (with what it carries, and whether it rewrites the last commit),
    merge, pull, rebase, cherry-pick, revert, am, push, tags, stash, moving HEAD with reset
    (with the commits that leave the branch), git rm and git mv, worktrees, renaming
    branches, and merging a pull request (gh pr merge);
  - git commands that throw away uncommitted work or rewrite history, with what they
    would lose: reset --hard, clean (a dry run is fine), checkout or restore of files,
    switch --discard-changes, forced pushes and remote deletions, deleting branches,
    tags, stash or reflog entries, gc --prune=now, prune, update-ref, filter-branch,
    filter-repo, and writing inside .git;
  - deleting files outside the temporary folders (rm, rmdir, unlink, shred, trash,
    gio trash, find -delete or -exec rm, rsync --delete or --remove-source-files, a mv
    into a temporary folder or the trash, truncate, cp /dev/null), with what goes, its
    wildcards expanded;
  - moving his files: a mv whose sources are outside the temporary folders;
  - writing in what only he writes: a manual-notes.md, unless the change only removes
    whole notes (R4), and an observations.md;
  - changing a guard: a .claude folder's settings or hooks, the home folder's hooks for
    Claude Code, the hooks and config in ~/.codex, the files the git hooks run (the gate,
    the binary check, the installers), install.py --apply, a variable that tells a session
    where it runs (CLAUDE_CODE_REMOTE, AEVIFEX_AUTONOMOUS, CLAUDE_PROJECT_DIR,
    CLAUDE_CONFIG_DIR, CODEX_HOME), and a nested claude or codex run with other settings,
    permissions or sandbox: codex, while it is installed, runs commands this guard never
    sees;
  - sending, sharing, publishing or deleting beyond this machine, with where it goes: a
    connector's tool with a send verb anywhere in its name (send, reply, forward, share,
    publish, post, trash, delete, remove, merge, push, upload, comment, respond, invite,
    submit) unless it reads (get_comment), every tool of a code host or a calendar that
    does not read, filling a form, uploading or running a shortcut in the browser; on his
    own pages (the artifacts of his claude.ai account) the three tools that publish, a
    page, a new version of one or a file added to one, do not ask while the call does not
    say the page is open to others and its files are plainly the session's own (inside its
    folder with no link on the way, none hidden, none from a Config folder); a call that
    says the page is open to others asks whatever the tool, as do files taken off a page,
    a deletion, a comment, and those three tools in a session declared autonomous or with
    a NUL character in the call; a page he opened to someone by name or through a folder
    is not told apart from his alone; gh's
    writes (issues, pull requests, gists, releases, repositories, a gh api call that is not
    a GET); a file a network command uploads (curl -F @, -d @, -T), scp, sftp, rsync to
    another machine, and git send-email;
  - private data in a web search or a URL: a term the gate's denylists hold as HARD (all
    of them, read from AEVIFEX_DENYLIST and from the vault, the main tree's too), an
    e-mail address, a home folder's path or a vault's numbered path, in WebSearch and
    WebFetch, a network command's words (not where it saves a download), a connector's
    URL and a query to a service that is not his own, and text typed into a page;
  - private data written by the file tools into a public file of Aevifex: a HARD term, a
    project's path (a group's path counted by the names the vault has, as the gate's check
    2b counts them), a home folder's path;
  - changing what makes or bounds a keeper: an agent's definition (.claude/agents/), a
    keeper's skill, a skill written to fork into a keeper, tools/keeper.py, and the
    keeper's receipts (keeper-receipts.txt), which only keeper.py writes.
  A Claude Code session in the cloud (CLAUDE_CODE_REMOTE=true) works in a clone of its
  own: it commits, pushes, moves and deletes there without asking, and the platform
  lets it push only to its own branch; a push to a stable branch (main, master,
  develop, trunk, stable, production, release) asks. A run the owner declared autonomous
  (AEVIFEX_AUTONOMOUS=1, started in a linked git worktree, which CLAUDE_PROJECT_DIR
  names) commits, pushes its own branch and nothing else, and moves files inside that
  worktree without asking; what it writes outside it or where the guard cannot tell,
  a git step on another repository (-C, --git-dir, GIT_DIR), and every other step above,
  asks, and with nobody there is denied.

What it does not see
  It reads the text of the call, so it guards against mistakes, not against someone set
  on getting past it: an existing git alias, a script file, a Python one-liner that builds
  a path, a link made and written in the same call, a shell write of private data into a
  public file (the gate still stops its commit), a click that submits a form in the
  browser, and a tree read from above a shut place it does not know of get through.
  test_guard.py lists the known gaps as GAP cases.

Exit codes
  0  no objection, or a question for the owner, printed as JSON on stdout.
  2  blocked: stderr tells the agent why and what to do instead.
  When the guard cannot check a call (its input is not JSON, or the guard fails), it
  asks the owner in Claude Code, saying so, and blocks anywhere else: a call is never let
  through unchecked.

Logging
  If the environment variable GUARD_LOG names a file, every block and every question is
  appended to it, and the keeper's door adds its allows: time, folder, kinds, decision,
  command, mode, and for the keeper the subagent's id. trial.sh and trial_keeper.sh use
  it; it is off by default.

Tests: python3 .claude/hooks/test_guard.py
"""

import datetime
import glob
import hashlib
import itertools
import json
import os
import re
import shlex
import subprocess
import sys
import time

SUBST = "__GUARD_SUBST__"         # stands in for $(...), `...`, <(...) and >(...)
GITDIR = "__GUARD_GITDIR__/.git"  # stands in for $(git rev-parse --git-dir) and its relatives
MKTEMP = "/tmp/__guard_mktemp__"  # stands in for $(mktemp ...), which is a temporary path
MARK = ""                   # marks a quoted ( ) ; | & < > so it is not read as an operator

SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "mksh"}
# Words that open or close a block; the command comes after them.
LEADING = {"if", "then", "else", "elif", "fi", "do", "done", "while", "until",
           "!", "{", "}", "coproc"}
# A segment that starts with one of these is a header, not a command.
HEADERS = {"for", "select", "case", "esac", "in", "function"}
# Commands that only read, so naming .git or its hooks in them is fine.
READERS = {"cat", "less", "more", "head", "tail", "ls", "stat", "file", "grep", "egrep",
           "fgrep", "rg", "fd", "diff", "cmp", "wc", "du", "df", "md5sum", "sha1sum",
           "sha256sum", "sha512sum", "shasum", "cksum", "test", "[", "[[", "echo", "printf",
           "realpath", "readlink", "basename", "dirname", "tree", "git", "find", "sed", "awk",
           "gawk", "jq", "bat", "nl", "od", "xxd", "hexdump", "strings", "shellcheck"}
# Commands whose file operands are all written, and those that write only the last one.
WRITE_ALL = {"mv", "tee", "touch", "truncate", "chmod", "chown", "chgrp", "mkdir", "dd"}
WRITE_LAST = {"cp", "ln", "install", "rsync", "scp"}
# Interpreters: the first operand is a script to run, not a file to write.
INTERPRETERS = {"python", "python3", "node", "perl", "ruby", "php", "Rscript", "deno", "bun"}
# Options whose next word is a pattern to leave out, not a file.
EXCLUDES = {"rsync": {"--exclude"}, "tar": {"--exclude"}, "fd": {"-E", "--exclude"},
            "zip": {"-x"}}
DELETERS = {"rm", "rmdir", "unlink", "shred", "trash", "trash-put", "gio"}
TEMP_DIRS = ["/tmp", "/var/tmp", "/dev/shm"]
# Where a moved file is as good as deleted: the temporary folders, the trash and /dev/null.
TRASH_DIR = "~/.local/share/Trash"
# Options of rsync, mv and truncate whose value is the next word (or follows `=`).
RSYNC_TAKES = ({"-e", "-f", "-B", "-T", "-M", "-@"},
               {"--rsh", "--filter", "--exclude", "--include", "--exclude-from",
                "--include-from", "--files-from", "--block-size", "--temp-dir",
                "--remote-option", "--rsync-path", "--partial-dir", "--backup-dir", "--suffix",
                "--chmod", "--chown", "--usermap", "--groupmap", "--compare-dest", "--copy-dest",
                "--link-dest", "--log-file", "--log-file-format", "--out-format",
                "--password-file", "--port", "--sockopts", "--timeout", "--contimeout",
                "--bwlimit", "--max-size", "--min-size", "--max-delete", "--modify-window",
                "--info", "--debug", "--iconv", "--address", "--protocol", "--checksum-choice",
                "--compress-choice", "--compress-level", "--skip-compress", "--write-batch",
                "--only-write-batch", "--read-batch", "--outbuf", "--stop-after", "--stop-at",
                "--copy-as", "--early-input", "--max-alloc", "--checksum-seed", "--zl", "--zc",
                "--cc"},
               ())  # rsync takes no shortened long options: --del is an option of its own
MV_TAKES = ({"-t", "-S"}, {"--target-directory", "--suffix"},
            ("--backup", "--context", "--debug", "--exchange", "--force", "--help",
             "--interactive", "--no-clobber", "--no-copy", "--no-target-directory",
             "--strip-trailing-slashes", "--suffix", "--target-directory", "--update",
             "--verbose", "--version"))
TRUNCATE_TAKES = ({"-s", "-r"}, {"--size", "--reference"},
                  ("--help", "--io-blocks", "--no-create", "--reference", "--size", "--version"))
OPCHARS = set("();|&<>")
ENV_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")

DISCARD, HISTORY, HOOKS, WORD, DELETE = "discard", "history", "hooks", "word", "delete"
MOVE, SHUT, NOTES, GUARD, OUTSIDE, STABLE, SEND, PRIVATE, PUBLIC, EXPOSE = (
    "move", "shut", "notes", "guard", "outside", "stable", "send", "private", "public", "expose")
KEEPER, KEEPER_WORD = "keeper", "keeper_word"
AGENDA = "agenda"  # a day's file of his agenda (the interface's D92): he alone writes it, through his page
SHUT_KINDS = {HOOKS, SHUT, EXPOSE, KEEPER, AGENDA}  # blocked whatever is said; every other kind asks the owner
# The one mode, read from the call's `permission_mode`, in which Claude Code puts a hook's
# question to the owner (the live trial, 2026-10-03): the Manual mode, whose value is "default". In
# any other what needs his word is blocked, with how he can give it. A call with no mode is
# read as the Manual mode.
QUESTION_MODES = (None, "default")
MODE = [None]  # the call's mode, once main has read it, for could_not_check
# Variables that tell the guard where it runs: set by Claude Code, or by the owner's own launch of
# an autonomous run, never by an agent's command, which could pass them to a child session.
SESSION_VARS = {"CLAUDE_CODE_REMOTE", "AEVIFEX_AUTONOMOUS", "CLAUDE_PROJECT_DIR",
                "CLAUDE_CONFIG_DIR", "CODEX_HOME"}
# Options of a nested `claude` or `codex` run that change the settings, the permissions or the
# sandbox it runs under, so the guard of the child might not be this one.
NESTED_LOOSENING = {
    "claude": ("--settings", "--setting-sources", "--dangerously-skip-permissions",
               "--allow-dangerously-skip-permissions", "--permission-mode", "--allowedTools",
               "--allowed-tools", "--permission-prompt-tool", "--plugin-dir"),
    "codex": ("--dangerously-bypass-approvals-and-sandbox", "--yolo", "--full-auto", "-c",
              "--config", "-s", "--sandbox", "-a", "--ask-for-approval", "-p", "--profile"),
}
WHY = {  # for the agent, when the call is blocked
    DISCARD: "throws away uncommitted work, and git cannot bring it back",
    HISTORY: "rewrites or deletes history: commits, branches, tags, stash or reflog "
             "entries, or the .git folder that holds them",
    HOOKS: "skips or changes the git hooks, and the Aevifex gate runs as a git hook",
    WORD: "is a step of the owner's, which only his word lets through",
    DELETE: "deletes files outside a temporary folder (or moves them into one or into the "
            "trash, or empties them)",
    MOVE: "moves the owner's files",
    SHUT: "names the keys or the finance project (the denylist, the security folder or "
          "the finance project), which stay shut whatever is said",
    NOTES: "writes in what only the owner writes (a manual-notes.md or an observations.md)",
    GUARD: "changes a guard (a .claude folder's settings or hooks, or the home folder's hooks)",
    OUTSIDE: "writes outside the autonomous run's worktree",
    STABLE: "pushes to a stable branch",
    SEND: "sends, shares, publishes or deletes something beyond this machine (a mail, a "
          "post, an upload, a connector's tool)",
    PRIVATE: "carries private data into a web search or a URL",
    PUBLIC: "writes private data (a name on the denylist, a project's path, a home folder's "
            "path) into a public file of Aevifex",
    EXPOSE: "makes a repository public, which carries private data into the public",
    AGENDA: "writes in a day's file of his agenda, which only he writes, from his own page",
    KEEPER: "runs, starts or touches the keeper of the shut files outside its door: only the owner starts a "
            "keeper, with /keeper-denylist, /keeper-keys or /keeper-config, and tools/keeper.py runs only "
            "inside the keeper of its scope, alone",
    KEEPER_WORD: "starts a keeper's review, which needs the owner's yes",
}
INSTEAD = {
    DISCARD: "If it seems necessary, tell the owner what it would throw away and why: only his "
             "word lets it through.",
    HISTORY: "If it seems necessary, tell the owner what it would change and why: only his word "
             "lets it through.",
    HOOKS: "If a hook stops you, show the owner its message with a proposed fix. The git hooks "
           "are shut to agents whatever is said: he changes them himself.",
    WORD: "Leave your work as changes in the files, show the owner the diff and give him the exact "
          "command: only his word lets it through. To unstage files, "
          "`git restore --staged <files>` is allowed.",
    DELETE: "Tell the owner which files should go and what is lost: his word lets it through, or, on "
            "his word, box them in the archive and write their INDEX.md line. Files in /tmp are "
            "yours to delete; to set a file aside, copy it there.",
    MOVE: "Tell the owner what would move where: only his word lets it through.",
    SHUT: "Do not open, list, move or write it. If a step needs it, give the owner the exact "
          "command and he runs it himself.",
    NOTES: "Only the owner writes there. Tell him what you would add; in a drain, remove only "
           "whole notes he confirmed placed.",
    GUARD: "A guard changes only with the owner's yes: show him the change first.",
    OUTSIDE: "An autonomous run writes only inside its worktree: stop and report it.",
    STABLE: "Push to your own branch; what enters a stable branch is the owner's.",
    SEND: "Leave it ready, a draft or the exact call, and tell the owner: only his word sends it.",
    PRIVATE: "Search with public names only (a programme, an institute, a company, a group as "
             "its page names it); a page goes to a separate session with no vault, which "
             "returns a memo.",
    PUBLIC: "Keep his names and his projects' paths in the vault; the gate would block the "
            "commit anyway.",
    EXPOSE: "the owner makes a repository public himself, at a release (B7); give him the command.",
    AGENDA: "Tell him what you would write: he writes it himself in the agenda.",
    KEEPER: "If a shut file needs a look (the denylist, a key, a Config folder), tell the owner which and why: "
            "he starts its keeper with /keeper-<scope>, in the Manual mode.",
    KEEPER_WORD: "The keeper works in the Manual mode, where the guard can ask the owner.",
}
ASK = {  # for the owner, in Claude Code's permission question
    DISCARD: "discards uncommitted work that git cannot recover",
    HISTORY: "rewrites or deletes git history (commits, branches, tags, stash, or reflog)",
    WORD: "requires your explicit approval in git",
    DELETE: "deletes files outside /tmp",
    MOVE: "moves your files",
    NOTES: "writes to an owner-only file (notes, observations, agenda)",
    GUARD: "modifies a guard (Claude Code settings/hooks or ~/.codex)",
    OUTSIDE: "writes outside the autonomous run worktree",
    STABLE: "pushes to a protected branch",
    SEND: "sends, shares, publishes, or deletes something outside your machine",
    PRIVATE: "carries private data into a web search or URL",
    PUBLIC: "writes private data into a public Aevifex file",
}

# The keys and the finance project, by name, wherever they sit: before the move the
# denylist is NEXUS/99_SYSTEM/denylist.txt, after it 00-09_System/06_Security/; the finance
# project is the folder Finance among the old projects and, at the move, a box of the
# archive under its name.
SHUT_DIRS = ("Finance", "06_Security")
OLD_PROJECTS = "98_PROJECTS"  # the projects' folder before the move
# Places outside the workspace that hold the keys of Google (P18), shut by their own path.
SHUT_ABS = ("~/.local/share/aevifex-secrets",)
DENYLIST_NAME = "denylist.txt"
DENYLIST_HOMES = ("99_SYSTEM", "06_Security")
NOTE_FILES = ("manual-notes.md", "observations.md")
# A day's file of his agenda, by its folder and its name: 07_Agenda/<year>/<date>.md.
AGENDA_FILE = re.compile(r"(?:^|/)07_Agenda/\d{4}/\d{4}-\d{2}-\d{2}\.md$")
APPROVED_BRANCHES = ("master", "main")  # the last state he approved, in each repository
SEND_VERBS = {"send", "reply", "forward", "share", "publish", "post", "trash", "delete",
              "remove", "merge", "push", "upload", "comment", "respond", "invite", "submit"}
# A connector's tool reads when its first or its last word is one of these: get_post reads.
READ_WORDS = {"get", "list", "search", "read", "view", "show", "check", "find", "suggest",
              "query", "fetch", "lookup", "describe", "download", "export", "count"}
# Services where every tool that does not read publishes or sends: a code host's issues and
# pull requests are public, and a calendar's event mails its attendees.
WRITES_SEND = re.compile(r"github|gitlab|calendar", re.I)
BROWSER = re.compile(r"chrome|browser|playwright|puppeteer", re.I)
# Private owner-only MCP thread servers (opt-in via AEVIFEX_OWN_MCP=server1,server2).
# Empty by default so every external write/post connector asks for approval.
OWN_THREAD = {s.strip() for s in os.environ.get("AEVIFEX_OWN_MCP", "").split(",") if s.strip()}
# His own pages: an artifact on his claude.ai account opens to him alone until he shares it,
# which no tool of that server does. A page put there, or a file on one, reaches only him
# while it stays so, and is how a session hands him a page at all (his yes, 2026-12-11). A
# page he opened to someone by name, or through a folder, the guard cannot tell from his alone.
OWN_PAGES = {"claude-artifacts"}
PAGE_PUBLISH = {"publish_files", "publish_version", "upload_asset"}
# Folders that hold a key's value in prose: open to an agent's reading (2026-11-30), and
# never sent anywhere by their path.
KEYS_IN_PROSE = ("Config", "Configuration")
# His own services: a query there searches his own data, not a public search engine.
OWN_DATA = re.compile(r"mail|drive|calendar|memory|docs|notion|slack|devices|sqlite", re.I)
# What his question shows of a connector's call, when the call has it.
MCP_SHOWN = ("to", "cc", "bcc", "recipients", "attendees", "emailAddress", "email", "subject",
             "title", "summary", "start", "url", "owner", "repo", "value")
STABLE_BRANCH = re.compile(r"^(main|master|develop|dev|trunk|stable|production|prod)$"
                           r"|^release([/-].*)?$")
NETWORK = {"curl", "wget", "http", "https", "httpie", "aria2c", "xh"}
URL = re.compile(r"[a-z][a-z0-9+.-]*://\S+", re.I)


# ---------------------------------------------------------------- shell text

def prescan(text):
    """Flatten a command line before tokenizing it. Returns (flat, inner).

    Heredoc bodies and comments are dropped (they are data, not commands),
    except a heredoc fed to a shell, which is checked as a script. Line
    continuations are joined, unquoted newlines become ';', and quoted
    operator characters are marked so they stay words. Each command
    substitution $(...), `...`, <(...) and >(...) is replaced by SUBST (or by
    a path, for mktemp and git rev-parse --git-dir), and its text goes to
    `inner` so it is checked on its own."""
    out, inner, pending = [], [], []
    i, n = 0, len(text)
    quote = None       # None, "'" or '"'
    word_start = True  # '#' opens a comment, and '((' arithmetic, only at the start of a word
    seg_start = 0      # where the current simple command starts in `out`
    while i < n:
        c = text[i]
        if quote == "'":
            out.append(MARK + c if c in OPCHARS else c)
            i += 1
            if c == "'":
                quote = None
            continue
        if c == "\\" and i + 1 < n:
            nxt = text[i + 1]
            if nxt == "\n":  # a backslash-newline joins two lines
                pass
            elif nxt in OPCHARS:
                out.append("'" + MARK + nxt + "'")
            else:
                out.append(c + nxt)
            i += 2
            word_start = False
            continue
        if text.startswith("$((", i):  # arithmetic, not a command
            _, i = _balanced(text, i + 2, shell=False)
            out.append("0")
            word_start = False
            continue
        if text.startswith("$(", i) or (quote is None and c in "<>" and text.startswith("(", i + 1)):
            body, i = _balanced(text, i + 2)
            inner.append(body)
            out.append(_stand_in(body))
            word_start = False
            continue
        if c == "`":
            end = text.find("`", i + 1)
            end = n if end < 0 else end
            inner.append(text[i + 1:end])
            out.append(_stand_in(text[i + 1:end]))
            i = end + 1
            word_start = False
            continue
        if quote == '"':
            out.append(MARK + c if c in OPCHARS else c)
            i += 1
            if c == '"':
                quote = None
            continue
        # unquoted text from here on
        if c in "'\"":
            quote = c
            out.append(c)
            i += 1
            word_start = False
            continue
        if text.startswith("$'", i):  # ANSI-C quoting: decode it and quote it plainly
            word, i = _ansi_c(text, i + 2)
            out.append(shlex.quote("".join(MARK + ch if ch in OPCHARS else ch for ch in word)))
            word_start = False
            continue
        if word_start and text.startswith("((", i):  # (( arithmetic ))
            _, i = _balanced(text, i + 1, shell=False)
            out.append("0")
            word_start = False
            continue
        if c == "#" and word_start:
            while i < n and text[i] != "\n":
                i += 1
            continue
        if c == "\n":
            out.append(" ; ")
            i += 1
            word_start = True
            if pending:
                i = _skip_heredocs(text, i, pending, inner)
                pending = []
            seg_start = len(out)
            continue
        if text.startswith("<<", i) and not text.startswith("<<<", i):
            i += 2
            strip_tabs = text.startswith("-", i)
            i += 1 if strip_tabs else 0
            while i < n and text[i] in " \t":
                i += 1
            word, quoted, i = _heredoc_word(text, i)
            pending.append((word, strip_tabs, quoted, _feeds_a_shell("".join(out[seg_start:]))))
            out.append(" ")
            word_start = True
            continue
        out.append(c)
        i += 1
        word_start = c in " \t;&|()<>"
        if c in ";&|()":
            seg_start = len(out)
    return "".join(out), inner


def _stand_in(body):
    """What a command substitution becomes in the flattened text."""
    b = " ".join(body.split())
    if re.fullmatch(r"git rev-parse --(git-dir|absolute-git-dir|git-common-dir)", b):
        return GITDIR  # a .git folder, but in a linked worktree not the one here
    m = re.fullmatch(r"git rev-parse --git-path (\S+)", b)
    if m:
        return GITDIR + "/" + m.group(1)
    if re.fullmatch(r"mktemp( -[dtuq]+)*", b):
        return MKTEMP
    m = re.fullmatch(r"(?:command -v|which|type -p|type -P) ([\w.+-]+)", b)
    if m:
        return m.group(1)  # `$(command -v git) reset --hard` runs git
    return SUBST


def _ansi_c(text, i):
    """Decode a $'...' string that starts at `i`; return (text, index after it)."""
    simple = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", "'": "'", '"': '"', "0": "\0"}
    word, n = [], len(text)
    while i < n and text[i] != "'":
        if text[i] == "\\" and i + 1 < n:
            word.append(simple.get(text[i + 1], text[i + 1]))
            i += 2
            continue
        word.append(text[i])
        i += 1
    return "".join(word).split("\0", 1)[0], i + 1  # bash ends the word at a NUL


def _feeds_a_shell(segment):
    """Whether the command that owns a heredoc is a shell reading it as a script."""
    words = segment.replace(MARK, "").split()
    while words and ENV_ASSIGNMENT.match(words[0]):
        words = words[1:]
    if not words or os.path.basename(words[0].strip("'\"")) not in SHELLS:
        return False
    return not any(w.startswith("-") and "c" in w[1:] for w in words[1:])


def _balanced(text, start, shell=True):
    """The text up to the ')' that closes a '(' opened just before `start`.
    With `shell`, comments and heredoc bodies inside are skipped, so an
    apostrophe in a commit message does not open a quote."""
    depth, i, n, quote, pending = 1, start, len(text), None, []
    word_start = True
    while i < n:
        c = text[i]
        if quote:
            if c == "\\" and quote == '"':
                i += 2
                continue
            if c == quote:
                quote = None
            i += 1
            continue
        if c == "\\":
            i += 2
            word_start = False
            continue
        if c in "'\"":
            quote = c
        elif shell and c == "#" and word_start:
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif shell and text.startswith("<<", i) and not text.startswith("<<<", i):
            j = i + 2
            strip_tabs = text.startswith("-", j)
            j += 1 if strip_tabs else 0
            while j < n and text[j] in " \t":
                j += 1
            word, _, i = _heredoc_word(text, j)
            pending.append((word, strip_tabs, True, False))
            word_start = True
            continue
        elif shell and c == "\n" and pending:
            i = _skip_heredocs(text, i + 1, pending, [])
            pending = []
            word_start = True
            continue
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return text[start:i], i + 1
        word_start = c in " \t\n;&|()<>"
        i += 1
    return text[start:], n


def _heredoc_word(text, i):
    """The delimiter after '<<', unquoted, whether it was quoted, and where it ends."""
    word, n, quote, quoted = [], len(text), None, False
    while i < n:
        c = text[i]
        if quote:
            if c == quote:
                quote = None
            else:
                word.append(c)
        elif c in "'\"":
            quote, quoted = c, True
        elif c == "\\" and i + 1 < n:
            word.append(text[i + 1])
            quoted = True
            i += 1
        elif c in " \t\n;&|<>()":
            break
        else:
            word.append(c)
        i += 1
    return "".join(word), quoted, i


def _skip_heredocs(text, i, pending, inner):
    """Skip the heredoc bodies that start at `i`. A body fed to a shell is a
    script; an unquoted delimiter lets $(...) and `...` run inside the body."""
    n = len(text)
    for word, strip_tabs, quoted, script in pending:
        body = []
        while i < n:
            j = text.find("\n", i)
            j = n if j < 0 else j
            line = text[i:j]
            i = j + 1
            if (line.lstrip("\t") if strip_tabs else line) == word:
                break
            body.append(line)
            if not quoted and not script:
                inner.extend(_substitutions(line))
        if script:
            inner.append("\n".join(body))
    return min(i, n)


def _substitutions(line):
    found, i = [], 0
    while i < len(line):
        if line.startswith("$(", i) and not line.startswith("$((", i):
            body, i = _balanced(line, i + 2)
            found.append(body)
        elif line[i] == "`":
            end = line.find("`", i + 1)
            end = len(line) if end < 0 else end
            found.append(line[i + 1:end])
            i = end + 1
        else:
            i += 1
    return found


class Unparsable(ValueError):
    """The command cannot be split into words, such as one with an unclosed quote."""


def tokenize(flat):
    lex = shlex.shlex(flat, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = ""
    try:
        return list(lex)
    except ValueError as e:  # an unclosed quote; any other ValueError is a bug, and shows
        raise Unparsable(str(e))


def _is_op(tok):
    return tok != "" and set(tok) <= OPCHARS


def segments(tokens):
    """Split tokens into simple commands. Yields ("op", token) for each operator
    and ("cmd", words, files written by redirections, files read by them) for each
    command."""
    words, writes, reads, k = [], [], [], 0
    while k < len(tokens):
        t = tokens[k]
        if _is_op(t):
            if "<" in t or ">" in t:  # a redirection and its target
                if words and words[-1].isdigit():
                    words.pop()  # the file descriptor in "2>"
                target = tokens[k + 1].replace(MARK, "") if k + 1 < len(tokens) else ""
                if not target.isdigit() and target != "-":
                    (writes if ">" in t else reads).append(target)
                k += 2
                continue
            if words or writes or reads:
                yield ("cmd", words, writes, reads)
            words, writes, reads = [], [], []
            yield ("op", t)
            k += 1
            continue
        words.append(t.replace(MARK, ""))
        k += 1
    if words or writes or reads:
        yield ("cmd", words, writes, reads)


# ---------------------------------------------------------------- analysis

def analyze(text, ctx):
    """The reasons to stop `text`, a shell command line. `ctx` holds the folder it
    runs in, whether this is a cloud session, an autonomous run's worktree (or None),
    the nesting depth and the shell variables assigned so far."""
    if ctx["depth"] > 5:
        return []
    ctx = dict(ctx, vars=dict(ctx["vars"]), depth=ctx["depth"] + 1)
    flat, inner = prescan(text)
    reasons = []
    for body in inner:
        reasons += analyze(body, ctx)
    stack = []  # (folder, variables) saved when a ( subshell opens
    for item in segments(tokenize(flat)):
        if item[0] == "op":
            if "(" in item[1] and ")" not in item[1]:
                stack.append((ctx["cwd"], dict(ctx["vars"])))
            elif ")" in item[1] and "(" not in item[1] and stack:
                ctx["cwd"], ctx["vars"] = stack.pop()
            continue
        _, words, writes, reads = item
        for w in writes:
            reasons += _git_store(w, "> " + w, ctx)
            reasons += _written(w, "> " + w, ctx)
            reasons += _shut_word(w, "> " + w, ctx)
        for w in reads:
            reasons += _shut_word(w, "< " + w, ctx)
        if any(ENV_ASSIGNMENT.match(w) and "core.hookspath" in w.lower() for w in words):
            reasons.append((HOOKS, " ".join(words)))  # GIT_CONFIG_PARAMETERS=... and the like
        if any(ENV_ASSIGNMENT.match(w) and w.split("=", 1)[0] in SESSION_VARS for w in words):
            reasons.append((GUARD, " ".join(words)))  # a child session told it is in the cloud
        rest = _strip_leading(words)
        if not rest:
            for w in words:  # a line of assignments: they last for the rest of the command
                if ENV_ASSIGNMENT.match(w):
                    name, _, value = w.partition("=")
                    # A value built from an earlier variable, V="$R/NEXUS", is kept as written, so
                    # the guard cannot place it and asks: on purpose. Held expanded for a day
                    # (2026-11-29), it was placed with a confidence the guard's reading of an
                    # assignment does not earn (after && or ||, in an if, with export or +=, in a
                    # for, from a command's output, with $PWD after cd, under single quotes), and
                    # calls it had asked about passed while the shell wrote in his main folder
                    # (the audit of 2026-11-29, findings 1 and 2). A block is the safe failure.
                    ctx["vars"][name] = value
            continue
        if rest[0] in ("cd", "pushd"):
            ctx["cwd"] = _cd(ctx, rest[1:])
            if ctx["cwd"] is not None and _shut_path(ctx["cwd"]):
                reasons.append((SHUT, " ".join(rest)))
            continue
        if rest[0] == "popd":
            ctx["cwd"] = None
            continue
        prefix = {w.split("=", 1)[0]: w.split("=", 1)[1]
                  for w in words[:len(words) - len(rest)] if ENV_ASSIGNMENT.match(w)}
        reasons += check_command(rest, dict(ctx, env=prefix) if prefix else ctx)
    return reasons


def _strip_leading(words):
    while words and (words[0] in LEADING or ENV_ASSIGNMENT.match(words[0])):
        words = words[1:]
    if words and words[0] == "function":  # `function name { body`: the body is a command
        return _strip_leading(words[2:])
    if words and words[0] in HEADERS:
        return []
    return words


VAR = re.compile(r"\$\{(\w+)(:?-)([^}]*)\}|\$\{(\w+)\}|\$(\w+)")


def _expand(word, ctx):
    """The word with ~ and $VARS expanded, or None when the guard cannot know it."""
    if SUBST in word or GITDIR in word:
        return None
    unknown = []

    def value_of(m):
        name = m.group(1) or m.group(4) or m.group(5)
        known = ctx["vars"] if name in ctx["vars"] else os.environ
        if m.group(1):  # ${NAME:-default} or ${NAME-default}
            if name in known and (m.group(2) == "-" or known[name] != ""):
                return known[name]
            return m.group(3)
        if name in known:
            return known[name]
        unknown.append(name)
        return ""

    p = VAR.sub(value_of, os.path.expanduser(word))
    return None if (unknown or "$" in p) else p


def _join(base, word, ctx):
    p = _expand(word, ctx)
    if p is None:
        return None
    if not os.path.isabs(p):
        if base is None:
            return None
        p = os.path.join(base, p)
    return os.path.normpath(p)


def _cd(ctx, args):
    args = [a for a in args if a not in ("-L", "-P", "-e", "-@")]
    if not args:
        return os.path.expanduser("~")
    return None if args[0] == "-" else _join(ctx["cwd"], args[0], ctx)


def _skip_opts(words, takes):
    while words and words[0].startswith("-") and words[0] != "-":
        if words[0] == "--":
            return words[1:]
        words = words[2:] if words[0] in takes else words[1:]
    return words


def _unwrap(words):
    """Remove wrappers such as `sudo`, `env`, `timeout 5` or `xargs` from the front."""
    from_xargs = False
    while words:
        name, rest = os.path.basename(words[0]), words[1:]
        if name in ("command", "builtin"):
            if rest[:1] in (["-v"], ["-V"]):
                return [], from_xargs  # a lookup, not a run
            words = _skip_opts(rest, set())
        elif name in ("nohup", "noglob", "exec", "time", "setsid"):
            words = _skip_opts(rest, {"-a"})
        elif name == "nice":
            words = _skip_opts(rest, {"-n", "--adjustment"})
        elif name == "timeout":
            words = _skip_opts(rest, {"-s", "--signal", "-k", "--kill-after"})[1:]
        elif name == "watch":
            words = _skip_opts(rest, {"-n", "--interval", "-q", "--equexit"})
        elif name == "flock":
            words = _skip_opts(rest, {"-w", "--timeout", "-E", "--conflict-exit-code"})[1:]
        elif name == "stdbuf":
            words = _skip_opts(rest, {"-i", "-o", "-e"})
        elif name == "ionice":
            words = _skip_opts(rest, {"-c", "-n", "-p", "--class", "--classdata", "--pid"})
        elif name in ("sudo", "doas"):
            words = _skip_opts(rest, {"-u", "-g", "-C", "-D", "-h", "-p", "-r", "-t", "-T",
                                      "-U", "--user", "--group", "--host", "--prompt",
                                      "--role", "--type", "--other-user", "--chdir"})
        elif name == "env":
            words = _skip_opts(rest, {"-u", "--unset", "-C", "--chdir", "-S", "--split-string"})
            while words and ENV_ASSIGNMENT.match(words[0]):
                words = words[1:]
        elif name == "xargs":
            words = _skip_opts(rest, {"-a", "-d", "-E", "-I", "-L", "-n", "-P", "-s",
                                      "--arg-file", "--delimiter", "--max-args", "--max-procs",
                                      "--max-chars", "--max-lines", "--replace", "--eof"})
            from_xargs = True
        else:
            return words, from_xargs
    return words, from_xargs


def _shell_script(args):
    """The script of `bash -c SCRIPT` and its relatives, or None."""
    k = 0
    while k < len(args):
        a = args[k]
        if a in ("-o", "+o", "-O", "+O", "--rcfile", "--init-file"):
            k += 2
            continue
        if a.startswith("-") and not a.startswith("--") and "c" in a[1:]:
            return args[k + 1] if k + 1 < len(args) else None
        if a.startswith(("-", "+")):
            k += 1
            continue
        return None  # a script file: its contents are not visible from here
    return None


def _in_place(args):
    return any(re.match(r"^-[a-zA-Z]*i", a) or a.startswith("--in-place") for a in args)


def _reads_only(name, args):
    if name == "find":
        return not any(a in ("-delete", "-exec", "-execdir", "-ok", "-okdir", "-fprint",
                             "-fprintf", "-fls") for a in args)
    if name in ("sed", "awk", "gawk"):
        return not _in_place(args)
    return name in READERS


def _operands(name, args):
    """The words of a command that name files it may write."""
    skip, words, k = EXCLUDES.get(name, set()), [], 0
    while k < len(args):
        a = args[k]
        if a in skip:
            k += 2
            continue
        if name == "dd" and a.startswith("of="):
            words.append(a[3:])
        elif not a.startswith("-") or a == "-":
            words.append(a)
        k += 1
    if name in INTERPRETERS and not any(a in ("-c", "-e", "-E", "--eval", "-p", "--print")
                                        for a in args):
        return words[1:]  # the first one is the script being run
    if name in WRITE_LAST:
        return words[-1:]
    return words


def _git_store(word, shown, ctx):
    """Reasons when a written `word` is inside .git: its hooks, its config, or its history."""
    paths = [os.path.normpath(word.replace("\\", "/"))] if word else []
    resolved = _join(ctx["cwd"], word, ctx) if word else None
    if resolved:
        paths.append(resolved)
    if any(".git/hooks" in p or re.search(r"(^|/)\.git/config(\.worktree)?$", p) for p in paths):
        return [(HOOKS, shown)]
    if any(re.search(r"(^|/)\.git(/|$)", p) for p in paths):
        return [(HISTORY, shown)]
    return []


def check_command(words, ctx):
    env = dict(ctx.get("env") or {})
    for w in words:  # what `env NAME=value` sets for the command it runs
        if ENV_ASSIGNMENT.match(w):
            k, _, v = w.partition("=")
            env[k] = v
    ctx = dict(ctx, env=env)
    words, from_xargs = _unwrap(words)
    if not words:
        return []
    name, args = os.path.basename(words[0]), words[1:]
    shown = " ".join(words)
    reasons = []
    if name not in ("echo", "printf"):  # their words are text, not files
        for k, w in enumerate(words):
            if not (name == "find" and k > 1 and words[k - 1] in FIND_PATTERNS):
                reasons += _shut_word(w, shown, ctx)
        reasons += _recursive_shut(name, args, shown, ctx)
        if name == "tar":  # tar -C DIR NAME reads DIR/NAME
            for folder, w in _tar_operands(args):
                if folder is not None:
                    reasons += _shut_word(os.path.join(folder, w), shown, ctx)
    if name in NETWORK:  # what it sends: the address, the data, the headers, a file
        reasons += _private_words(_sent_words(name, args), shown)
        reasons += _uploads(name, args, shown)
    elif name in ("scp", "sftp") or (name == "rsync" and any(_remote(a) for a in args)):
        reasons.append((SEND, shown, "copies files to another machine"))
    hook = _installs_hooks(name, args, ctx)
    if hook:
        reasons.append((hook, shown))
    if name in NESTED_LOOSENING and any(a.split("=", 1)[0] in NESTED_LOOSENING[name] for a in args):
        reasons.append((GUARD, shown, "a nested session with altered settings or permissions"))
    if name in SHELLS:
        script = _shell_script(args)
        return reasons + (analyze(script, ctx) if script is not None else [])
    if name == "eval":
        return reasons + analyze(" ".join(args), ctx)
    if name == "git":
        reasons += check_git(args, ctx, from_xargs)
    elif name == "gh":
        reasons += check_gh(args, shown)
    elif name == "find":
        for start in _find_starts(args):
            reasons += _git_store(start, shown, ctx) if not _reads_only(name, args) else []
        reasons += _find_exec(args, ctx)
    elif name == "fd":
        reasons += _fd_exec(args, ctx, shown)
    elif not _reads_only(name, args):
        for a in _operands(name, args):
            reasons += _git_store(a, shown, ctx)
            if name not in INTERPRETERS:  # a script's arguments are mostly what it reads
                reasons += _written(a, shown, ctx)
        if name == "ln" and ctx.get("auto"):
            reasons += _link_out(args, shown, ctx)
    if not ctx["cloud"]:
        if name in DELETERS:
            reasons += check_delete(name, args, ctx, from_xargs, shown)
        elif name == "find":
            reasons += check_find(args, ctx, shown)
        elif name in DELETING:
            reasons += DELETING[name](args, ctx, from_xargs, shown)
    return reasons


def _installs_hooks(name, args, ctx=None):
    """HOOKS for whatever installs git hooks, the house's own installers among them, which
    The owner runs; GUARD for the one that rewrites the home folder's guard."""
    if name == "pre-commit":
        return HOOKS if args[:1] in (["install"], ["uninstall"], ["install-hooks"]) else None
    if name == "lefthook":
        return HOOKS if args[:1] in (["install"], ["uninstall"]) else None
    if name == "husky":
        return HOOKS
    if name in ("npx", "pnpx", "bunx"):
        return HOOKS if any(a.split("@")[0] == "husky" for a in args[:2]) else None
    if name in ("pnpm", "yarn") and args[:1] == ["dlx"]:
        return HOOKS if any(a.split("@")[0] == "husky" for a in args[1:3]) else None
    script = name
    if name in SHELLS or name in INTERPRETERS:
        files = [a for a in args if not a.startswith("-")]
        script = os.path.basename(files[0]) if files else ""
    if script in ("install-hooks.sh", "install-report-hook.sh"):
        return HOOKS
    if script == "install.py" and "--apply" in args:
        return GUARD
    return None


GH_WRITES = {
    "repo": {"create", "edit", "delete", "rename", "archive", "unarchive", "sync", "fork"},
    "gist": {"create", "edit", "delete", "rename"},
    "release": {"create", "edit", "delete", "upload", "delete-asset"},
    "issue": {"create", "comment", "edit", "close", "reopen", "delete", "transfer", "lock", "pin"},
    "pr": {"create", "comment", "edit", "close", "reopen", "review", "ready", "lock"},
    "secret": {"set", "delete"}, "variable": {"set", "delete"},
    "label": {"create", "edit", "delete", "clone"}, "workflow": {"run", "enable", "disable"},
    "run": {"cancel", "rerun", "delete"}, "cache": {"delete"}, "ruleset": set(),
}


def check_gh(args, shown):
    """gh publishes, pushes and deletes on GitHub: each asks him; making a repository public
    is shut, since it carries everything in it into the public (B7: the owner does it himself)."""
    words = [a for a in args if not a.startswith("-")]
    group, verb = (words + ["", ""])[:2]
    reasons = []
    if (group, verb) == ("pr", "merge"):
        reasons.append((WORD, shown))
        if "-d" in args or "--delete-branch" in args:
            reasons.append((HISTORY, shown))
        return reasons
    if group == "api":
        method = next((args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-X", "--method")), None)
        method = method or next((a.split("=", 1)[1] for a in args if a.startswith("--method=")), None)
        fields = any(a in ("-f", "-F", "--field", "--raw-field", "--input") or
                     a.startswith(("--field=", "--raw-field=", "--input=")) for a in args)
        if (method and method.upper() != "GET") or (fields and not method):
            reasons.append((SEND, shown, "writes to GitHub via its API"))
        return reasons
    if verb in GH_WRITES.get(group, ()):
        reasons.append((SEND, shown, "publishes or modifies something on GitHub"))
    public = "--public" in args or "--visibility=public" in args or any(
        a == "--visibility" and k + 1 < len(args) and args[k + 1] == "public" for k, a in enumerate(args))
    if group == "repo" and verb in ("create", "edit") and public:
        reasons.append((EXPOSE, shown))
    return reasons


def _sent_words(name, args):
    """The words a network command sends: everything but where it writes what it downloads."""
    outputs = {"curl": {"-o", "--output", "--output-dir", "-D", "--dump-header", "-c",
                        "--cookie-jar", "--trace", "--trace-ascii", "--stderr"},
               "wget": {"-O", "--output-document", "-P", "--directory-prefix", "-o",
                        "--output-file", "-a", "--append-output"}}.get(name, set())
    sent, skip = [], False
    for a in args:
        if skip:
            skip = False
            continue
        if a in outputs:
            skip = True
            continue
        if any(a.startswith(o + "=") for o in outputs if o.startswith("--")):
            continue
        sent.append(a)
    return sent


def _uploads(name, args, shown):
    """A file a network command sends out: curl -T, -F field=@file, -d @file; wget's post file."""
    files = []
    for k, a in enumerate(args):
        nxt = args[k + 1] if k + 1 < len(args) else ""
        if a in ("-T", "--upload-file", "--post-file", "--body-file"):
            files.append(nxt)
        elif a in ("-F", "--form", "--form-string") and "=@" in nxt:
            files.append(nxt.split("=@", 1)[1].split(";")[0])
        elif a in ("-d", "--data", "--data-binary", "--data-raw", "--data-urlencode") and nxt.startswith("@"):
            files.append(nxt[1:])
        elif a.startswith(("--upload-file=", "--post-file=", "--body-file=")):
            files.append(a.split("=", 1)[1])
    files = [f for f in files if f and f != "-"]
    return [(SEND, shown, "uploads " + _names(files))] if files else []


def _tar_operands(args):
    """(the -C folder in force, the word) for each word of tar that is not an option."""
    out, folder, k = [], None, 0
    while k < len(args):
        a = args[k]
        if a in ("-C", "--directory") and k + 1 < len(args):
            folder, k = args[k + 1], k + 2
            continue
        if a.startswith("--directory="):
            folder = a.split("=", 1)[1]
        elif a.startswith("-C") and len(a) > 2:
            folder = a[2:]
        elif not a.startswith("-"):
            out.append((folder, a))
        k += 1
    return out


def _remote(word):
    """Whether an rsync or scp operand names another machine: `host:path`, `user@host:path`."""
    return bool(re.match(r"^[\w.@-]+:(?!//)", word)) and not re.match(r"^[A-Za-z]:\\", word)


def _link_out(args, shown, ctx):
    """An autonomous run's `ln -s TARGET LINK` whose target lies outside its worktree."""
    targets = [a for a in args if not a.startswith("-")]
    if len(targets) < 2:
        return []
    p = _resolve(targets[0], ctx)
    if p is None or (not _inside(os.path.realpath(p), ctx["auto"]) and not _in_temp(p)):
        return [(OUTSIDE, shown + " (a link out of the worktree)")]
    return []

def _find_starts(args):
    starts, k = [], 0
    while k < len(args) and args[k] in ("-H", "-L", "-P"):
        k += 1
    for a in args[k:]:
        if a.startswith("-") or a in ("(", "!", ")"):
            break
        starts.append(a)
    return starts or ["."]


def _fd_exec(args, ctx, shown):
    """What `fd -x CMD` or `fd -X CMD` runs on every match."""
    for k, a in enumerate(args):
        if a in ("-x", "--exec", "-X", "--exec-batch") and k + 1 < len(args):
            run = args[k + 1:]
            if os.path.basename(run[0]) in DELETERS:
                return [] if ctx["cloud"] else [(DELETE, shown + " (on every file fd finds)")]
            return check_command(run, ctx)
    return []


def _find_exec(args, ctx):
    """Commands that `find -exec` runs, except deleters, which check_find judges
    by the folders find starts from. `{}` stands for a file under each of those
    folders, so that `find /tmp/x -exec mv {} /tmp/y \\;` is judged by where
    its files are."""
    reasons = []
    for k, a in enumerate(args):
        if a in ("-exec", "-execdir", "-ok", "-okdir") and k + 1 < len(args):
            run = []
            for w in args[k + 1:]:
                if w in (";", "+"):
                    break
                run.append(w)
            if not run or os.path.basename(run[0]) in DELETERS:
                continue
            if "{}" not in " ".join(run):
                reasons += check_command(run, ctx)
                continue
            for start in _find_starts(args):
                found = os.path.join(start, "__found__")
                reasons += [(r[0], r[1].replace(found, "{}")) + tuple(r[2:]) for r
                            in check_command([w.replace("{}", found) for w in run], ctx)]
    return reasons


# ---------------------------------------------------------------- git

def parse_opts(rest, needs_arg="", optional_arg="", long_needs_arg=()):
    """Split git-style arguments into (short, long, positional, after_dd).

    `short` holds single-letter options, `long` maps long options to their
    value (None when they have none), `positional` holds the other words
    before `--`, and `after_dd` the words after it (None without `--`).
    Letters in `needs_arg` take the rest of their cluster or the next word
    as their argument; letters in `optional_arg` take only the rest."""
    short, long_, positional, after_dd = set(), {}, [], None
    k = 0
    while k < len(rest):
        a = rest[k]
        if a == "--":
            after_dd = rest[k + 1:]
            break
        if a.startswith("--"):
            name, eq, value = a.partition("=")
            if not eq and has({name: None}, *long_needs_arg) and k + 1 < len(rest):
                value, eq = rest[k + 1], "="
                k += 1
            long_[name] = value if eq else None
        elif a.startswith("-") and len(a) > 1:
            for j, ch in enumerate(a[1:], start=1):
                short.add(ch)
                if ch in needs_arg:
                    if j == len(a) - 1:
                        k += 1  # its argument is the next word
                    break
                if ch in optional_arg:
                    break
        else:
            positional.append(a)
        k += 1
    return short, long_, positional, after_dd


def has(long_, *names):
    """Whether one of the long options `names` was given. Git accepts any
    unambiguous abbreviation (--har for --hard), so a prefix counts too."""
    return any(len(k) >= 5 and name.startswith(k) for k in long_ for name in names)


def value(long_, name):
    for k, v in long_.items():
        if len(k) >= 5 and name.startswith(k):
            return v
    return None


def _dry(short, long_):
    return "n" in short or has(long_, "--dry-run")


def _looks_like_path(word, repo):
    if SUBST in word:
        return True  # a list of files from $(...)
    if word in (".", "..") or word.startswith(("./", "../", ":/", ":(")):
        return True
    if any(ch in word for ch in "*?["):
        return True
    return repo is not None and os.path.lexists(os.path.join(repo, word))


def _is_branch(repo, word):
    if repo is None or word.startswith("-"):
        return False
    try:
        p = subprocess.run(["git", "-C", repo, "rev-parse", "--verify", "--quiet",
                            "refs/heads/" + word], capture_output=True, timeout=3)
        return p.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def g_commit(rest, ctx, shown, from_xargs):
    short, long_, pos, dd = parse_opts(
        rest, needs_arg="mFCct", optional_arg="uS",
        long_needs_arg=("--message", "--file", "--author", "--date", "--template",
                        "--reuse-message", "--reedit-message", "--fixup", "--squash",
                        "--cleanup", "--trailer", "--pathspec-from-file"))
    reasons = [(HOOKS, shown)] if (has(long_, "--no-verify") or "n" in short) else []
    if (not ctx["cloud"] and not has(long_, "--dry-run") and not _own_work(ctx)
            and not (_working_branch(ctx) and not has(long_, "--amend"))):
        detail = _commit_contents(ctx["repo"], "a" in short or has(long_, "--all"),
                                  pos + (dd or []), "i" in short or has(long_, "--include"))
        if has(long_, "--amend"):
            detail = "rewrites the last commit (--amend)" + ("; " + detail if detail else "")
        reasons.append((WORD, shown, detail))
    return reasons


def g_push(rest, ctx, shown, from_xargs):
    short, long_, pos, dd = parse_opts(
        rest, needs_arg="o", long_needs_arg=("--push-option", "--receive-pack", "--exec", "--repo"))
    if _dry(short, long_):
        return []
    refspecs = pos[1:] + (dd or [])
    reasons = []
    forced = ("f" in short or has(long_, "--force", "--force-with-lease", "--force-if-includes",
                                  "--mirror")
              or any(s.startswith("+") for s in refspecs))
    deletes = ("d" in short or has(long_, "--delete", "--prune")
               or any(s.startswith(":") for s in refspecs))
    if forced or deletes:
        reasons.append((HISTORY, shown))
    if has(long_, "--no-verify"):
        reasons.append((HOOKS, shown))
    if ctx["cloud"] or _own_work(ctx):
        targets = _push_targets(pos, dd, long_, ctx["repo"])
        stable = [b for b in targets if b == "*" or (b and STABLE_BRANCH.match(b))]
        if stable:
            reasons.append((STABLE, shown, ", ".join(
                "all branches" if b == "*" else b for b in stable)))
        elif _own_work(ctx):  # an autonomous run pushes its own branch, and nothing else
            own = _current_branch(ctx["repo"])
            if has(long_, "--tags", "--follow-tags") or any(t != own for t in targets):
                reasons.append((WORD, shown, "not only its own branch (%s)" % own))
    else:
        reasons.append((WORD, shown, _push_contents(ctx["repo"])))
    return reasons


def _push_targets(pos, dd, long_, repo):
    """The branches a push writes: "*" for all of them, None where git cannot say."""
    if has(long_, "--all", "--branches", "--mirror"):
        return ["*"]
    refspecs = pos[1:] + (dd or [])
    if not refspecs:
        return [_current_branch(repo)]
    out = []
    for s in refspecs:
        s = s.lstrip("+")
        dst = s.split(":", 1)[1] if ":" in s else s
        dst = dst[len("refs/heads/"):] if dst.startswith("refs/heads/") else dst
        out.append(_current_branch(repo) if dst in ("HEAD", "@") else dst)
    return out


def _current_branch(repo):
    if repo is None:
        return None
    try:
        p = subprocess.run(["git", "-C", repo, "symbolic-ref", "--quiet", "--short", "HEAD"],
                           capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return None
    return (p.stdout.strip() or None) if p.returncode == 0 else None


def _working_branch(ctx):
    """Whether this git step works on a working branch: the one checked out where it runs,
    in a repository's main folder or in a linked worktree (a run's), when it is neither
    the approved one nor a stable one, in a repository the step names plainly. A commit or
    a merge there is undone at no cost, so it needs no word (his yes, 2026-11-17: «solo
    hace que retrasarme»; widened to worktrees the same day: «no quiero tener que dar
    permisos mas para el commit manual (Solo en main)»). An amend, a push, a rebase, a
    commit on main or master, and any session declared autonomous still ask."""
    if ctx.get("auto") or os.environ.get("AEVIFEX_AUTONOMOUS") == "1" or ctx.get("foreign"):
        return False
    branch = _current_branch(ctx.get("repo"))
    return bool(branch) and branch not in APPROVED_BRANCHES and not STABLE_BRANCH.match(branch)


def _own_work(ctx):
    """Whether this git step is an autonomous run's, in its own worktree, with no other
    repository named through git's options or variables."""
    return (bool(ctx.get("auto")) and not ctx.get("foreign") and ctx.get("repo") is not None
            and _inside(os.path.realpath(ctx["repo"]), ctx["auto"]))


def _work_lost(repo, paths=None, clean=None):
    """What a command that throws work away would lose, asked of git itself, for the owner's
    question: the files with uncommitted changes, or, for clean, what it would remove."""
    if repo is None:
        return ""
    try:
        if clean is not None:
            cmd = ["git", "-C", repo, "clean", "-n"] + clean
        else:
            cmd = ["git", "-C", repo, "status", "--porcelain"] + (["--"] + paths if paths else [])
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return ""
    if p.returncode != 0:
        return ""
    if clean is not None:
        files = [l[len("Would remove "):] for l in p.stdout.splitlines()
                 if l.startswith("Would remove ")]
    else:
        files = [l[3:] for l in p.stdout.splitlines() if len(l) > 3 and not l.startswith("??")]
    if not files:
        return "git sees nothing to lose right now"
    if clean is not None:
        return "deletes %d untracked entr%s: %s" % (
            len(files), "y" if len(files) == 1 else "ies", _names(files))
    return "loses changes in %d file%s: %s" % (
        len(files), "" if len(files) == 1 else "s", _names(files))


def _commit_contents(repo, every, paths=(), include=False):
    """What a commit would carry, for the owner's question: its files, staged or, with -a, changed;
    with paths, those paths as they are in the working tree (and, with -i, what is staged)."""
    if repo is None:
        return ""
    try:
        if paths:
            cmds = [["diff", "--name-only", "HEAD", "--"] + list(paths)] + (
                [["diff", "--cached", "--name-only"]] if include else [])
        else:
            cmds = [["diff", "--cached", "--name-only"]] + ([["diff", "--name-only"]] if every else [])
        files = []
        for c in cmds:
            p = subprocess.run(["git", "-C", repo] + c, capture_output=True, text=True, timeout=3)
            if p.returncode != 0:
                return ""
            files += [f for f in p.stdout.splitlines() if f and f not in files]
    except (OSError, subprocess.SubprocessError):
        return ""
    if not files:
        return "carries no changed files" if paths else "carries no staged files"
    return "carries %d file%s: %s" % (len(files), "" if len(files) == 1 else "s", _names(files))


def _commits_left(repo, rev):
    """How many commits leave the branch when HEAD moves to `rev`, for the owner's question."""
    if repo is None or not rev or rev.startswith("-"):
        return ""
    try:
        p = subprocess.run(["git", "-C", repo, "rev-list", "--count", rev + "..HEAD", "--"],
                           capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return ""
    n = p.stdout.strip()
    if p.returncode != 0 or not n.isdigit() or n == "0":
        return ""
    if n == "1":
        return "1 commit leaves the branch (kept in reflog)"
    return "%s commits leave the branch (kept in reflog)" % n


def _push_contents(repo):
    """How many commits a push would send from the current branch, when git can say."""
    if repo is None:
        return ""
    try:
        p = subprocess.run(["git", "-C", repo, "rev-list", "--count", "@{upstream}..HEAD"],
                           capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return ""
    n = p.stdout.strip()
    return ("pushes %s commit%s" % (n, "" if n == "1" else "s")) if p.returncode == 0 and n else ""


def _names(items, n=5):
    items = list(items)
    return ", ".join(items[:n]) + (", …" if len(items) > n else "")


def g_clean(rest, ctx, shown, from_xargs):
    short, long_, pos, dd = parse_opts(rest, needs_arg="e", long_needs_arg=("--exclude",))
    if _dry(short, long_):
        return []
    flags = ["-" + f for f in "dxX" if f in short]
    return [(DISCARD, shown, _work_lost(ctx["repo"], clean=flags + ["--"] + pos + (dd or [])))]


def g_reset(rest, ctx, shown, from_xargs):
    _, long_, pos, dd = parse_opts(rest, long_needs_arg=("--pathspec-from-file",))
    revisions = [p for p in pos if p not in ("HEAD", "@") and not _looks_like_path(p, ctx["repo"])]
    left = _commits_left(ctx["repo"], revisions[0]) if revisions else ""
    if has(long_, "--hard"):
        lost = _work_lost(ctx["repo"])
        if left:
            lost = left if lost in ("", "git sees nothing to lose right now") else lost + "; " + left
        return [(DISCARD, shown, lost)]
    moves_head = bool(revisions) or has(long_, "--soft", "--mixed", "--merge", "--keep")
    if not ctx["cloud"] and moves_head and dd is None:
        return [(WORD, shown, left)]
    return []


def g_checkout(rest, ctx, shown, from_xargs):
    short, long_, pos, dd = parse_opts(
        rest, needs_arg="bB", long_needs_arg=("--orphan", "--conflict", "--pathspec-from-file"))
    if (short & {"f", "B", "p"} or dd is not None
            or has(long_, "--force", "--patch", "--ours", "--theirs", "--pathspec-from-file")):
        return [(DISCARD, shown, _work_lost(ctx["repo"], paths=dd))]
    if "b" in short or has(long_, "--orphan"):
        return []
    if from_xargs:
        return [(DISCARD, shown + " (the file names come from its input)")]
    for p in pos:
        if _looks_like_path(p, ctx["repo"]) and not _is_branch(ctx["repo"], p):
            return [(DISCARD, shown, _work_lost(ctx["repo"], paths=[p]))]
    return []


def g_restore(rest, ctx, shown, from_xargs):
    short, long_, pos, dd = parse_opts(
        rest, needs_arg="s", long_needs_arg=("--source", "--pathspec-from-file", "--conflict"))
    staged = "S" in short or has(long_, "--staged")
    worktree = "W" in short or has(long_, "--worktree")
    if staged and not worktree:
        return []
    return [(DISCARD, shown, _work_lost(ctx["repo"], paths=(pos + (dd or [])) or None))]


def g_switch(rest, ctx, shown, from_xargs):
    short, long_, _, _ = parse_opts(
        rest, needs_arg="cC", long_needs_arg=("--create", "--force-create", "--orphan", "--conflict"))
    if short & {"f", "C"} or has(long_, "--discard-changes", "--force", "--force-create"):
        return [(DISCARD, shown, _work_lost(ctx["repo"]))]
    return []


def g_stash(rest, ctx, shown, from_xargs):
    sub = rest[0] if rest and not rest[0].startswith("-") else "push"
    if sub in ("drop", "clear"):
        return [(HISTORY, shown)]
    if sub in ("list", "show", "create", "store") or ctx["cloud"]:
        return []
    return [(WORD, shown)]


def g_branch(rest, ctx, shown, from_xargs):
    short, long_, _, _ = parse_opts(
        rest, needs_arg="u", long_needs_arg=("--set-upstream-to", "--sort", "--format"))
    if short & {"d", "D", "f", "M", "C"} or has(long_, "--delete", "--force"):
        return [(HISTORY, shown)]
    if not ctx["cloud"] and (short & {"m", "c"} or has(long_, "--move", "--copy")):
        return [(WORD, shown)]
    return []


def g_tag(rest, ctx, shown, from_xargs):
    short, long_, pos, _ = parse_opts(
        rest, needs_arg="mFu", optional_arg="n",
        long_needs_arg=("--message", "--file", "--local-user", "--sort", "--format",
                        "--cleanup", "--trailer"))
    if short & {"d", "f"} or has(long_, "--delete", "--force"):
        return [(HISTORY, shown)]
    listing = short & {"l", "n", "v"} or has(long_, "--list", "--contains", "--no-contains",
                                             "--merged", "--no-merged", "--points-at", "--verify")
    return [(WORD, shown)] if (pos and not listing and not ctx["cloud"]) else []


def g_reflog(rest, ctx, shown, from_xargs):
    return [(HISTORY, shown)] if rest[:1] in (["expire"], ["delete"]) else []


def g_gc(rest, ctx, shown, from_xargs):
    _, long_, _, _ = parse_opts(rest)
    return [(HISTORY, shown)] if value(long_, "--prune") in ("now", "all") else []


def g_prune(rest, ctx, shown, from_xargs):
    short, long_, _, _ = parse_opts(rest, long_needs_arg=("--expire",))
    return [] if _dry(short, long_) else [(HISTORY, shown)]


def g_always_history(rest, ctx, shown, from_xargs):
    return [(HISTORY, shown)]


def g_checkout_index(rest, ctx, shown, from_xargs):
    short, long_, _, _ = parse_opts(rest, long_needs_arg=("--prefix", "--stage"))
    return [(DISCARD, shown)] if ("f" in short or has(long_, "--force")) else []


def g_read_tree(rest, ctx, shown, from_xargs):
    short, long_, _, _ = parse_opts(rest, long_needs_arg=("--prefix", "--index-output"))
    return [(DISCARD, shown)] if ("u" in short or has(long_, "--reset")) else []


def g_worktree(rest, ctx, shown, from_xargs):
    sub = rest[0] if rest else "list"
    if sub == "list" or ctx["cloud"]:
        return []
    if sub == "prune":
        short, long_, _, _ = parse_opts(rest[1:], long_needs_arg=("--expire",))
        if _dry(short, long_):
            return []
    return [(WORD, shown)]


def g_rm(rest, ctx, shown, from_xargs):
    short, long_, _, _ = parse_opts(rest, long_needs_arg=("--pathspec-from-file",))
    return [] if (ctx["cloud"] or _dry(short, long_)) else [(WORD, shown)]


def g_mv(rest, ctx, shown, from_xargs):
    """An autonomous run renames files in its own worktree; anywhere else it is his step."""
    short, long_, _, _ = parse_opts(rest, long_needs_arg=("--pathspec-from-file",))
    return [] if (ctx["cloud"] or _dry(short, long_) or _own_work(ctx)) else [(WORD, shown)]


def g_integrate(rest, ctx, shown, from_xargs):  # merge, pull, rebase, cherry-pick, revert, am
    _, long_, _, _ = parse_opts(
        rest, needs_arg="mFXx",
        long_needs_arg=("--message", "--file", "--strategy", "--strategy-option", "--exec"))
    reasons = [(HOOKS, shown)] if has(long_, "--no-verify") else []
    if not ctx["cloud"]:
        reasons.append((WORD, shown))
    return reasons


def g_merge(rest, ctx, shown, from_xargs):
    """A merge into his working branch needs no word, like a commit there; the rest of
    integrating (pull, rebase, cherry-pick, revert, am) still asks."""
    reasons = g_integrate(rest, ctx, shown, from_xargs)
    return [r for r in reasons if r[0] != WORD] if _working_branch(ctx) else reasons


def g_config(rest, ctx, shown, from_xargs):
    reasons = []
    for k, a in enumerate(rest):
        low = a.lower()
        later = [w for w in rest[k + 1:] if not w.startswith("-")]
        if "hookspath" in low:
            writes = any(w in ("--unset", "--unset-all", "--add", "--replace-all",
                               "--rename-section", "--remove-section", "--edit", "-e", "set",
                               "unset", "edit", "rename-section", "remove-section")
                         for w in rest)
            if writes or later:
                reasons.append((HOOKS, shown))
        elif low.startswith("alias.") and later:
            reasons += _alias(later[0], ctx)  # an alias that would run a blocked command
    return reasons


def g_submodule(rest, ctx, shown, from_xargs):
    if rest[:1] != ["foreach"]:
        return []
    run = _skip_opts(rest[1:], set())
    return analyze(" ".join(run), ctx) if run else []


def _alias(definition, ctx):
    if definition.startswith("!"):
        return analyze(definition[1:], ctx)
    return analyze("git " + definition, ctx)


def g_fetch(rest, ctx, shown, from_xargs):
    """A fetch into a local branch (`git fetch . run:main`) moves that branch: in an autonomous
    run, his step. Anywhere else a fetch only reads."""
    if not ctx.get("auto"):
        return []
    _, _, pos, _ = parse_opts(rest, long_needs_arg=("--depth", "--deepen", "--shallow-since",
                                                     "--shallow-exclude", "--upload-pack"))
    if any(":" in s and s.split(":", 1)[1] for s in pos[1:]):
        return [(WORD, shown, "moves a local branch")]
    return []


def g_send(rest, ctx, shown, from_xargs):
    """git send-email mails patches, and imap-send puts them in a mailbox: a send."""
    if "--dry-run" in rest:
        return []
    to, k = [], 0
    while k < len(rest):
        a = rest[k]
        if a.startswith(("--to=", "--cc=", "--bcc=")):
            to.append(a.split("=", 1)[1])
        elif a in ("--to", "--cc", "--bcc") and k + 1 < len(rest):
            to.append(rest[k + 1])
            k += 1
        k += 1
    return [(SEND, shown, ("a " + _names(to)) if to else "")]


GIT_RULES = {
    "commit": g_commit, "send-email": g_send, "imap-send": g_send, "push": g_push, "clean": g_clean, "reset": g_reset,
    "checkout": g_checkout, "restore": g_restore, "switch": g_switch, "stash": g_stash,
    "branch": g_branch, "tag": g_tag, "reflog": g_reflog, "gc": g_gc, "prune": g_prune,
    "update-ref": g_always_history, "filter-branch": g_always_history,
    "filter-repo": g_always_history, "checkout-index": g_checkout_index,
    "read-tree": g_read_tree, "worktree": g_worktree, "rm": g_rm, "mv": g_mv,
    "merge": g_merge, "pull": g_integrate, "rebase": g_integrate,
    "cherry-pick": g_integrate, "revert": g_integrate, "am": g_integrate,
    "config": g_config, "submodule": g_submodule, "fetch": g_fetch,
}


def check_git(args, ctx, from_xargs=False):
    env = ctx.get("env") or {}
    ctx = dict(ctx, repo=ctx["cwd"], foreign=bool(env.get("GIT_DIR") or env.get("GIT_WORK_TREE")))
    if env.get("GIT_WORK_TREE"):
        ctx["repo"] = _join(ctx["repo"], env["GIT_WORK_TREE"], ctx)
    elif env.get("GIT_DIR"):
        gd = _join(ctx["repo"], env["GIT_DIR"], ctx)
        ctx["repo"] = os.path.dirname(gd) if gd else None
    configs, k = [], 0
    while k < len(args):  # git's own options, before the subcommand
        a = args[k]
        if a.startswith(("--git-dir=", "--work-tree=")):
            name, _, val = a.partition("=")
            args = args[:k] + [name, val] + args[k + 1:]
            a = name
        if a in ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path",
                 "--super-prefix", "--config-env", "--attr-source") and k + 1 < len(args):
            if a == "-C":
                ctx["repo"] = _join(ctx["repo"], args[k + 1], ctx)
            elif a in ("-c", "--config-env"):
                configs.append(args[k + 1])
            elif a == "--work-tree":
                ctx["repo"], ctx["foreign"] = _join(ctx["repo"], args[k + 1], ctx), True
            elif a == "--git-dir":
                gd = _join(ctx["repo"], args[k + 1], ctx)
                ctx["repo"], ctx["foreign"] = (os.path.dirname(gd) if gd else None), True
            k += 2
            continue
        if a.startswith("--config-env="):
            configs.append(a.split("=", 1)[1])
        elif not a.startswith("-"):
            break
        k += 1
    reasons = []
    for c in configs:
        key, _, val = c.partition("=")
        if key.strip().lower() == "core.hookspath":
            reasons.append((HOOKS, "git -c " + c))
        elif key.strip().lower().startswith("alias.") and val:
            reasons += _alias(val, ctx)
    if k < len(args) and args[k] in GIT_RULES:
        reasons += GIT_RULES[args[k]](args[k + 1:], ctx, "git " + " ".join(args[k:]), from_xargs)
    return reasons


# ---------------------------------------------------------------- deleting files

def _resolve(word, ctx):
    """The absolute path a word names, or None when the guard cannot know it.
    A wildcard stands for the entries of the folder in front of it."""
    p = _expand(word, ctx)
    if p is None:
        return None
    wild = [p.find(ch) for ch in "*?[" if ch in p]
    if wild:
        folder = p[:min(wild)].rpartition("/")[0] or ("/" if p.startswith("/") else ".")
        after = p[min(wild):]
        p = folder if ".." in after.split("/") else os.path.join(folder, "*")
    if not os.path.isabs(p):
        if ctx["cwd"] is None:
            return None
        p = os.path.join(ctx["cwd"], p)
    head, tail = os.path.split(os.path.normpath(p))
    return os.path.join(os.path.realpath(head), tail) if tail else os.path.realpath(head)


def _in_temp(path, root_ok=False):
    """Whether `path` is inside a temporary folder (or is one, with `root_ok`). With
    GUARD_NO_TEMP=1, which only the tests set, no folder counts as temporary: it can only
    make the guard stricter."""
    if path is None or os.environ.get("GUARD_NO_TEMP") == "1":
        return False
    dirs = TEMP_DIRS + ([os.environ["TMPDIR"]] if os.environ.get("TMPDIR") else [])
    for d in dirs:
        d = os.path.realpath(d).rstrip("/")
        if path.startswith(d + "/") or (root_ok and path == d):
            return True
    return False


def check_delete(name, args, ctx, from_xargs, shown):
    if name == "gio":
        if args[:1] not in (["trash"], ["remove"], ["rm"]):
            return []
        args = args[1:]
    if from_xargs:
        return [(DELETE, shown + " (the file names come from its input, which the guard cannot see)")]
    targets, after_dd, k = [], False, 0
    while k < len(args):
        a = args[k]
        if not after_dd and a == "--":
            after_dd = True
        elif not after_dd and a.startswith("-") and a != "-":
            if name == "shred" and a in ("-n", "-s", "--iterations", "--size"):
                k += 1
        else:
            targets.append(a)
        k += 1
    paths = [_resolve(t, ctx) for t in targets]
    return [(DELETE, shown, _files_lost(targets, ctx))] if any(not _in_temp(p) for p in paths) else []


def _files_lost(targets, ctx, lead="loses", cap=10000):
    """What the targets hold, for the owner's question: "loses: notes.md, build/ (12 files)".
    A wildcard is expanded here as the shell will expand it."""
    shown = []
    for t in targets:
        p = _expand(t, ctx)
        if p is None:
            continue
        if not os.path.isabs(p):
            if ctx["cwd"] is None:
                continue
            p = os.path.join(ctx["cwd"], p)
        found = sorted(glob.glob(p))[:cap] if any(ch in p for ch in "*?[") else [p]
        for m in found:
            if not os.path.lexists(m):
                continue
            name = os.path.basename(m.rstrip("/")) or m
            if os.path.isdir(m) and not os.path.islink(m):
                n = 0
                for _, _, files in os.walk(m):
                    n += len(files)
                    if n >= cap:
                        break
                count = ("more than %d" % cap) if n >= cap else str(n)
                shown.append("%s/ (%s file%s)" % (name, count, "" if n == 1 else "s"))
            else:
                shown.append(name)
    if not shown:
        return "%s: no currently existing file (check the command)" % lead
    if len(shown) > 5:
        return "%s (%d entries): %s" % (lead, len(shown), _names(shown))
    return "%s: %s" % (lead, _names(shown))


FIND_PATTERNS = ("-name", "-iname", "-path", "-ipath", "-wholename", "-iwholename", "-regex",
                 "-iregex", "-lname", "-ilname")  # their word is a pattern, not a file
FIND_FILTERS = ("-name", "-iname", "-path", "-ipath", "-wholename", "-iwholename", "-regex",
                "-iregex", "-mindepth", "-newer", "-mmin", "-mtime", "-user")


def check_find(args, ctx, shown):
    deletes = "-delete" in args or any(
        a in ("-exec", "-execdir", "-ok", "-okdir") and k + 1 < len(args)
        and os.path.basename(args[k + 1]) in DELETERS for k, a in enumerate(args))
    if not deletes:
        return []
    filtered = any(a in FIND_FILTERS for a in args)  # then find deletes entries, not its start
    if any(not _in_temp(_resolve(s, ctx), root_ok=filtered) for s in _find_starts(args)):
        return [(DELETE, shown, "whatever find matches under " + _names(_find_starts(args)))]
    return []


# Three commands that delete without the usual words: the gaps the guard's tests listed
# until 2026-09-27, closed with the owner's yes of 2026-09-26. They are judged like rm, by
# where the files they would lose are, and only on the owner's machine.

def _options(args, takes):
    """A command's words split the GNU way into options, as (name, value), and operands.
    `takes` holds the short and the long options whose value is a word of its own and,
    for the tools that accept a long option shortened (GNU's mv and truncate), all their
    long options, to expand a shortened one; `--` ends the options."""
    short, long_, every = takes
    opts, operands, k = [], [], 0
    while k < len(args):
        a = args[k]
        if a == "--":
            operands += args[k + 1:]
            break
        if a.startswith("--"):
            name, eq, val = a.partition("=")
            full = [t for t in every if t.startswith(name)] if name not in every else [name]
            name = full[0] if len(full) == 1 else name
            if not eq and name in long_:
                val, k = (args[k + 1] if k + 1 < len(args) else ""), k + 1
            opts.append((name, val))
        elif a.startswith("-") and a != "-":
            for j in range(1, len(a)):
                flag = "-" + a[j]
                if flag in short:
                    val = a[j + 1:]
                    if not val:
                        val, k = (args[k + 1] if k + 1 < len(args) else ""), k + 1
                    opts.append((flag, val))
                    break
                opts.append((flag, ""))
        else:
            operands.append(a)
        k += 1
    return opts, operands


def _lost(targets, ctx, from_xargs, shown, lead="loses"):
    """A DELETE reason when any of `targets` is outside the temporary folders; `lead` says,
    in his question, what happens to them."""
    if from_xargs:
        return [(DELETE, shown + " (the file names come from its input, which the guard cannot see)")]
    paths = [_resolve(t, ctx) for t in targets]
    if any(not _in_temp(p) for p in paths):
        return [(DELETE, shown, _files_lost(targets, ctx, lead))]
    return []


def check_rsync(args, ctx, from_xargs, shown):
    """--delete and its relatives delete what the destination has and the source lacks;
    --remove-source-files deletes each source once it is copied. A dry run deletes nothing."""
    opts, operands = _options(args, RSYNC_TAKES)
    names = [n for n, _ in opts]
    if "-n" in names or "--dry-run" in names or len(operands) < 2:
        return []  # one operand only lists it
    targets = []
    if any(n.startswith("--del") for n in names):
        targets += operands[-1:]
    if any(n.startswith("--remove-s") for n in names):  # --remove-source-files, or its old name
        targets += operands[:-1]
    return _lost(targets, ctx, from_xargs, shown) if targets else []


def _gone(path):
    """Whether a file moved to `path` is as good as deleted."""
    if path is None:
        return False
    trash = os.path.realpath(os.path.expanduser(TRASH_DIR))
    return (_in_temp(path, root_ok=True) or path == "/dev/null"
            or path == trash or path.startswith(trash + "/"))


def check_move(args, ctx, from_xargs, shown):
    """A mv into a temporary folder, the trash or /dev/null takes the files out of here for
    good, and is a delete. Any other mv of his files asks him (R9); one whose files all come
    from a temporary folder is left alone, and an autonomous run moves files freely inside
    its own worktree."""
    opts, operands = _options(args, MV_TAKES)
    folder = [v for n, v in opts if n in ("-t", "--target-directory")]
    if folder:
        dest, sources = folder[-1], operands
    elif len(operands) >= 2 or (from_xargs and operands):
        dest, sources = operands[-1], operands[:-1]
    else:
        return []
    target = _resolve(dest, ctx)
    if _gone(target):
        lead = ("loses" if target == "/dev/null" else
                "moves to a temporary folder cleared automatically" if _in_temp(target, root_ok=True)
                else "moves to trash")
        return _lost(sources, ctx, from_xargs, shown, lead)
    if from_xargs:
        return [(MOVE, shown + " (the file names come from its input)")]
    paths = [_resolve(s, ctx) for s in sources]
    if ctx.get("auto"):
        if any(p is None or (not _inside(p, ctx["auto"]) and not _in_temp(p))
               for p in paths + [target]):
            return [(OUTSIDE, shown)]
        return []
    if any(not _in_temp(p) for p in paths):
        return [(MOVE, shown, "%s → %s" % (_names(sources), dest))]
    return []


def check_truncate(args, ctx, from_xargs, shown):
    """truncate can empty a file or cut it short. Only a size that can only grow the file
    (+N, or >N) is left alone; a size taken from another file (-r) could shrink it."""
    opts, operands = _options(args, TRUNCATE_TAKES)
    sizes = [v for n, v in opts if n in ("-s", "--size")]
    shrinks = any(n in ("-r", "--reference") for n, _ in opts) or \
        any(not v.startswith(("+", ">")) for v in sizes)
    return _lost(operands, ctx, from_xargs, shown, "puede vaciar o recortar") if shrinks else []


CP_TAKES = ({"-t", "-S"}, {"--target-directory", "--suffix"},
            ("--archive", "--attributes-only", "--backup", "--copy-contents", "--debug",
             "--dereference", "--force", "--help", "--interactive", "--link", "--no-clobber",
             "--no-dereference", "--no-preserve", "--no-target-directory", "--one-file-system",
             "--parents", "--preserve", "--recursive", "--reflink", "--remove-destination",
             "--sparse", "--strip-trailing-slashes", "--suffix", "--symbolic-link",
             "--target-directory", "--update", "--verbose", "--version"))


def check_copy(args, ctx, from_xargs, shown):
    """cp /dev/null over a file empties it, as truncate does: a gap closed with R9."""
    opts, operands = _options(args, CP_TAKES)
    folder = [v for n, v in opts if n in ("-t", "--target-directory")]
    if folder or len(operands) < 2:
        return []
    if any(_resolve(s, ctx) == "/dev/null" for s in operands[:-1]):
        return _lost(operands[-1:], ctx, from_xargs, shown, "truncates")
    return []


DELETING = {"rsync": check_rsync, "mv": check_move, "truncate": check_truncate, "cp": check_copy}


# ---------------------------------------------------------------- the shut places, his notes, the worktree

def _inside(path, root):
    return path == root or path.startswith(root.rstrip("/") + "/")


def _shut_path(path):
    """Whether `path` is in one of the shut places that exist, or is one: a folder named
    06_Security or Finance, or the real denylist. Links are followed."""
    for cand in {os.path.normpath(path), os.path.realpath(path)}:
        if any(_inside(cand, os.path.realpath(os.path.expanduser(r))) for r in SHUT_ABS):
            return True
        parts = cand.split("/")
        for i, part in enumerate(parts):
            if part in SHUT_DIRS and os.path.isdir("/".join(parts[:i + 1]) or "/"):
                return True
        if parts[-1] == DENYLIST_NAME and os.path.isfile(cand):
            if not _in_temp(os.path.realpath(cand)) or (len(parts) > 1 and parts[-2] in DENYLIST_HOMES):
                return True
    return False


def _shut_text(word):
    """Whether a word names a shut place by its text, whether or not the path exists: a path
    through a folder named Finance or 06_Security, or a denylist.txt in 99_SYSTEM or
    06_Security; git's `<rev>:<path>` too. So `git show HEAD:99_SYSTEM/denylist.txt`, a file
    not yet written there, and `tar -C NEXUS ... 99_SYSTEM/denylist.txt` are all shut."""
    if URL.match(word):
        return False  # an address on the web is not a path here
    word = re.sub(r"^[^/:\s]*:(?!//)", "", word)  # HEAD:path, main~2:path, :path
    parts = [p for p in word.replace("\\", "/").split("/")]
    if len(parts) < 2:
        return False
    for r in SHUT_ABS:
        tail = r.replace("~/", "", 1).rstrip("/")
        if tail in "/".join(parts) or word.startswith(r.rstrip("/")):
            return True
    for i, part in enumerate(parts):
        if part in SHUT_DIRS and (i < len(parts) - 1 or i > 0):
            return True
    return parts[-1] == DENYLIST_NAME and parts[-2] in DENYLIST_HOMES


def _braces(word, limit=64):
    """The words a shell's brace expansion makes of `a/{b,c}/d`: the rest of the guard
    reads paths, and `{Finance,Other}` must not hide one."""
    m = re.search(r"\{([^{}]*,[^{}]*)\}", word)
    if not m or limit <= 0:
        return [word]
    out = []
    for alt in m.group(1).split(","):
        out += _braces(word[:m.start()] + alt + word[m.end():], limit - 1)
    return out[:256]


def _shut_word(word, shown, ctx):
    """A SHUT reason when a word names a shut place: by its text (`_shut_text`), or as an
    existing path, links followed. A wildcard and braces are expanded as the shell would, so
    `98_PROJECTS/*/x.md` counts when it reaches one."""
    if word.startswith("-") and "=" in word:  # an option's value: --file=PATH
        word = word.split("=", 1)[1]
    for w in _braces(word):
        if _shut_text(w):
            return [(SHUT, shown)]
        p = _expand(w, ctx)
        if not p:
            continue
        if not os.path.isabs(p):
            if ctx["cwd"] is None:
                continue
            p = os.path.join(ctx["cwd"], p)
        paths = list(itertools.islice(glob.iglob(p), 2000)) if any(c in p for c in "*?[") else [p]
        if any(_shut_path(q) for q in paths):
            return [(SHUT, shown)]
    return []


# Commands that read a whole tree: started above a shut place, they read it too, unless they
# leave it out. A recursive search of the archive must not read the finance project boxed
# there (the review of 2026-10-02).
TREE_READERS = {"grep", "egrep", "fgrep", "rg", "ag", "ack", "tar", "cp", "rsync", "zip", "ls",
                "find", "tree"}
TREE_TAKES = {"tree": {"-L", "-P", "-I", "-o", "-H", "-T", "--filelimit", "--charset", "--sort",
                       "--timefmt"}}
_KNOWN_SHUT = None


def _known_shut():
    """The shut places that exist where the owner's house keeps them, below the workspace this
    guard lives in, the session's project and their main working trees."""
    global _KNOWN_SHUT
    if _KNOWN_SHUT is None:
        found = set()
        for base in _bases():
            for rel in ("NEXUS/%s/Finance" % OLD_PROJECTS, "%s/Finance" % OLD_PROJECTS,
                        "NEXUS/00-09_System/09_Archive/Finance", "00-09_System/09_Archive/Finance",
                        "NEXUS/00-09_System/06_Security", "00-09_System/06_Security",
                        "NEXUS/99_SYSTEM/denylist.txt", "99_SYSTEM/denylist.txt"):
                p = os.path.join(base, rel)
                if os.path.exists(p):
                    found.add(os.path.realpath(p))
        for r in SHUT_ABS:
            p = os.path.expanduser(r)
            if os.path.exists(p):
                found.add(os.path.realpath(p))
        _KNOWN_SHUT = sorted(found)
    return _KNOWN_SHUT


def _bases():
    """The workspace this guard lives in, the session's project, and the main working tree of
    each, when it is a linked worktree (an autonomous run's)."""
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    bases = []
    for b in (here, os.environ.get("CLAUDE_PROJECT_DIR")):
        if not b or not os.path.isdir(b):
            continue
        bases.append(b)
        try:
            p = subprocess.run(["git", "-C", b, "rev-parse", "--git-common-dir"],
                               capture_output=True, text=True, timeout=3)
            common = p.stdout.strip() if p.returncode == 0 else ""
        except (OSError, subprocess.SubprocessError):
            common = ""
        if common:
            common = common if os.path.isabs(common) else os.path.join(b, common)
            main = os.path.dirname(os.path.realpath(common))
            if main not in bases:
                bases.append(main)
    return bases


def _recursive_shut(name, args, shown, ctx):
    """SHUT when a command reads a tree that holds a shut place and does not leave it out."""
    if name not in TREE_READERS or not _known_shut():
        return []
    shorts = "".join(a[1:] for a in args if a.startswith("-") and not a.startswith("--"))
    longs = [a for a in args if a.startswith("--")]
    if name in ("grep", "egrep", "fgrep") and not ("r" in shorts or "R" in shorts or any(
            a.startswith(("--recursive", "--dereference-recursive")) for a in longs)):
        return []
    if name in ("cp", "rsync", "zip") and not ("r" in shorts or "R" in shorts or "a" in shorts or any(
            a.startswith(("--recursive", "--archive", "--recurse-paths")) for a in longs)):
        return []
    if name == "tar" and not ("c" in (args[0] if args and not args[0].startswith("-") else "")
                              or "c" in shorts or "--create" in longs):
        return []
    if name == "ls" and not ("R" in shorts or "--recursive" in longs):
        return []
    pattern = []
    if name == "find":
        starts = _find_starts(args)
    elif name == "tree":
        starts, k = [], 0
        while k < len(args):
            if args[k] in TREE_TAKES["tree"]:
                k += 2
                continue
            if not args[k].startswith("-"):
                starts.append(args[k])
            k += 1
    elif name == "tar":
        starts = [os.path.join(f, w) if f else w for f, w in _tar_operands(args)]
    else:
        starts = [a for a in args if not a.startswith("-")]
    if name in ("grep", "egrep", "fgrep", "rg", "ag", "ack") and not any(
            a in ("-e", "-f", "--regexp", "--file") or a.startswith(("--regexp=", "--file="))
            for a in args):
        pattern, starts = starts[:1], starts[1:]  # the first word is the pattern
    if name in ("cp", "rsync"):
        starts = starts[:-1]  # the last is where it copies to
    starts = starts or ["."]
    rest = " ".join(a for a in args if a not in starts and a not in pattern)
    for s in starts:
        p = _resolve(s, ctx)
        if p is None:
            continue
        p = os.path.realpath(p)
        for place in _known_shut():
            if not _inside(place, p):
                continue
            between = [c for c in os.path.relpath(place, p).split(os.sep) if c not in ("", ".")]
            if any(c in rest for c in between):
                continue  # the call leaves it, or a folder above it, out
            return [(SHUT, shown + " (it reads %s inside %s: leave out %s, as with --exclude-dir=%s)"
                     % (os.path.basename(place), s, between[0], between[0]))]
    return []


GATE_FILES = ("tools/gate.sh", "tools/binary_check.py", "tools/install-hooks.sh", "tools/keeper.py",
              "tools/install-report-hook.sh", "tools/entry/install.py", "tools/denylist-coverage.sh")


def _is_guard_file(path):
    """A .claude folder's settings or hooks, the hooks and config in ~/.codex, and the files
    the git hooks run or install: the gate, the binary check and the installers."""
    parts = path.split("/")
    if ".claude" in parts:
        rest = parts[len(parts) - 1 - parts[::-1].index(".claude") + 1:]
        if rest and (rest[0].startswith("settings") or rest[0] in ("hooks", "agents")):
            return True
    if "skills" in parts:
        rest = parts[len(parts) - 1 - parts[::-1].index("skills") + 1:]
        if rest and rest[0].casefold().startswith("keeper"):
            return True
    if parts[-1] == "keeper-receipts.txt":  # only keeper.py writes them
        return True
    if ".codex" in parts and parts[-1] in ("hooks.json", "config.toml"):
        return True
    return any(path.endswith("/" + g) for g in GATE_FILES)


def _is_keeper_state(path):
    """The keeper's approvals, which only the guard writes: a .claude folder's keeper/."""
    parts = path.split("/")
    return any(a == ".claude" and b == "keeper" for a, b in zip(parts, parts[1:]))


def _written(word, shown, ctx):
    """Reasons when a file the shell writes is one of his notes, a guard, or outside an
    autonomous run's worktree, the path followed through its links. A path the guard cannot
    know is left alone on his own sessions (a GAP case) and, in an autonomous run, counts as
    outside."""
    p = _resolve(word, ctx)
    real = os.path.realpath(p) if p is not None else None
    reasons = []
    if {os.path.basename(x.rstrip("/")) for x in (word, p, real) if x} & set(NOTE_FILES):
        reasons.append((NOTES, shown))
    if any(AGENDA_FILE.search(x) for x in (p, real) if x):
        reasons.append((AGENDA, shown))
    if p is not None and (_is_guard_file(p) or _is_guard_file(real)):
        reasons.append((GUARD, shown))
    if p is not None and (_is_keeper_state(p) or _is_keeper_state(real)):
        reasons.append((KEEPER, shown))
    if ctx.get("auto"):
        if p is None:
            reasons.append((OUTSIDE, shown, "the guard cannot tell where it writes"))
        elif not (p.startswith("/dev/") or real.startswith(("/dev/", "/proc/"))
                  or _inside(real, ctx["auto"]) or _in_temp(real)):
            reasons.append((OUTSIDE, shown))
    return reasons


def _autonomous_root():
    """The worktree of a run the owner declared autonomous, or None. AEVIFEX_AUTONOMOUS=1 counts
    only in a linked git worktree, never in his own working folder."""
    root = os.environ.get("CLAUDE_PROJECT_DIR")
    if os.environ.get("AEVIFEX_AUTONOMOUS") != "1" or not root:
        return None

    def ask(*args):
        p = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True,
                           timeout=3)
        return p.stdout.strip() if p.returncode == 0 else ""
    try:
        top, git_dir, common = ask("rev-parse", "--show-toplevel"), \
            ask("rev-parse", "--absolute-git-dir"), ask("rev-parse", "--git-common-dir")
    except (OSError, subprocess.SubprocessError):
        return None
    if not (top and git_dir and common):
        return None
    common = common if os.path.isabs(common) else os.path.join(root, common)
    if os.path.realpath(git_dir) == os.path.realpath(common):
        return None  # the main working tree: not a run's own space
    return os.path.realpath(top)


# ---------------------------------------------------------------- the file tools

FILE_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}


def check_file_tool(tool, tool_input, ctx):
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not isinstance(path, str) or not path:
        return []
    full = os.path.normpath(path if os.path.isabs(path) else
                            os.path.join(ctx["cwd"] or os.getcwd(), path))
    shown = "%s %s" % (tool, path)
    reasons = [(SHUT, shown)] if (_shut_path(full) or _shut_text(full)) else []
    reasons += _git_store(full, shown, ctx)  # .git/hooks and .git/config shut; the rest asks
    name = os.path.basename(full)
    if name == "observations.md" or (name == "manual-notes.md" and
                                     not _only_removes_notes(tool, tool_input, full)):
        reasons.append((NOTES, shown))
    if AGENDA_FILE.search(full) or AGENDA_FILE.search(os.path.realpath(full)):
        reasons.append((AGENDA, shown))
    if _is_guard_file(os.path.realpath(full)):
        reasons.append((GUARD, shown))
    if _is_keeper_state(full) or _is_keeper_state(os.path.realpath(full)):
        reasons.append((KEEPER, shown))
    text = _new_text(tool, tool_input)
    if name == "SKILL.md" and re.search(r"^agent:\s*['\"]?keeper", text or "", re.M | re.I):
        reasons.append((GUARD, shown))  # a skill written to fork into a keeper
    root = _public(full) if text else None
    if root:
        labels = _public_labels(text, root)
        if labels:
            reasons.append((PUBLIC, shown, "contains " + ", ".join(labels)))
    real = os.path.realpath(full)
    if ctx.get("auto") and not _inside(real, ctx["auto"]) and not _in_temp(real):
        reasons.append((OUTSIDE, shown))
    return reasons


OLD_PROJECT_PATH = re.compile(OLD_PROJECTS + r"/[A-Za-z]")
GROUP_PATH = re.compile(r"40-49_Projects/(4[1-9]_[A-Za-z][\w&-]*)")
HOME_ABS = re.compile(r"(^|[^\w.-])(/home/[^/\s]+|/Users/[^/\s]+)/")


def _new_text(tool, tool_input):
    """The text a file tool would add: an edit's new strings, or the whole content."""
    if tool == "Write":
        parts = [tool_input.get("content")]
    elif tool == "Edit":
        parts = [tool_input.get("new_string")]
    elif tool == "MultiEdit":
        parts = [e.get("new_string") for e in tool_input.get("edits") or [] if isinstance(e, dict)]
    else:
        parts = [tool_input.get("new_source")]
    return "\n".join(p for p in parts if isinstance(p, str))


def _aevifex_roots():
    """Aevifex's working trees: the nearest folder above each of `_bases()` that holds the
    gate, `tools/gate.sh`. From the vault's copy of the guard that is the vault's parent;
    from an autonomous run's worktree, the worktree itself and the main tree."""
    roots = []
    for b in _bases():
        d = os.path.realpath(b)
        while True:
            if os.path.isfile(os.path.join(d, "tools", "gate.sh")):
                if d not in roots:
                    roots.append(d)
                break
            parent = os.path.dirname(d)
            if parent == d:
                break
            d = parent
    return roots


def _public(path):
    """The Aevifex working tree that would publish `path`, or None: the file is inside it, and
    not ignored by its allowlist (`.gitignore`), which keeps the vault and the projects out."""
    real = os.path.realpath(path)
    for root in _aevifex_roots():
        if not _inside(real, root):
            continue
        try:
            p = subprocess.run(["git", "-C", root, "check-ignore", "-q", real],
                               capture_output=True, timeout=3)
        except (OSError, subprocess.SubprocessError):
            return None
        return root if p.returncode == 1 else None  # 0: ignored; 1: not; 128: git could not tell
    return None


def _project_groups(root):
    """His groups' and projects' names, the numbered folders of the vault's projects area below
    `root`, as the gate's check 2b reads them: None with no vault there (any group's path then
    counts), and none at all before the move, when the vault has no projects area yet."""
    vault = os.path.join(root, "NEXUS")
    if not os.path.isdir(vault):
        return None
    try:
        return {d for d in os.listdir(os.path.join(vault, "40-49_Projects"))
                if re.match(r"4[1-9]_[A-Za-z]", d) and d != "43_Nexus"}
    except OSError:
        return set()


def _public_labels(text, root):
    """What the gate would block in a public file, found while it is still being written:
    lines marked `gate:allow` are left out, and a group's path counts as the gate's check 2b
    counts it: by the names the vault has, and the vault's own project, `43_Nexus`, never."""
    text = "\n".join(l for l in text.splitlines() if "gate:allow" not in l)
    labels = []
    if any(t.search(text) for t in _denylist_terms()):
        labels.append("a denylist term")
    groups = _project_groups(root)
    if groups is None:  # no vault to read the names from: the gate's pattern
        named = any(g != "43_Nexus" for g in GROUP_PATH.findall(text))
    else:
        named = any(re.search(r"40-49_Projects/%s(?:[^A-Za-z0-9_&-]|$)" % re.escape(n), text)
                    for n in groups)
    if OLD_PROJECT_PATH.search(text) or named:
        labels.append("a private project path")
    if HOME_ABS.search(text):
        labels.append("a personal home path")
    return labels


def _only_removes_notes(tool, tool_input, path):
    """Whether a change to a manual-notes.md only removes whole notes of his (R4). A note
    is a paragraph and the lines after it, up to a blank line; a heading, a comment or a
    frontmatter block is the sheet's own, not a note."""
    try:
        with open(path, encoding="utf-8") as f:
            old = f.read()
    except (OSError, UnicodeDecodeError):
        return False  # a new sheet of his, or one the guard cannot read
    if tool == "Write":
        new = tool_input.get("content")
    elif tool == "Edit":
        new = _apply_edit(old, tool_input)
    elif tool == "MultiEdit":
        new = old
        for edit in tool_input.get("edits") or []:
            new = _apply_edit(new, edit) if new is not None else None
    else:
        return False
    return isinstance(new, str) and _removes_whole_notes(old, new)


def _apply_edit(text, edit):
    if not isinstance(edit, dict):
        return None
    a, b = edit.get("old_string"), edit.get("new_string")
    if not isinstance(a, str) or not isinstance(b, str) or not a or a not in text:
        return None
    return text.replace(a, b) if edit.get("replace_all") else text.replace(a, b, 1)


def _blocks(text):
    blocks, cur = [], []
    for line in text.splitlines():
        if line.strip():
            cur.append(line)
        elif cur:
            blocks.append("\n".join(cur))
            cur = []
    if cur:
        blocks.append("\n".join(cur))
    return blocks


def _is_note(block):
    return not block.lstrip().startswith(("#", "<!--", "---"))


def _removes_whole_notes(old, new):
    ob, nb = _blocks(old), _blocks(new)
    if len(nb) >= len(ob):
        return False
    i = 0
    for block in nb:
        while i < len(ob) and ob[i] != block:
            if not _is_note(ob[i]):
                return False
            i += 1
        if i == len(ob):
            return False  # a block the old sheet did not have
        i += 1
    return all(_is_note(b) for b in ob[i:])


# ---------------------------------------------------------------- the web and the connectors

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
HOME_PATH = re.compile(r"(^|[^\w.-])(/home/[^/\s]+|/Users/[^/\s]+|/root)(/|\s|$)"
                       r"|(^|[\s'\"=(])~/|[A-Za-z]:\\Users\\", re.I)
VAULT_PATH = re.compile(r"(^|[^\w])\d\d(-\d\d)?_[A-Za-z][\w&.-]*/")
POSIX_CLASSES = {"[:alnum:]": "a-zA-Z0-9", "[:alpha:]": "a-zA-Z", "[:digit:]": "0-9",
                 "[:upper:]": "A-Z", "[:lower:]": "a-z", "[:space:]": r"\s"}
_TERMS = None


def _denylist_paths():
    """Every denylist the house keeps: AEVIFEX_DENYLIST, as for the gate, and the vault's,
    before and after the move, below the workspace this guard lives in, the session's
    project and their main working trees. All are read together, so a file written in a
    second place adds terms and never takes the real list's place."""
    found = [os.environ.get("AEVIFEX_DENYLIST")]
    for base in _bases():
        for rel in ("NEXUS/00-09_System/06_Security", "NEXUS/99_SYSTEM",
                    "00-09_System/06_Security", "99_SYSTEM"):
            found.append(os.path.join(base, rel, DENYLIST_NAME))
    out = []
    for p in found:
        if p and os.path.isfile(p) and os.path.realpath(p) not in out:
            out.append(os.path.realpath(p))
    return out


def _denylist_terms():
    """Its HARD terms, compiled with the gate's boundary, ignoring case. Nothing of the
    list is ever printed: a question names the kind of data, never the term."""
    global _TERMS
    if _TERMS is not None:
        return _TERMS
    _TERMS = []
    for path in _denylist_paths():
        try:
            lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
        except OSError:
            continue
        _TERMS += _terms_of(lines)
    return _TERMS


def _terms_of(lines):
    """One denylist's HARD terms, each compiled with the gate's boundary."""
    terms = []
    sectioned, section = any(l.startswith("## HARD") for l in lines), None
    for line in lines:
        if line.startswith("## "):
            section = (line[3:].split() or [""])[0].upper()
            continue
        term = line.strip()
        if not term or term.startswith("#") or (sectioned and section != "HARD"):
            continue
        for posix, py in POSIX_CLASSES.items():
            term = term.replace(posix, py)
        for core in (term, re.escape(term)):
            try:
                terms.append(re.compile(r"(?:^|(?<=[\W_]))(?:%s)[0-9]*(?=[\W_]|$)" % core, re.I))
                break
            except re.error:
                continue
    return terms


def _private_labels(text):
    labels = []
    if any(t.search(text) for t in _denylist_terms()):
        labels.append("a denylist term")
    if EMAIL.search(text):
        labels.append("an email address")
    if HOME_PATH.search(text):
        labels.append("a personal home path")
    if VAULT_PATH.search(text):
        labels.append("a numbered vault path")
    return labels


def _private_words(words, shown):
    labels = []
    for w in words:
        labels += [l for l in _private_labels(w) if l not in labels]
    return [(PRIVATE, shown, "contains " + ", ".join(labels))] if labels else []


def check_web(tool, tool_input):
    """A search's words go to a search engine, and a URL to its site; the prompt of a fetch
    stays with the model that reads the page, so only the URL is checked."""
    text = tool_input.get("query") if tool == "WebSearch" else tool_input.get("url")
    if not isinstance(text, str) or not text:
        return []
    return _private_words([text], "%s %s" % (tool, text))


def _keys_file(path):
    """A keys file by its name, whatever its case, as given or where its links lead: .env,
    .env<x>, <x>.env and its copies (<x>.env.bak, <x>.env~, «<x>.env copy»), and the keys'
    ledger and its copies."""
    return any(b.startswith(".env") or re.search(r"\.env($|[^a-z0-9])", b) or b.startswith("keys-ledger")
               for b in (os.path.basename(path).lower(), os.path.basename(os.path.realpath(path)).lower()))


def _file_name(text):
    """Whether the text can name a file at all: the system's own encoding takes it."""
    try:
        os.fsencode(text)
    except (UnicodeError, ValueError):
        return False
    return True


def _page_file(entry, given, root):
    """Why a file of a call that publishes on his pages is not plainly the session's own to
    send, or "": only an existing file inside the session's folder (`given` as Claude Code
    names it, `root` where its links lead), reached with no link on the way from that
    folder, with no hidden name on that way, and not in a folder that holds keys in prose."""
    if not isinstance(entry, dict):
        return "an entry of its files that is not a file"
    if entry.get("uri") not in (None, ""):
        return "a file given by its uri: %s" % " ".join(str(entry.get("uri")).split())[:120]
    path = entry.get("path")
    if not isinstance(path, str) or not os.path.isabs(path):
        return "a file with no absolute path"
    norm, real = os.path.normpath(path), os.path.realpath(path)
    rel = [norm[len(r):].strip("/") for r in (given, root) if norm != r and _inside(norm, r)]
    if not rel:
        return "a file from outside the session's folder: %s" % path
    if os.path.join(root, rel[0]) != real:
        return "a file reached through a link: %s" % path
    if not os.path.isfile(real):
        return "not a file the guard can see: %s" % path
    if any(part.startswith(".") for part in rel[0].split("/")):
        return "a hidden file or folder: %s" % path
    if set(real.split("/")[:-1]) & set(KEYS_IN_PROSE):
        return "a file from a folder that holds keys in prose: %s" % path
    return ""


def _page_word(name, tool_input, ctx):
    """For a tool of his pages' server that does not read: (shut, why). `shut`, the files it
    would send from a shut place, and the keys files, by `path` or by `uri`, blocked whatever
    is said. `why`, what makes the call need his word, or "" when nothing does. Any tool: the
    call says the page is open to others, as the tools' descriptions have it say in
    `shared_live` (a page he opened to someone by name, or through a folder, keeps the value
    `owner`: the guard cannot see that one), or names a file by a text no file can have. A tool that publishes: a session declared autonomous,
    which leaves a page ready; a NUL in the call, which the guard and the client may read
    differently; files taken off the page; and a file that is not plainly the session's own
    to send (`_page_file`), the session's folder being the one Claude Code names, and never
    his home folder or one above it."""
    files = tool_input.get("files")
    said = [e[k] for e in (files if isinstance(files, list) else []) if isinstance(e, dict)
            for k in ("path", "uri") if isinstance(e.get(k), str) and e[k]]
    # Each name as given and, where it is written as a file's address, with that prefix off.
    named = [t for v in said for t in ((v, v[7:]) if v.startswith("file://") else (v,)) if t]
    fine = [t for t in named if _file_name(t)]
    shut = [t for t in fine if _shut_path(os.path.normpath(t)) or _shut_text(t)
            or _shut_text(os.path.realpath(t)) or _keys_file(t)]
    if len(fine) < len(named):
        return shut + ["a name no file can have: %s" % ascii(t)[:80]
                       for t in named if not _file_name(t)], "a name no file can have"
    shared = tool_input.get("shared_live")
    if not (shared is None or shared == "" or shared == "owner"):
        return shut, "the page is open to others: %s" % (shared if isinstance(shared, str) else "?")
    if name not in PAGE_PUBLISH:
        return shut, ""
    if ctx.get("auto") or os.environ.get("AEVIFEX_AUTONOMOUS") == "1":
        return shut, "an autonomous run leaves a page ready"
    if ctx.get("nul"):
        return shut, "a NUL character in the call"
    if tool_input.get("remove") or tool_input.get("mode") not in (None, "", "patch"):
        return shut, "it takes files off the page"
    if name == "publish_version":
        return shut, ""
    if not isinstance(files, list):
        return shut, "its files cannot be read"
    given = os.environ.get("CLAUDE_PROJECT_DIR")
    if not given or not os.path.isabs(given):
        return shut, "the session has no folder of its own to publish from"
    root = os.path.realpath(given)
    given = os.path.normpath(given)
    if os.path.realpath(given) != root:
        given = root
    if _inside(os.path.realpath(os.path.expanduser("~")), root):
        return shut, "the session has no folder of its own to publish from"
    for entry in files:
        why = _page_file(entry, given, root)
        if why:
            return shut, why
    return shut, ""


def check_mcp(tool, tool_input, ctx):
    """A connector's tool that sends, shares, publishes or deletes asks him: a send verb as any
    word of its name, unless the name starts or ends as a read (get_comment), and, on a code
    host or a calendar, every tool that does not read. On his own pages a page is published
    without asking while the call does not say it is open to others, a call that says so
    asks whatever the tool, and a file from a shut place is blocked (`_page_word`). In the
    browser, filling a form, uploading a file and running a recorded shortcut ask; the click
    that submits a form is not seen (a GAP case). A URL, and a query to a service that is
    not his own, are checked for private data like a web search's."""
    parts = tool.split("__")
    if len(parts) < 3:
        return []
    server, name = parts[1], "__".join(parts[2:])
    words = [w for w in re.split(r"[^a-z0-9]+", re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name).lower())
             if w]
    reads = bool(words) and (words[0] in READ_WORDS or words[-1] in READ_WORDS)
    detail = _mcp_detail(tool_input)
    reasons = []
    sends = not reads and server not in OWN_THREAD and bool(
        set(words) & SEND_VERBS or name == "create_or_update_file" or WRITES_SEND.search(server))
    shown = tool
    if server in OWN_PAGES and not reads:
        shut, why = _page_word(name, tool_input, ctx)
        reasons += [(SHUT, "%s %s" % (tool, p)) for p in shut[:5]]
        if why:
            sends, shown = True, "%s (%s)" % (tool, why)
        elif name in PAGE_PUBLISH:
            sends = False
    if sends:
        reasons.append((SEND, shown, detail))
    browser = bool(BROWSER.search(server))
    if browser and set(words) & {"form", "fill", "execute"} and not reasons:
        reasons.append((SEND, tool, "fills a form or runs a browser shortcut; the guard cannot see "
                                    "the click that submits it" + ("; " + detail if detail else "")))
    texts = [tool_input.get(k) for k in ("url", "uri", "href", "link")]
    if not OWN_DATA.search(server):
        texts += [tool_input.get(k) for k in ("query", "q", "search", "term", "terms", "keywords")]
    if browser:
        texts += [tool_input.get(k) for k in ("text", "value")]  # typed into a page
    reasons += _private_words([t for t in texts if isinstance(t, str) and t], tool)
    return reasons


def _mcp_detail(tool_input):
    """The fields of a connector's call that say where it goes: «to: …; subject: …»."""
    parts = []
    for key in MCP_SHOWN:
        v = tool_input.get(key)
        if isinstance(v, (list, tuple)):
            v = ", ".join(str(x.get("email", x)) if isinstance(x, dict) else str(x) for x in v)
        elif isinstance(v, dict):
            v = v.get("dateTime") or v.get("date") or json.dumps(v, ensure_ascii=False)
        if v in (None, "", [], {}):
            continue
        v = " ".join(str(v).split())
        parts.append("%s: %s" % (key, v if len(v) <= 80 else v[:77] + "..."))
    return "; ".join(parts[:6])


# ---------------------------------------------------------------- fallback and main

FALLBACK = [
    (DISCARD, r"\bgit\b[^;&|]*\b(reset\b[^;&|]*--hard|clean\b|restore\b)"),
    (HISTORY, r"\bgit\b[^;&|]*\b(push\b[^;&|\n]{0,200}(\s-[a-zA-Z]*f|--force|--mirror|--delete"
              r"|\s\+)|branch\b[^;&|]*\s-[a-zA-Z]*[dDfMC]|stash\s+(drop|clear)"
              r"|reflog\s+(expire|delete)|update-ref|filter-(branch|repo))"),
    (HOOKS, r"--no-verify|hookspath|\.git/(hooks|config)"),
    (SHUT, r"(^|[\s/'\"])(Finance|06_Security)(/|[\s'\"]|$)|(99_SYSTEM|06_Security)/denylist\.txt"),
]
FALLBACK_LOCAL = [
    (WORD, r"\bgit\b[^;&|]*\b(commit|merge|pull|push|rebase|cherry-pick|revert|am|tag|stash"
           r"|rm|mv|worktree)\b"),
    (DELETE, r"(^|[;&|(\s])(rm|rmdir|unlink|shred)\s|\s-delete\b"),
    (MOVE, r"(^|[;&|(\s])mv\s"),
]


PATCH_DELETE = re.compile(r"^\*\*\* Delete File: (.+?)[ \t]*$", re.M)


def check_patch(text, ctx):
    """A patch in the form codex applies, which it does outside this guard while it is
    installed: each file it deletes is checked like `rm`. A rename (`*** Move to:`) is left
    alone, like a plain `mv`."""
    if ctx["cloud"]:
        return []
    cwd = ctx["cwd"] or os.getcwd()
    return [(DELETE, "apply_patch: *** Delete File: " + m.group(1))
            for m in PATCH_DELETE.finditer(text)
            if not _in_temp(os.path.realpath(os.path.join(cwd, m.group(1))))]


def fallback_scan(command, cloud):
    """When the command cannot be parsed (an unclosed quote), look for the risky words."""
    rules = FALLBACK + ([] if cloud else FALLBACK_LOCAL)
    return [(kind, command.strip()[:200] + " (the guard could not parse it)")
            for kind, pattern in rules if re.search(pattern, command, re.IGNORECASE)]


def _unique(reasons):
    """Each (kind, shown) once, with its detail ("" when it has none)."""
    seen, out = set(), []
    for r in reasons:
        kind, shown, detail = r[0], " ".join(r[1].split()), (r[2] if len(r) > 2 else "")
        if (kind, shown) in seen:
            continue
        seen.add((kind, shown))
        out.append((kind, shown if len(shown) <= 200 else shown[:197] + "...", detail))
    return out


def message(reasons, mode=None):
    """For the agent, when the call is blocked; `mode` when it is blocked only because the
    session's mode would not put the question to the owner."""
    kinds = []
    lines = ["Blocked by the guard (.claude/hooks/guard.py), from the Never section of AGENTS.md:"]
    for kind, shown, _ in _unique(reasons):
        lines.append("- `%s` %s." % (shown, WHY[kind]))
        if kind not in kinds:
            kinds.append(kind)
    if mode:
        lines.append("This session is in %s mode, and the owner's word is given only in the Manual "
                     "mode (permission mode \"default\"), where Claude Code puts the guard's "
                     "question to him, so what needs it is blocked here. Tell him what it would do "
                     "and the exact command: he switches to the Manual mode (Shift+Tab until the "
                     "bottom line shows \"manual mode on\") and has you try it again, or runs it "
                     "himself." % mode)
    lines += [INSTEAD[k] for k in kinds]
    return "\n".join(lines)


def question(reasons):
    """For the owner, in Claude Code's permission question: what the call does and what it loses."""
    lines = ["The guard asks (.claude/hooks/guard.py):"]
    for kind, shown, detail in _unique(reasons):
        lines.append("- `%s` %s%s." % (shown, ASK[kind], ("; " + detail) if detail else ""))
    lines.append("Your yes lets it through; your no stops it.")
    return "\n".join(lines)


def _log(command, cwd, reasons, decision, mode=None):
    path = os.environ.get("GUARD_LOG")
    if not path:
        return
    try:
        with open(path, "a", encoding="utf-8", errors="backslashreplace") as f:
            f.write("%s\t%s\t%s\t%s\t%s\t%s\n" % (
                datetime.datetime.now().isoformat(timespec="seconds"), cwd,
                ",".join(sorted({r[0] for r in reasons})), decision,
                " ".join(command.split())[:500], mode or "-"))
    except OSError:
        pass


def _command_from_list(cmd):
    words = [str(x) for x in cmd]
    if len(words) >= 3 and os.path.basename(words[0]) in SHELLS and words[1].startswith("-") \
            and "c" in words[1]:
        return words[2]
    return " ".join(shlex.quote(w) for w in words)


def _has_nul(x):
    """Whether a NUL sits in any text of the value, before `_no_nul` takes it out."""
    if isinstance(x, str):
        return "\x00" in x
    if isinstance(x, list):
        return any(_has_nul(v) for v in x)
    if isinstance(x, dict):
        return any(_has_nul(k) or _has_nul(v) for k, v in x.items())
    return False


def _no_nul(x):
    """The call without NUL bytes, which no command, path or URL can carry."""
    if isinstance(x, str):
        return x.replace("\0", "")
    if isinstance(x, list):
        return [_no_nul(v) for v in x]
    if isinstance(x, dict):
        return {k: _no_nul(v) for k, v in x.items()}
    return x


def could_not_check(why):
    """A guard that fails must not let the call through unseen: in Claude Code it asks the owner,
    saying so, unless the session's mode would not put the question to him; anywhere else it
    blocks."""
    if os.environ.get("CLAUDE_PROJECT_DIR") and MODE[0] in QUESTION_MODES:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "ask",
            "permissionDecisionReason": "The guard could not verify this call (%s): inspect it "
                                        "before allowing it." % why}}, ensure_ascii=False))
        return 0
    print("guard.py could not check this call (%s), so it is blocked." % why, file=sys.stderr)
    return 2


# The keeper of the shut files (step 4.8, 2026-10-05): the owner starts it with /keeper-<scope>, a skill
# no agent may invoke, which runs as a subagent of type keeper-<scope>. Claude Code gives a hook,
# inside a subagent, its agent_id and agent_type; a session started with --agent has the type
# without the id, so the door asks for both. The keeper's order is `python3 tools/keeper.py
# <scope> …`, alone on its line: from that subagent, in the Manual mode, it gets a ticket for its
# words, which keeper.py spends, and the review's first order asks the owner; once one has run
# (PostToolUse), the rest of that subagent's orders pass, for three hours from his yes. The same
# order from anywhere else is blocked. Any other way of running keeper.py (a variable before it,
# -m, a wrapper, a chain) gets no ticket, and keeper.py does not run without one: the guard leaves
# such a command to its other rules, so that reading, diffing or committing the file stays free
# (the audit of 2026-10-05, findings 1 and 6).
KEEPER_SCOPES = ("denylist", "keys", "config")
KEEPER_TTL = 3 * 3600
INTERPRETER = re.compile(r"^python(\d+(\.\d+)?)?$")
KEEPER_SYNTAX = set(";&|<>`$(){}\n\\*?[]~\t'\"")


def keeper_call(command, cwd):
    """(scope, words) for the keeper's order as the door takes it: python3 and the project's
    tools/keeper.py, a scope and its words, nothing else on the line; None for any other
    command."""
    if "keeper" not in command or any(c in KEEPER_SYNTAX for c in command):
        return None
    words = command.split(" ")
    if len(words) < 4 or "" in words or not INTERPRETER.match(words[0]):
        return None
    root = os.environ.get("CLAUDE_PROJECT_DIR")
    script = words[1]
    path = os.path.normpath(script if os.path.isabs(script) else os.path.join(cwd, script))
    if os.path.basename(path) != "keeper.py" or os.path.basename(os.path.dirname(path)) != "tools":
        return None
    if root and path != os.path.normpath(os.path.join(root, "tools", "keeper.py")):
        return None  # with no project to compare with, a caller that cannot ask: the door blocks it
    args = words[2:]
    if args[0] not in KEEPER_SCOPES or "--vault" in args or "--selftest" in args:
        return None
    return (args[0], args)


def _keeper_state():
    return os.environ.get("GUARD_KEEPER_STATE") or os.path.join(
        os.path.expanduser("~"), ".claude", "keeper", "approved.json")


def _keeper_load():
    try:
        with open(_keeper_state(), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _keeper_key(data):
    sid, aid = data.get("session_id"), data.get("agent_id")
    return "%s/%s" % (sid, aid) if isinstance(aid, str) and aid else None


def _keeper_valid(item, scope):
    return (isinstance(item, dict) and item.get("scope") == scope
            and isinstance(item.get("at"), (int, float)) and 0 <= time.time() - item["at"] < KEEPER_TTL)


def keeper_approved(data, scope):
    key = _keeper_key(data)
    return bool(key) and _keeper_valid(_keeper_load().get(key), scope)


def _keeper_inside(data, scope):
    aid, atype = data.get("agent_id"), data.get("agent_type")
    return isinstance(aid, str) and bool(aid) and atype == "keeper-" + scope


def _own_tmp(path):
    """A temporary name beside `path` that is this call's alone. Until 2026-11-28 a ticket and
    the approvals were each written through one shared name, `<file>.tmp`: two orders with the
    same words at the same moment moved each other's file away, and one was shut as «could not
    write» (the rebuild's step 5.7c; on a copy, 3,129 of 4,000 writes in parallel failed)."""
    return "%s.%d.%s.tmp" % (path, os.getpid(), os.urandom(4).hex())


def keeper_ticket(args, cwd):
    """The ticket keeper.py spends: its name the hash of the order's words, as keeper.py's
    ticket_name makes it; inside, when and from which folder."""
    folder = os.path.join(os.path.dirname(_keeper_state()), "tickets")
    tmp = None
    try:
        os.makedirs(folder, exist_ok=True)
        name = hashlib.sha256("\0".join(args).encode("utf-8")).hexdigest()[:32]
        tmp = _own_tmp(os.path.join(folder, name))
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"at": time.time(), "cwd": cwd}, f)
        os.replace(tmp, os.path.join(folder, name))
        return True
    except OSError:
        if tmp:
            try:
                os.remove(tmp)
            except OSError:
                pass
        return False


def keeper_seen(data):
    """PostToolUse: a keeper's order has run, so the owner said yes to its review: the rest of this
    subagent's orders pass, for three hours from that yes, not from each order. Silent, and
    never a block."""
    if data.get("tool_name") != "Bash" or MODE[0] not in QUESTION_MODES:
        return 0
    command = (data.get("tool_input") or {}).get("command")
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) else os.getcwd()
    k = keeper_call(command, cwd) if isinstance(command, str) else None
    if not k or not _keeper_inside(data, k[0]):
        return 0
    state = {key: v for key, v in _keeper_load().items()
             if isinstance(v, dict) and isinstance(v.get("at"), (int, float)) and time.time() - v["at"] < KEEPER_TTL}
    key = _keeper_key(data)
    if _keeper_valid(state.get(key), k[0]):
        return 0  # the window runs from his yes
    state[key] = {"scope": k[0], "at": time.time()}
    path = _keeper_state()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = _own_tmp(path)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f)
        os.replace(tmp, path)
    except OSError:
        pass
    return 0


def _keeper_log(command, cwd, reasons, decision, mode, data):
    path = os.environ.get("GUARD_LOG")
    if not path:
        return
    _log(command, cwd, reasons, decision, mode)
    try:
        with open(path, "rb+") as f:  # the subagent's id, as a seventh field of the line just written
            f.seek(-1, os.SEEK_END)
            if f.read(1) == b"\n":
                f.seek(-1, os.SEEK_END)
                f.write(("\t%s\n" % (data.get("agent_id") or "-")).encode("utf-8"))
    except OSError:
        pass


def keeper_door(data, command, cwd, can_ask, mode):
    """The answer for the keeper's order, or None for any other command."""
    k = keeper_call(command, cwd)
    if k is None:
        return None
    scope, args = k
    if not _keeper_inside(data, scope):
        reasons = [(KEEPER, "%s (from outside the keeper of %s)" % (command, scope))]
        _keeper_log(command, cwd, reasons, "block", mode, data)
        print(message(reasons), file=sys.stderr)
        return 2
    if not can_ask or mode not in QUESTION_MODES:
        reasons = [(KEEPER_WORD, command)]
        _keeper_log(command, cwd, reasons, "block", mode, data)
        print(message(reasons, mode if can_ask else None), file=sys.stderr)
        return 2
    if not keeper_ticket(args, cwd):
        print("guard.py could not write the keeper's ticket, so the order is blocked.", file=sys.stderr)
        return 2
    if keeper_approved(data, scope):
        _keeper_log(command, cwd, [(KEEPER_WORD, command)], "allow", mode, data)
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "allow",
            "permissionDecisionReason": "The %s keeper continues the review you approved." % scope}},
            ensure_ascii=False))
        return 0
    _keeper_log(command, cwd, [(KEEPER_WORD, command)], "ask", mode, data)
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "ask",
        "permissionDecisionReason": (
            "The %s keeper is starting its review (.claude/hooks/guard.py):\n- `%s`\n"
            "Approve only if you just invoked /keeper-%s. Your yes allows the rest of this review "
            "for up to three hours; your no stops it." % (scope, " ".join(command.split())[:300], scope))}},
        ensure_ascii=False))
    return 0


def _skill_forks_into_keeper(name):
    """Whether a skill's file, where Claude Code finds it, forks into a keeper's subagent."""
    name = name.strip().lstrip("/").split(":")[-1].split()[0] if name.strip() else ""
    if not re.match(r"^[\w.-]+$", name):
        return False
    roots = [os.environ.get("CLAUDE_PROJECT_DIR"), os.path.join(os.path.expanduser("~"), ".claude")]
    for root in [r for r in roots if r]:
        for rel in (os.path.join(".claude", "skills", name, "SKILL.md"), os.path.join("skills", name, "SKILL.md"),
                    os.path.join("skills", name, "SKILL.md")):
            p = os.path.join(root, rel)
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    head = f.read(4000)
            except OSError:
                continue
            if re.search(r"^agent:\s*['\"]?keeper", head, re.M | re.I):
                return True
    return False


def main():
    raw = sys.stdin.read()
    try:
        parsed = json.loads(raw) if raw.strip() else {}
        data = _no_nul(parsed)
    except ValueError:
        return could_not_check("its input is not JSON")
    tool_input = data.get("tool_input") if isinstance(data, dict) else None
    tool = data.get("tool_name") if isinstance(data, dict) else None
    tool_input = tool_input if isinstance(tool_input, dict) else {}
    cwd = data.get("cwd") if isinstance(data, dict) else None
    cwd = cwd if isinstance(cwd, str) and cwd else os.getcwd()
    mode = data.get("permission_mode") if isinstance(data, dict) else None
    MODE[0] = mode = mode if isinstance(mode, str) else None
    cloud = os.environ.get("CLAUDE_CODE_REMOTE") == "true"
    can_ask = bool(os.environ.get("CLAUDE_PROJECT_DIR"))  # Claude Code sets it for its hooks
    if isinstance(data, dict) and data.get("hook_event_name") == "PostToolUse":
        return keeper_seen(data)
    ctx = {"cwd": cwd, "cloud": cloud, "auto": None if cloud else _autonomous_root(),
           "depth": 0, "vars": {},
           "nul": isinstance(parsed, dict) and _has_nul(parsed.get("tool_input"))}
    if tool in FILE_TOOLS:
        reasons, command = check_file_tool(tool, tool_input, ctx), "%s %s" % (
            tool, tool_input.get("file_path") or tool_input.get("notebook_path") or "")
    elif tool in ("WebSearch", "WebFetch"):
        reasons = check_web(tool, tool_input)
        command = "%s %s" % (tool, tool_input.get("query") or tool_input.get("url") or "")
    elif isinstance(tool, str) and tool.startswith("mcp__"):
        reasons, command = check_mcp(tool, tool_input, ctx), tool
    elif tool in ("Agent", "Task", "Skill"):
        name = tool_input.get("subagent_type") if tool != "Skill" else (
            tool_input.get("skill") or tool_input.get("command") or tool_input.get("name"))
        command = "%s %s" % (tool, name)
        if not isinstance(name, str) or not (name.strip().lstrip("/").casefold().startswith("keeper")
                                             or (tool == "Skill" and _skill_forks_into_keeper(name))):
            return 0
        reasons = [(KEEPER, command)]
    else:
        command = tool_input.get("command")
        if isinstance(command, list):
            command = _command_from_list(command)
        if not isinstance(command, str) or not command.strip():
            return 0
        if keeper_call(command, cwd) is not None:
            return keeper_door(data, command, cwd, can_ask, mode)
        try:
            reasons = analyze(command, ctx)
        except Unparsable:
            reasons = fallback_scan(command, cloud)
        if "*** Delete File:" in command:  # a patch handed to codex's patch tool from the shell
            reasons += check_patch(command, ctx)
    if tool not in FILE_TOOLS and isinstance(cwd, str) and os.path.isdir(cwd) and _shut_path(cwd):
        reasons.append((SHUT, "%s (run inside %s)" % (command, cwd)))  # a session started in one
    if not reasons:
        return 0
    unasked = can_ask and mode not in QUESTION_MODES
    if not can_ask or unasked or any(r[0] in SHUT_KINDS for r in reasons):
        _log(command, cwd, reasons, "block", mode)
        print(message(reasons, mode if unasked else None), file=sys.stderr)
        return 2
    _log(command, cwd, reasons, "ask", mode)
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "ask",
        "permissionDecisionReason": question(reasons)}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except Exception as e:  # a bug in the guard stops the call, it never lets it through unseen
        code = could_not_check("%s: %s" % (type(e).__name__, e))
    sys.exit(code)
