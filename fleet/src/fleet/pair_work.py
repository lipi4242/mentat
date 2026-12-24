"""Local reservations. Call inside the mailbox's BEGIN IMMEDIATE transaction."""
import json
import re

from . import pair_quota, pair_review
from .pair_paths import check_changes, covers, folded, normalized, stored

SCHEMA = """
CREATE TABLE IF NOT EXISTS work(
    task TEXT PRIMARY KEY, grp TEXT, revision TEXT, owner TEXT, generation INTEGER,
    role TEXT, branch TEXT, paths TEXT, checkpoint INTEGER, saved REAL, head TEXT,
    note TEXT, successor TEXT);
CREATE TABLE IF NOT EXISTS history(
    task TEXT, generation INTEGER, owner TEXT, checkpoint INTEGER, snapshot TEXT,
    PRIMARY KEY(task,generation,checkpoint));
CREATE TABLE IF NOT EXISTS label(task TEXT PRIMARY KEY, grp TEXT, title TEXT);
CREATE TABLE IF NOT EXISTS result(
    actor TEXT, key TEXT, request TEXT, response TEXT, PRIMARY KEY(actor,key));
"""


ROLES = ("implement", "test", "design")


def name(db, group, task, title):
    title = " ".join(title.split())
    if not title or len(title) > 120:
        raise ValueError("title must be 1..120 characters")
    db.execute("INSERT OR REPLACE INTO label VALUES(?,?,?)", (task, group, title))


