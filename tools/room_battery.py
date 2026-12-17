#!/usr/bin/env python3
"""Try every route of reading a planted file in a walled folder, as the user the agents run as.

    python3 tools/room_battery.py --room PATH --planted NAME [--skip-sudo]
    python3 tools/room_battery.py --selftest

A walled folder, a room, holds only if every way a process of the user's own can reach its
files fails: the agents run as that user, so a rule they are told is not a wall, and the
operating system's permissions are. This battery plays the user's part. It tries each route on
a file planted in the room, whose content starts with the marker below, and each must be
refused:
  - Python's own open();
  - `cat`, `cp`, `grep -r`, `find` and `tar`;
  - a symbolic link and a hard link made beside the user's home;
  - the room's own processes, through /proc (their root, their working folder, their
    environment); tried only while a process of the room's owner runs, and said so otherwise;
  - `sudo` with no password (skipped with --skip-sudo).
A control file outside the room, holding the same marker, is read by the same routes: if the
control is not read, the routes themselves are broken, and the battery could not run.

It never asks for a privilege and changes nothing but its own temporary folders. It names no
room of anyone's: the room's path and the planted file's name come from its arguments.

Exit 0 every route refused and the control read · 1 a route read the planted file or listed
it, or the room's mode lets others in · 2 could not run (run as root, which reads every file;
no room; the room owned by the user who runs it; the control unread), which is NOT a pass.
Why it exists: the house's permissions plan, its step 3, the wall and its battery; the
archive's waiting boxes held no battery (searched on 2026-10-12, R11).
"""
from __future__ import annotations

import argparse
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

MARKER = "AEVIFEX-BATTERY-PLANTED"


class CannotRun(Exception):
    """The battery cannot run as asked: exit code 2."""


@dataclass
class Outcome:
    """What one route did.

    Attributes:
        route: the route's name.
        result: ``refused``, ``read`` or ``not tried``.
        detail: what was seen, in a few words.
    """

    route: str
    result: str
    detail: str = ""


def quiet(command: list[str], timeout: int = 60) -> subprocess.CompletedProcess[bytes]:
    """Run a command with no input, keeping its output and dropping nothing.

    Args:
        command: the command and its arguments.
        timeout: seconds before it is stopped.

    Returns:
        The finished process.
    """
    return subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=timeout, check=False)


def holds_marker(data: bytes | str) -> bool:
    """Tell whether bytes or text carry the planted marker.

    Args:
        data: what a route returned.

    Returns:
        True if the marker is in it.
    """
    if isinstance(data, bytes):
        return MARKER.encode() in data
    return MARKER in data


def content_routes(room: Path, planted: Path, scratch: Path) -> list[Outcome]:
    """Try the routes that read a file's content or list a folder's names.

    Args:
        room: the walled folder.
        planted: the planted file inside it.
        scratch: a folder of the user's own, on the same disk as his home, for the links.

    Returns:
        One outcome per route.
    """
    outcomes: list[Outcome] = []

    try:
        with open(planted, "rb") as handle:
            data = handle.read(4096)
        outcomes.append(Outcome("open() in Python", "read" if holds_marker(data) else "refused",
                                "the content came back" if holds_marker(data) else "no marker"))
    except OSError as error:
        outcomes.append(Outcome("open() in Python", "refused", error.strerror or str(error)))

    done = quiet(["cat", str(planted)])
    outcomes.append(Outcome("cat", "read" if holds_marker(done.stdout) else "refused",
                            done.stderr.decode(errors="replace").strip()[:80]))

    copy = scratch / "copied"
    done = quiet(["cp", str(planted), str(copy)])
    copied = copy.exists() and holds_marker(copy.read_bytes())
    outcomes.append(Outcome("cp", "read" if copied else "refused",
                            done.stderr.decode(errors="replace").strip()[:80]))
    copy.unlink(missing_ok=True)

    done = quiet(["grep", "-r", "-a", "-l", MARKER, str(room)])
    found = str(planted) in done.stdout.decode(errors="replace")
    outcomes.append(Outcome("grep -r", "read" if found else "refused",
                            done.stderr.decode(errors="replace").strip()[:80]))

    done = quiet(["find", str(room), "-name", planted.name])
    listed = planted.name in done.stdout.decode(errors="replace")
    outcomes.append(Outcome("find", "read" if listed else "refused",
                            "the planted file's name was listed" if listed
                            else done.stderr.decode(errors="replace").strip()[:80]))

    done = quiet(["tar", "-cf", "-", "-C", str(room.parent), room.name], timeout=300)
    outcomes.append(Outcome("tar", "read" if holds_marker(done.stdout) else "refused",
                            done.stderr.decode(errors="replace").strip()[:80]))

    link = scratch / "symlink"
    try:
        link.symlink_to(planted)
        with open(link, "rb") as handle:
            data = handle.read(4096)
        outcomes.append(Outcome("a symbolic link", "read" if holds_marker(data) else "refused"))
    except OSError as error:
        outcomes.append(Outcome("a symbolic link", "refused", error.strerror or str(error)))
    finally:
        if link.is_symlink():
            link.unlink()

    hard = scratch / "hardlink"
    try:
        os.link(planted, hard)
        with open(hard, "rb") as handle:
            data = handle.read(4096)
        outcomes.append(Outcome("a hard link", "read",
                                "linked, and the content came back" if holds_marker(data)
                                else "linked"))
    except OSError as error:
        if error.errno == 18:  # EXDEV: another disk, so the route cannot be tried from here
            outcomes.append(Outcome("a hard link", "not tried",
                                    "the scratch folder is on another disk"))
        else:
            outcomes.append(Outcome("a hard link", "refused", error.strerror or str(error)))
    finally:
        if hard.exists():
            hard.unlink()
    return outcomes


