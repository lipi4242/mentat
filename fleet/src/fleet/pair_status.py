"""The v1 read view for Home and `pair status`. Reads only, needs no membership, shows no message text."""
import datetime
from pathlib import Path

from . import pair_work, pair_quota

KINDS = {"ask": "question", "review": "review"}
STALE = 90


def utc(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def workspace(db):
    """The project folder's name, never its path: <project>/.git/mentat-pair-v1/local.sqlite3."""
    file = next((r[2] for r in db.execute("PRAGMA database_list") if r[1] == "main"), "")
    common = Path(file).parent.parent
    return (common.parent.name if common.name == ".git" else common.name) or "local"


def outcome(db, row):
    """Task state from its newest review, valid only for the exact saved commit."""
    if not row["owner"]:
        return "open"
    review = db.execute("""SELECT m.seq,v.outcome FROM mail m LEFT JOIN verdict v ON v.seq=m.seq
        AND v.generation=? AND v.checkpoint=? WHERE m.src=? AND m.task=? AND m.kind='review'
        AND m.head=? AND m.created>=? ORDER BY m.seq DESC LIMIT 1""",
        (row["generation"], row["checkpoint"], row["owner"], row["task"], row["head"],
         row["saved"])).fetchone()
    if review:
        return review["outcome"] or "review"
    return "working"


def work(db, group):
    titles = dict(db.execute("SELECT task,title FROM label WHERE grp=?", (group,)).fetchall())
    items = [dict(id=r["task"], title=titles.get(r["task"], r["task"]), owner=r["owner"],
                 status="blocked" if r["owner"] and r["successor"] else outcome(db, r),
                 branch=r["branch"], paths=pair_work.stored(r), head=r["head"], needs=None,
                 role=r["role"], generation=r["generation"],
                 checkpoint_at=utc(r["saved"]) if r["saved"] is not None else None)
            for r in db.execute("SELECT * FROM work WHERE grp=? ORDER BY task", (group,))]
    if db.execute("PRAGMA user_version").fetchone()[0] >= 3:
        held = {r[0] for r in db.execute("""SELECT w.task FROM work w JOIN pause p ON
            w.task=p.task AND w.grp=p.grp AND w.generation=p.generation
            AND w.checkpoint=p.checkpoint WHERE w.grp=?""", (group,))}
        for item in items:
            if item["id"] in held:
                item.update(status="blocked", needs="Keretre vár")
    return items


def requests(db, group, titles):
    """Unanswered questions and reviews; the summary is the task title, the text stays private."""
    rows = db.execute("""SELECT m.* FROM mail m JOIN peer p ON p.id=m.src WHERE p.grp=? AND
        m.kind IN ('ask','review') AND NOT EXISTS(SELECT 1 FROM mail WHERE parent=m.seq
            AND (m.kind='ask' OR kind='verdict'))
        AND (m.kind='ask' OR NOT EXISTS(SELECT 1 FROM work w WHERE w.task=m.task AND w.grp=p.grp
            AND w.saved IS NOT NULL AND (w.owner IS NOT m.src OR w.head IS NOT m.head OR w.saved>m.created)))
        ORDER BY m.seq""", (group,))
    return [{"id": str(r["seq"]), "work_id": r["task"], "from": r["src"], "to": r["dst"],
             "kind": KINDS[r["kind"]], "summary": titles.get(r["task"], r["task"]),
             "head": r["head"], "created_at": utc(r["created"])} for r in rows]


def status(db, group, now):
    sessions = []
    for row in db.execute("SELECT * FROM peer WHERE grp=? ORDER BY id", (group,)):
        state = row["state"]
        if state != "offline" and now - row["seen"] >= STALE:
            state = "stale"
        sessions.append(dict(id=row["id"], agent=row["agent"], harness=row["harness"],
                             device="local", state=state, seen_at=utc(row["seen"])))
    tasks = work(db, group)
    return dict(schema=1, workspace=workspace(db), collaboration_id=group, observed_at=utc(now),
                sessions=sessions, work=tasks,
                requests=requests(db, group, {w["id"]: w["title"] for w in tasks}))
