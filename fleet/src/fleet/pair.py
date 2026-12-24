"""Private local coordination for one trusted OS account.

From either worktree use PYTHONPATH=fleet/src python3 -m fleet.pair
--group NAME [--me SESSION] COMMAND. Share the group explicitly.
Session IDs are addresses, not authentication. Use synthetic summaries only.
"""
from pathlib import Path
import sqlite3
import subprocess
import time
import uuid

from . import pair_mail, pair_match, pair_process, pair_quota, pair_review, pair_roles, pair_work
from .pair_mail import token
from .pair_paths import private
from .pair_status import status

__all__ = ["connect", "run", "status"]


def connect(common):
    root = common / "mentat-pair-v1"
    root.mkdir(mode=0o700, exist_ok=True)
    st = root.lstat()
    if root.is_symlink() or not private(st):
        raise ValueError("private state directory required")
    path = root / "local.sqlite3"
    if path.is_symlink():
        raise ValueError("invalid database")
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version == 3:
        return db
    if version not in (0, 1, 2):
        raise ValueError("unsupported pair schema")
    db.executescript("BEGIN IMMEDIATE;" + pair_match.SCHEMA + pair_roles.SCHEMA + pair_work.SCHEMA + pair_mail.SCHEMA + """
        CREATE TABLE IF NOT EXISTS peer(
            id TEXT PRIMARY KEY, grp TEXT, agent TEXT, harness TEXT, state TEXT, seen REAL);
    """ + pair_review.SCHEMA + pair_quota.SCHEMA + "PRAGMA user_version=3; COMMIT;")
    return db


def run(db, group, me, op, *args, now=None, root=None, branch=None, title=None, window=60,
        process=None):
    token(group)
    with db:
        reads = ("status", "offers", "inbox", "cards", "suggest", "recover", "receipt")
        db.execute("BEGIN" if op in reads else "BEGIN IMMEDIATE")
        now = time.time() if now is None else now
        if op == "join":
            agent, harness = args
            sid = str(uuid.uuid4())
            db.execute("INSERT INTO peer VALUES(?,?,?,?,'available',?)",
                       (sid, group, token(agent), token(harness), now))
            pair_process.remember(db, sid, process)
            return {"session": sid}
        if op == "status" and me is None:
            return status(db, group, now)
        if not db.execute("SELECT 1 FROM peer WHERE id=? AND grp=?", (me, group)).fetchone():
            raise ValueError("unknown participant")
        if op == "status":
            return status(db, group, now)
        result = act(db, group, me, op, args, now, root, branch, title, window)
        if op in reads:
            return result
        db.execute("UPDATE peer SET seen=max(seen,?) WHERE id=?", (now, me))
        pair_process.remember(db, me, process)
        return result


def act(db, group, me, op, args, now, root, branch, title, window):
    if op == "state":
        state, = args
        if state not in ("available", "working", "waiting", "review", "offline"):
            raise ValueError("invalid state")
        db.execute("UPDATE peer SET state=? WHERE id=?", (state, me))
        return {"state": state}
    if op == "beat":
        return dict(db.execute("""SELECT state,(SELECT count(*) FROM mail WHERE dst=peer.id AND
            ack IS NULL) AS unread,(SELECT max(seq) FROM mail WHERE dst=peer.id AND ack IS NULL)
            AS newest FROM peer WHERE id=?""", (me,)).fetchone())
    if op in ("ask", "review", *pair_mail.ANSWERS):
        return pair_mail.send(db, group, me, op, args, now)
    if op in ("inbox", "ack", "receipt"):
        return pair_mail.read(db, me, op, args, now)
    if op == "budget":
        return pair_quota.confirm(db, group, me, pair_match.policy(db, group),
                                  token(args[0]), args[1])
    if op == "verdict":
        return pair_review.decide(db, group, me, *args, now)
    if op == "recover":
        row = db.execute("SELECT * FROM work WHERE task=? AND grp=?", (args[0], group)).fetchone()
        if not row:
            raise ValueError("unknown task")
        return dict(row, paused=bool(pair_quota.paused(db, row)))
    if root is None:
        root = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], encoding="utf-8").strip())
        branch = subprocess.check_output(["git", "branch", "--show-current"], encoding="utf-8").strip()
        if not branch:
            raise ValueError("work on a named branch")
    if op in ("card", "cards", "suggest"):
        return pair_match.handle(db, group, me, op, args, now, root)
    if op in ("offers", "offer", "counter", "revise", "accept", "decline"):
        return pair_roles.negotiate(db, group, me, op, args, now, root, branch, window)
    result = pair_work.apply(db, group, me, op, args, now, root, branch, title)
    if op == "handover":
        pair_mail.notify(db, me, result["successor"], result["task"],
                         "handover:%(task)s:%(generation)s" % result, "handover: %(task)s is waiting "
                         "for you, see recover, then take" % result, now)
    return result


if __name__ == "__main__":
    from .pair_cli import main
    main()