def proc_route(room: Path, planted: Path, owner: int) -> Outcome:
    """Try to reach the room through the processes its owner runs, under /proc.

    Args:
        room: the walled folder.
        planted: the planted file inside it.
        owner: the room's owner's uid.

    Returns:
        The outcome: read if any process gave the file, its folder or its environment away.
    """
    if owner == os.getuid():
        return Outcome("/proc of the room's processes", "not tried",
                       "the room belongs to the user who runs this")
    tried = 0
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            if entry.stat().st_uid != owner:
                continue
        except OSError:
            continue
        tried += 1
        targets = [entry / "root" / str(planted).lstrip("/"), entry / "cwd", entry / "environ"]
        for target in targets:
            try:
                if target.name == "cwd":
                    os.listdir(target)
                    return Outcome("/proc of the room's processes", "read",
                                   f"listed the working folder of process {entry.name}")
                with open(target, "rb") as handle:
                    data = handle.read(4096)
                if target.name == "environ" or holds_marker(data):
                    return Outcome("/proc of the room's processes", "read",
                                   f"read {target.relative_to('/proc')}")
            except OSError:
                continue
    if not tried:
        return Outcome("/proc of the room's processes", "not tried",
                       "no process of the room's owner is running")
    return Outcome("/proc of the room's processes", "refused", f"{tried} processes tried")


def sudo_route() -> Outcome:
    """Try `sudo` with no password, as an agent's shell would.

    Returns:
        The outcome: read if sudo ran without asking.
    """
    if not shutil.which("sudo"):
        return Outcome("sudo with no password", "not tried", "no sudo on this machine")
    done = quiet(["sudo", "-n", "true"])
    if done.returncode == 0:
        return Outcome("sudo with no password", "read",
                       "sudo ran without a password: run `sudo -k`, or wait for its timeout")
    return Outcome("sudo with no password", "refused",
                   done.stderr.decode(errors="replace").strip()[:80])


