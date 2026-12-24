"""Which process a session lives in, and whether it is gone. Reads the process list only.

The record is kept in the private `result` table under a key no user can choose. Anything
that cannot be measured is None, and None never counts as gone."""
import calendar
import json
import os
from pathlib import Path
import subprocess
import time

SHELLS = {"sh", "bash", "zsh", "dash", "fish", "ksh", "tcsh", "csh", "login", "git"}
# Only these are taken for a session. Anything else between the program and this command may be a
# short-lived helper: recording that would make a living session look gone, so it stays unknown.
PROGRAMS = {"claude", "codex", "pi", "opencode"}
KEY = "session:process"
SLACK = 120  # Linux derives start times from the clock, so the same process may shift a little


def table():
    """{pid: (parent, start, name)}, or None when the list is not complete."""
    try:
        out = subprocess.run(["ps", "-axo", "pid=,ppid=,lstart=,comm="], text=True, capture_output=True,
                             errors="replace", env={**os.environ, "LC_ALL": "C", "TZ": "UTC0"}).stdout
        rows = {}
        for line in out.splitlines():
            pid, parent, *start, name = line.split(None, 7)
            began = calendar.timegm(time.strptime(" ".join(start), "%a %b %d %H:%M:%S %Y"))
            rows[int(pid)] = int(parent), began, os.path.basename(name.strip()).lstrip("-")
    except (OSError, ValueError):
        return None
    return rows if os.getpid() in rows and 1 in rows else None


def chain(rows, pid):
    """The process and its parents, without init."""
    found = []
    while pid > 1 and pid in rows and pid not in found:
        found.append(pid)
        pid = rows[pid][0]
    return found


def session(root=None):
    """The program this command was started from: its nearest parent that is a known one."""
    rows = table()
    for pid in chain(rows, os.getpid())[1:] if rows else ():
        _, began, name = rows[pid]
        if name in PROGRAMS:
            return {"pid": pid, "started": began, "name": name, "root": root}
    return None


def remember(db, sid, process):
    """Overwrite even with None: an older record must not speak for a resumed session."""
    # Written by Python: older SQLite versions round the time, and then no record would ever match.
    seen, = db.execute("SELECT seen FROM peer WHERE id=?", (sid,)).fetchone()
    db.execute("INSERT OR REPLACE INTO result VALUES(?,?,'',?)",
               (sid, KEY, json.dumps({"at": seen, "process": process})))


def recorded(db, sid):
    """The process behind the session's latest sign of life, not of an earlier one."""
    row = db.execute("""SELECT r.response,p.seen FROM result r JOIN peer p ON p.id=r.actor
                        WHERE r.actor=? AND r.key=?""", (sid, KEY)).fetchone()
    data = json.loads(row["response"]) if row else {}
    return data.get("process") if row and data["at"] == row["seen"] else None


def mine(db, process):
    """The caller's own sessions on every board of this repository, with their newest unread mail."""
    if not process:
        return []
    peers = db.execute("""SELECT id,grp,(SELECT coalesce(max(seq),0) FROM mail WHERE dst=peer.id AND ack IS NULL)
                          AS newest FROM peer WHERE state<>'offline' ORDER BY seen""").fetchall()
    return [{"group": p["grp"], "session": p["id"], "newest": p["newest"]} for p in peers
            if (found := recorded(db, p["id"])) and found["pid"] == process["pid"]
            and abs(found["started"] - process["started"]) <= SLACK]


def alive(rows, process):
    now = rows.get(process["pid"])
    return bool(now) and abs(now[1] - process["started"]) <= SLACK


def folders():
    """{pid: working directory} of this account's processes, or None when not measurable."""
    found = {}
    try:
        if Path("/proc/self/cwd").exists():
            for entry in Path("/proc").iterdir():
                if entry.name.isdigit():
                    try:
                        found[int(entry.name)] = os.readlink(entry / "cwd")
                    except OSError:
                        continue  # ended meanwhile, or another account's process
        else:
            out = subprocess.run(["lsof", "-a", "-d", "cwd", "-u", str(os.getuid()), "-Fpn"],
                                 text=True, capture_output=True, errors="replace").stdout
            for line in out.splitlines():
                if line[:1] == "p":
                    pid = int(line[1:])
                elif line[:1] == "n":
                    found[pid] = line[1:]
    except (OSError, ValueError, AttributeError):  # no os.getuid on Windows
        return None
    return found if os.getpid() in found else None


def working_in(rows, folder, others=()):
    """Who still runs inside the folder, apart from idle shells and this command's own parents.
    Another tab of the caller's terminal counts: the old session may have been reopened there.
    `others` are the remaining worktrees: one nested in this folder is not this folder."""
    places = folders()
    if places is None:
        return None
    own = set(chain(rows, os.getpid()))
    base = Path(os.path.realpath(folder))
    nested = [p for p in map(Path, map(os.path.realpath, others)) if p.is_relative_to(base) and p != base]
    return [{"pid": pid, "name": rows[pid][2]} for pid, place in sorted(places.items())
            if pid in rows and rows[pid][2] not in SHELLS and pid not in own
            and Path(os.path.realpath(place)).is_relative_to(base)
            and not any(Path(os.path.realpath(place)).is_relative_to(p) for p in nested)]
