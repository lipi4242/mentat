"""Accounting labels only. No provider calls, credential lookup or automatic switching.

As in #327, a quota report stops work until an explicit resume. The owner maps
local profile labels to shared billing pools. A profile label alone never grants
permission to use a different account. Call inside the board transaction.
"""
import re


SCHEMA = """
CREATE TABLE IF NOT EXISTS exhausted_pool(
    grp TEXT, pool TEXT, reported REAL, PRIMARY KEY(grp,pool));
CREATE TABLE IF NOT EXISTS pause(
    grp TEXT, task TEXT, generation INTEGER, checkpoint INTEGER, pool TEXT,
    PRIMARY KEY(grp,task));
"""


def pool(grants, sid):
    entry = (grants or {}).get(sid, {})
    value = entry.get("pool") if isinstance(entry, dict) else None
    if value is None:
        return None
    if not isinstance(value, str) or not re.fullmatch("[a-zA-Z0-9._-]{1,48}", value):
        raise ValueError("invalid local billing pool label")
    return value


def exhausted(db, group, grants, sid):
    name = pool(grants, sid)
    return bool(name and db.execute("SELECT 1 FROM exhausted_pool WHERE grp=? AND pool=?",
                                    (group, name)).fetchone())


def paused(db, row):
    return db.execute("""SELECT pool FROM pause WHERE grp=? AND task=?
                         AND generation=? AND checkpoint=?""",
                      (row["grp"], row["task"], row["generation"], row["checkpoint"])).fetchone()


def stop(db, row, grants, now):
    saved, name = paused(db, row), pool(grants, row["owner"])
    if saved and (saved["pool"] or not name):
        raise ValueError("already paused")  # a label assigned since then may still be added
    if name:
        db.execute("INSERT OR REPLACE INTO exhausted_pool VALUES(?,?,?)",
                   (row["grp"], name, now))
    db.execute("INSERT OR REPLACE INTO pause VALUES(?,?,?,?,?)",
               (row["grp"], row["task"], row["generation"], row["checkpoint"], name))


def resume(db, row, grants, confirmed):
    saved = paused(db, row)
    if saved is None:
        raise ValueError("no matching pause")
    if confirmed != "budget-checked" or saved["pool"] not in (None, pool(grants, row["owner"])):
        raise ValueError("verify the original billing pool before resuming")
    db.execute("DELETE FROM exhausted_pool WHERE grp=? AND pool=?", (row["grp"], saved["pool"]))
    db.execute("DELETE FROM pause WHERE grp=? AND task=?", (row["grp"], row["task"]))


def check_target(db, row, grants, sid):
    saved = paused(db, row)
    if not saved:
        return
    other = pool(grants, sid)
    if (not other or not saved["pool"] or other == saved["pool"] or
            exhausted(db, row["grp"], grants, sid)):
        raise ValueError("need a distinct authorized pool or explicit resume")


def check_reassign(db, row, grants, sid):
    """The human owner already named the successor, so unknown pools pass. Known trouble does not."""
    saved, other = paused(db, row), pool(grants, sid)
    if exhausted(db, row["grp"], grants, sid) or (saved and other and other == saved["pool"]):
        raise ValueError("the successor is on the same budget or its budget is used up")


def guard(db, row, op, me, grants, fields):
    """Enforce a pause even if a different tab reports fresh capacity."""
    if op in ("take", "checkpoint", "check") and exhausted(db, row["grp"], grants, me):
        raise ValueError("billing pool exhausted")
    if op == "resume":
        resume(db, row, grants, fields[0])
    elif op == "reassign":
        check_reassign(db, row, grants, fields[0] if fields else None)
    elif op in ("handover", "take"):
        check_target(db, row, grants, fields[0] if op == "handover" else me)
    elif op not in ("withdraw", "quota", "release") and paused(db, row):
        raise ValueError("paused for quota, verify budget before resuming")


def synchronize(db, row, op):
    if op == "withdraw":
        db.execute("""UPDATE pause SET generation=generation+1 WHERE grp=? AND task=?
                      AND generation=?""", (row["grp"], row["task"], row["generation"]))
    if op in ("take", "reassign", "release"):
        db.execute("DELETE FROM pause WHERE grp=? AND task=?", (row["grp"], row["task"]))


def confirm(db, group, me, grants, key, confirmed):
    """The original writer may regain capacity after a handover, never task ownership."""
    import json
    name = pool(grants, me)
    if not name or confirmed != "budget-checked":
        raise ValueError("verify the local billing pool first")
    request = json.dumps([group, "budget", name])
    old = db.execute("SELECT request,response FROM result WHERE actor=? AND key=?", (me, key)).fetchone()
    if old:
        if old["request"] != request:
            raise ValueError("retry key conflict")
        return json.loads(old["response"])
    if not db.execute("DELETE FROM exhausted_pool WHERE grp=? AND pool=?", (group, name)).rowcount:
        raise ValueError("no exhaustion recorded for this pool")
    result = {"confirmed": True}
    db.execute("INSERT INTO result VALUES(?,?,?,?)", (me, key, request, json.dumps(result)))
    return result