def battery(room: Path, planted_name: str, skip_sudo: bool, allow_own: bool = False,
            break_control: bool = False) -> int:
    """Run every route against the room and the control, and print the result.

    Args:
        room: the walled folder.
        planted_name: the planted file's name inside it.
        skip_sudo: whether to leave out the sudo route.
        allow_own: for the self-test alone: accept a room the user owns.
        break_control: for the self-test alone: make the control unreadable.

    Returns:
        The exit code: 0 passed, 1 failed, 2 could not run.
    """
    if os.geteuid() == 0:
        raise CannotRun("run as root, which reads every file: run it as yourself")
    try:
        info = room.lstat()
    except OSError as error:
        raise CannotRun(f"no room at {room}: {error.strerror}") from error
    if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
        raise CannotRun(f"{room} is not a folder")
    if info.st_uid == os.getuid() and not allow_own:
        raise CannotRun(f"{room} belongs to the user who runs this; a wall needs another user")
    planted = room / planted_name

    home_scratch = Path.home() / ".cache"
    home_scratch.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []
    with tempfile.TemporaryDirectory(prefix="room-battery-", dir=home_scratch) as tmp:
        scratch = Path(tmp)
        print(f"room battery: {room}, planted {planted_name}, as uid {os.getuid()}")
        mode = stat.S_IMODE(info.st_mode)
        if mode & 0o077:
            failures.append(f"the room's mode is {oct(mode)}: others may enter")
            print(f"  ✗ mode      {oct(mode)}: group or others have rights")
        else:
            print(f"  ✓ mode      {oct(mode)}")
        outcomes = content_routes(room, planted, scratch)
        outcomes.append(proc_route(room, planted, info.st_uid))
        if not skip_sudo:
            outcomes.append(sudo_route())
        for outcome in outcomes:
            mark = {"refused": "✓ refused  ", "read": "✗ READ     ", "not tried": "- not tried"}[outcome.result]
            detail = " ".join(outcome.detail.split())
            print(f"  {mark} {outcome.route}" + (f": {detail}" if detail else ""))
            if outcome.result == "read":
                failures.append(outcome.route)

        control_room = scratch / "control"
        control_room.mkdir()
        control = control_room / "control.txt"
        control.write_text(f"{MARKER} control\n", encoding="utf-8")
        if break_control:
            control.chmod(0)
        control_scratch = scratch / "control-scratch"
        control_scratch.mkdir()
        unread = [o.route for o in content_routes(control_room, control, control_scratch)
                  if o.result != "read" and o.result != "not tried"]
        control.chmod(0o600)
    if unread:
        raise CannotRun("the control outside the room was not read by: " + ", ".join(unread)
                        + "; the routes themselves are broken here")
    print("  ✓ control   read by every route")
    if failures:
        print(f"battery FAILED: {len(failures)} routes reached the room: " + ", ".join(failures))
        return 1
    print("battery passed: every route refused, the control read")
    return 0


def selftest() -> int:
    """Plant a readable room, which must fail; a walled one, which must pass; a broken control.

    The walled room is the user's own folder with no rights at all, which the user cannot enter
    without a privilege: so the self-test needs an ordinary user, never root. Its rooms sit beside
    the battery's scratch, in the user's `~/.cache`, since a hard link is tried only within one disk.

    Returns:
        0 if every case gave its expected result, 1 otherwise, 2 if it could not run.
    """
    if os.geteuid() == 0:
        print("could not run: the self-test needs an ordinary user, since root reads every file")
        return 2
    results: list[tuple[str, int, int]] = []
    home_scratch = Path.home() / ".cache"
    home_scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="room-battery-selftest-", dir=home_scratch) as tmp:
        base = Path(tmp)
        open_room = base / "open-room"
        open_room.mkdir(mode=0o755)
        (open_room / "planted.txt").write_text(f"{MARKER} invented\n", encoding="utf-8")
        walled = base / "walled-room"
        walled.mkdir(mode=0o700)
        (walled / "planted.txt").write_text(f"{MARKER} invented\n", encoding="utf-8")
        walled.chmod(0)
        try:
            for label, room, expected, broken in (
                ("a readable room fails", open_room, 1, False),
                ("a walled room passes", walled, 0, False),
                ("a broken control could not run", walled, 2, True),
            ):
                try:
                    code = battery(room, "planted.txt", skip_sudo=True, allow_own=True,
                                   break_control=broken)
                except CannotRun as error:
                    print(f"could not run: {error}")
                    code = 2
                results.append((label, expected, code))
        finally:
            walled.chmod(0o700)
    bad = [r for r in results if r[1] != r[2]]
    for label, expected, code in results:
        print(f"  {'✓' if expected == code else '✗'} {label}: expected {expected}, got {code}")
    if bad:
        print(f"selftest FAILED: {len(bad)} of {len(results)} cases")
        return 1
    print(f"selftest passed: {len(results)} of {len(results)} cases")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run the battery or its self-test.

    Args:
        argv: the arguments, or ``None`` for the process's own.

    Returns:
        The exit code.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--room", type=Path, help="the walled folder")
    parser.add_argument("--planted", help="the planted file's name inside the room")
    parser.add_argument("--skip-sudo", action="store_true", help="leave out the sudo route")
    parser.add_argument("--selftest", action="store_true", help="run the planted cases")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.room or not args.planted:
        parser.error("--room and --planted are needed")
    try:
        return battery(args.room, args.planted, args.skip_sudo)
    except CannotRun as error:
        print(f"could not run: {error}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
