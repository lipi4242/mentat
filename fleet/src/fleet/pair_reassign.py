"""Give the task of a vanished owner to someone else, only on the human owner's word.

Call inside the mailbox's BEGIN IMMEDIATE transaction, after the exact revision, generation
and checkpoint were matched. The old worktree is only looked at, never changed."""
import json
from pathlib import Path
import subprocess

from . import pair_mail, pair_match, pair_process
from .pair_status import STALE

UNKNOWN = """cannot determine whether the owner's process is gone, nothing was changed. A process \
record needs a session started locally, outside a restricted shell. The human owner can close the \
old session and then, in its worktree and with its session ID, run handover or release themselves \
(release if the task is paused)"""


def git(folder, *args):
    # Without optional locks even `git status` leaves the index file alone.
    result = subprocess.run(["git", "--no-optional-locks", "-c", "core.fsmonitor=false", *args],
                            cwd=folder, encoding="utf-8", capture_output=True, errors="surrogateescape")
    if result.returncode:
        raise ValueError("cannot read the Git state of the previous owner's worktree")
    return result.stdout


def worktrees(root, branch, last, rows):
    """State of the folder the owner last worked from and of the checkout that now holds the
    branch: one entry when they are the same. Refuses while anything still runs in either."""
    listed = {}
    for block in git(root, "worktree", "list", "--porcelain").strip().split("\n\n"):
        fields = dict(line.partition(" ")[::2] for line in block.split("\n"))
        listed[fields["worktree"]] = fields
    found = []
    for folder in dict.fromkeys([last, *(f for f in listed
                                         if listed[f].get("branch") == "refs/heads/" + branch)]):
        if not Path(folder).is_dir():
            found.append(dict(path=folder, missing=True))
            continue
        if folder not in listed:
            raise ValueError("cannot read the Git state of %s, nothing was changed" % folder)
        busy = pair_process.working_in(rows, folder, [f for f in listed if f != folder])
        if busy is None:
            raise ValueError("cannot determine who still works in the owner's worktree, nothing was changed")
        if busy:
            raise ValueError("still running in the owner's worktree: " +
                             ", ".join("%(name)s, pid %(pid)s" % b for b in busy))
        changes = git(folder, "status", "--porcelain", "-z", "--no-renames").split("\0")
        found.append(dict(path=folder, head=listed[folder].get("HEAD"),
                          branch=listed[folder].get("branch", "detached").removeprefix("refs/heads/"),
                          dirty=[c.encode(errors="replace").decode() for c in changes if c]))
    return found


def require_people(db, group, me, owner, successor, approver):
    """Caller, successor and approver are three parties: nobody hands a task to themselves."""
    agents = {r["id"]: r["agent"].casefold()
              for r in db.execute("SELECT id,agent FROM peer WHERE grp=?", (group,))}
    if successor == owner or successor not in agents:
        raise ValueError("another participant required as successor")
    if agents[me] in (agents[successor], agents[owner]):
        raise ValueError("the successor or the old owner cannot call this, under any session: "
                         "use a session of another principal, such as the human owner's own")
    if " ".join(approver.split()).casefold() in {*agents, *agents.values()}:
        raise ValueError("the approver must be the human owner, not a participant of this work")


def require_gone(db, owner, now):
    """A quiet session may only be thinking: ask for a dead process as well."""
    if now - db.execute("SELECT seen FROM peer WHERE id=?", (owner,)).fetchone()["seen"] < STALE:
        raise ValueError("the owner session gave a sign of life in the last %s seconds" % STALE)
    process, rows = pair_process.recorded(db, owner), pair_process.table()
    if rows is None:
        raise ValueError("cannot determine whether the owner's process is gone: this shell cannot "
                         "see the process list, run reassign from a normal local terminal")
    if process is None or not process.get("root"):
        raise ValueError(UNKNOWN)
    if pair_process.alive(rows, process):
        raise ValueError("the owner's process still runs: %(name)s, pid %(pid)s" % process)
    return process, rows


def move(db, group, me, row, fields, now, root, grants):
    if len(fields) != 2 or not fields[1].strip() or len(fields[1]) > 80 or not fields[1].isprintable():
        raise ValueError("name the human owner who approved this takeover")
    successor, approver = fields
    task, owner = row["task"], row["owner"]
    if not owner:
        raise ValueError("nobody holds this task, claim it")
    if me == owner:
        raise ValueError("this is your own task, use handover")
    require_people(db, group, me, owner, successor, approver)
    if grants is not None and not pair_match.permitted(
            grants, successor, row["role"], json.loads(row["paths"]), root):
        raise ValueError("no local grant for the successor")
    process, rows = require_gone(db, owner, now)
    trees = worktrees(root, row["branch"], process["root"], rows)
    generation = row["generation"] + 1
    # Owner and successor are the same until `take` sets the new branch, so the old owner can
    # neither write nor withdraw, and the saved checkpoint stays readable.
    db.execute("UPDATE work SET owner=?,successor=?,generation=? WHERE task=?",
               (successor, successor, generation, task))
    report = dict(approved_by=approver, previous_owner=owner, ended_process=process, worktrees=trees)
    db.execute("INSERT INTO history VALUES(?,?,?,?,?)", (task, generation, owner, row["checkpoint"],
               json.dumps(dict(report, event="reassign", by=me, successor=successor, saved=now))))
    left = "%s unsaved changes stay in the previous worktree" % sum(
        len(tree.get("dirty", ())) for tree in trees)
    pair_mail.notify(db, me, successor, task, "reassign:%s:%s" % (task, generation),
                     "reassign: %s is waiting for you, approved by %s. Branch %s, %s, leave "
                     "it as it is. See recover, then take" % (task, approver, row["branch"], left), now)
    return report
