"""Technical checks, never GitHub approval. Agent names must be stable principals."""
SCHEMA = """
CREATE TABLE IF NOT EXISTS contributor(
    grp TEXT, task TEXT, agent TEXT, PRIMARY KEY(grp,task,agent));
INSERT OR IGNORE INTO contributor SELECT w.grp,w.task,p.agent FROM work w JOIN peer p ON w.owner=p.id;
INSERT OR IGNORE INTO contributor SELECT p.grp,h.task,p.agent FROM history h JOIN peer p ON h.owner=p.id;
CREATE TABLE IF NOT EXISTS verdict(
    seq INTEGER PRIMARY KEY, task TEXT, grp TEXT, generation INTEGER, head TEXT,
    reviewer TEXT, outcome TEXT, created REAL, checkpoint INTEGER);
"""


def record_writer(db, group, task, me):
    db.execute("""INSERT OR IGNORE INTO contributor SELECT ?,?,agent FROM peer WHERE id=?""",
               (group, task, me))


def independent(db, group, task, sid):
    return not db.execute("""SELECT 1 FROM contributor c JOIN peer p ON c.agent=p.agent
        WHERE c.grp=? AND c.task=? AND p.id=?""", (group, task, sid)).fetchone()


def decide(db, group, me, seq, head, outcome, now):
    if outcome not in ("accepted", "changes_requested"):
        raise ValueError("invalid review result")
    msg = db.execute("""SELECT * FROM mail WHERE seq=? AND dst=? AND kind IN ('review','superseded')
                        AND head=?""", (seq, me, head)).fetchone()
    if not msg:
        raise ValueError("review request does not match")
    task = msg["task"]
    work = db.execute("""SELECT * FROM work WHERE grp=? AND task=? AND owner=?
        AND head=? AND successor IS NULL AND saved<=?""",
                      (group, task, msg["src"], head, msg["created"])).fetchone()
    if not work or msg["kind"] == "superseded":
        raise ValueError("stale review: request a new check of the current checkpoint")
    if not independent(db, group, task, me):
        raise ValueError("author principal cannot review this task, use an independent agent")
    old = db.execute("SELECT outcome FROM verdict WHERE seq=?", (seq,)).fetchone()
    if old and old["outcome"] != outcome:
        raise ValueError("review already recorded")
    db.execute("INSERT OR IGNORE INTO verdict VALUES(?,?,?,?,?,?,?,?,?)",
               (seq, task, group, work["generation"], head, me, outcome, now, work["checkpoint"]))
    db.execute("""INSERT OR IGNORE INTO mail(src,dst,nonce,task,body,parent,kind,head,created)
                  VALUES(?,?,?,?,?,?,'verdict',?,?)""",
               (me, msg["src"], "verdict:" + str(msg["seq"]), task, outcome, msg["seq"], head, now))
    return dict(task=task, head=head, outcome=outcome)