def apply(db, group, me, op, args, now, root, branch, title=None):
    key, task, revision, *rest = args
    for field in (key, task, revision):
        if not re.fullmatch(r"[a-zA-Z0-9._-]{1,80}", field):
            raise ValueError("invalid work identifier")
    request = json.dumps([group, op, args, branch])
    if title is not None:
        request = json.dumps([group, op, args, branch, title])
    old = db.execute("SELECT * FROM result WHERE actor=? AND key=?", (me, key)).fetchone()
    if old:
        if request != old["request"]:
            raise ValueError("retry key conflict")
        return json.loads(old["response"])
    row = db.execute("SELECT * FROM work WHERE task=?", (task,)).fetchone()
    from . import pair_match
    grants = pair_match.policy(db, group)
    if op == "claim":
        role, *paths = rest
        if role not in ROLES:
            raise ValueError("unknown role, use one of: " + ", ".join(ROLES))
        if not paths:
            raise ValueError("name the paths this task will change")
        if grants is not None and not pair_match.permitted(grants, me, role, paths, root):
            raise ValueError("no local grant")
        if pair_quota.exhausted(db, group, grants, me):
            raise ValueError("billing pool exhausted")
        wanted = [normalized(root, p) for p in paths]
        for other in db.execute("SELECT * FROM work WHERE owner IS NOT NULL"):
            held = [folded(p) for p in stored(other)]
            if task == other["task"] or any(covers(a, b) or covers(b, a)
                                             for a in wanted for b in held):
                owner = other["owner"] if other["grp"] == group else "another collaboration"
                raise ValueError("reserved by " + owner + ", choose a disjoint task")
        generation = row["generation"] + 1 if row else 1
        db.execute("""INSERT OR REPLACE INTO work VALUES(?,?,?,?,?,?,?,?,0,NULL,NULL,NULL,NULL)""",
                   (task, group, revision, me, generation, role, branch, json.dumps(paths)))
        if title is not None:
            name(db, group, task, title)
    else:
        generation, checkpoint, *fields = rest
        if (not row or row["grp"] != group or row["revision"] != revision or
                row["generation"] != int(generation) or row["checkpoint"] != int(checkpoint)):
            raise ValueError("stale task or checkpoint")
        if op not in ("release", "reassign") and grants is not None and not pair_match.permitted(
                grants, me, row["role"], json.loads(row["paths"]), root):
            raise ValueError("no local grant")
        if op in ("quota", "resume") and (
                row["owner"] != me or row["branch"] != branch or row["successor"]):
            raise ValueError("not the active writer")
        pair_quota.guard(db, row, op, me, grants, fields)
        if op == "reassign":
            from . import pair_reassign
            report = pair_reassign.move(db, group, me, row, fields, now, root, grants)
        elif op == "take":
            if me != row["successor"]:
                raise ValueError("not the intended successor")
            db.execute("""UPDATE work SET owner=?, generation=generation+1, checkpoint=0,
                          branch=?, successor=NULL WHERE task=?""", (me, branch, task))
        elif op == "withdraw":
            # The new generation fences the successor out, even if it was just about to take over.
            if row["owner"] != me or row["successor"] in (None, me):
                raise ValueError("no handover of yours to withdraw")
            db.execute("UPDATE work SET successor=NULL, generation=generation+1 WHERE task=?", (task,))
        elif op == "release" and me == row["owner"] == row["successor"]:
            # Named by the human owner, but cannot take it: without this nobody could go on.
            db.execute("UPDATE work SET owner=NULL,role=NULL,successor=NULL WHERE task=?", (task,))
        else:
            if row["owner"] != me or row["branch"] != branch or row["successor"]:
                raise ValueError("not the active writer")
            if op == "quota":
                pair_quota.stop(db, row, grants, now)
            elif op == "resume":
                # Fence delayed operations from before the pause, retaining the checkpoint.
                db.execute("UPDATE work SET generation=generation+1 WHERE task=?", (task,))
            elif op == "checkpoint":
                head, note = fields
                if not re.fullmatch("[0-9a-f]{40}", head) or not note.strip() or len(note) > 2048:
                    raise ValueError("expected commit SHA and short recovery note")
                db.execute("""UPDATE work SET head=?,note=?,saved=?,checkpoint=checkpoint+1
                              WHERE task=?""", (head, note, now, task))
                db.execute("INSERT INTO history VALUES(?,?,?,?,?)",
                           (task, generation, me, int(checkpoint)+1,
                            json.dumps(dict(revision=revision, head=head, note=note, saved=now))))
            elif op == "handover":
                successor, = fields
                if (not row["head"] or me == successor or not db.execute(
                        "SELECT 1 FROM peer WHERE id=? AND grp=?", (successor, group)).fetchone()):
                    raise ValueError("checkpoint and another participant required")
                db.execute("UPDATE work SET successor=? WHERE task=?", (successor, task))
            elif op == "release":
                db.execute("UPDATE work SET owner=NULL,role=NULL WHERE task=?", (task,))
            elif op == "check":
                active = db.execute("""SELECT paths FROM work WHERE grp=? AND owner=?
                                       AND branch=? AND successor IS NULL""", (group, me, branch))
                check_changes(root, [folded(p) for w in active for p in stored(w)])
            else:
                raise ValueError("unknown work operation")
        pair_quota.synchronize(db, row, op)
    if op in ("claim", "checkpoint", "handover", "take", "withdraw", "release", "reassign", "quota"):
        # Invalidate inside the mutation, even when two saves have the same timestamp
        # and SHA. Preserve the message and its delivery receipt for audit.
        db.execute("""UPDATE mail SET kind='superseded' WHERE task=? AND kind='review'
                      AND src IN (SELECT id FROM peer WHERE grp=?)""", (task, group))
    if op in ("claim", "take", "checkpoint"):
        pair_review.record_writer(db, group, task, me)
    result = dict(db.execute("SELECT * FROM work WHERE task=?", (task,)).fetchone())
    result["paths"] = json.loads(result["paths"])
    result["paused"] = bool(pair_quota.paused(db, result))
    if op == "reassign":
        result.update(report)
    if op != "check":
        db.execute("INSERT INTO result VALUES(?,?,?,?)", (me, key, request, json.dumps(result)))
    return result
