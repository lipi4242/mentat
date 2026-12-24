"""Session-addressed mail. Call inside the mailbox's BEGIN IMMEDIATE transaction."""
import re

SCHEMA = """
CREATE TABLE IF NOT EXISTS mail(
    seq INTEGER PRIMARY KEY, src TEXT, dst TEXT, nonce TEXT, task TEXT,
    body TEXT, parent INTEGER, kind TEXT, head TEXT, created REAL, ack REAL,
    UNIQUE(src, nonce));
CREATE INDEX IF NOT EXISTS pending ON mail(dst, ack, seq);
"""
ANSWERS = ("reply",)


def token(value):
    if not re.fullmatch(r"[a-zA-Z0-9._-]{1,80}", value):
        raise ValueError("invalid identifier")
    return value


def notify(db, src, dst, task, key, body, now):
    """System note, e.g. an offer. The colon keeps its key apart from every user-chosen one."""
    db.execute("""INSERT OR IGNORE INTO mail(src,dst,nonce,task,body,kind,created)
                  VALUES(?,?,?,?,?,'offer',?)""", (src, dst, "offer:" + key, task, body, now))


# Adapted from #327 agora.run (48a4018): sender-scoped retries and separate receipts.
def send(db, group, me, op, args, now):
    parent = head = None
    if op in ANSWERS:
        seq, nonce, body = args
        row = db.execute("SELECT * FROM mail WHERE seq=? AND dst=?", (seq, me)).fetchone()
        if not row:
            raise ValueError("not a received message")
        target, task, parent, head = row["src"], row["task"], row["seq"], row["head"]
    else:
        target, task, nonce, body, *extra = args
        if op == "review":
            head, = extra
            if not re.fullmatch("[0-9a-f]{40}", head):
                raise ValueError("full SHA required")
        elif extra:
            raise ValueError("unexpected argument")
    token(nonce)
    token(task)
    if not body.strip() or len(body.encode()) > 8192:
        raise ValueError("expected 1..8192 bytes")
    fields = target, task, body, parent, op, head
    old = db.execute("SELECT dst,task,body,parent,kind,head,seq FROM mail WHERE src=? AND nonce=?",
                     (me, nonce)).fetchone()
    if old:
        if old["kind"] == "superseded" and op == "review":
            raise ValueError("review superseded, request the new checkpoint with a fresh key")
        if tuple(old)[:-1] != fields:
            raise ValueError("retry key conflict")
        return {"seq": old["seq"]}
    if me == target:
        raise ValueError("self-addressed message")
    if not db.execute("SELECT 1 FROM peer WHERE id=? AND grp=?", (target, group)).fetchone():
        raise ValueError("unknown participant")
    cur = db.execute("""INSERT INTO mail(src,nonce,dst,task,body,parent,kind,head,created)
                        VALUES(?,?,?,?,?,?,?,?,?)""", (me, nonce, *fields, now))
    return {"seq": cur.lastrowid}


def read(db, me, op, args, now):
    if op == "inbox":
        return [dict(r) for r in db.execute("""SELECT seq,src,task,parent,kind,head,body,created
            FROM mail WHERE dst=? AND ack IS NULL ORDER BY seq LIMIT 20""", (me,))]
    if op == "ack":
        if not db.execute("UPDATE mail SET ack=coalesce(ack,?) WHERE seq=? AND dst=?",
                          (now, args[0], me)).rowcount:
            raise ValueError("not a received message")
        return {"ack": True}
    row = db.execute("""SELECT m.seq,m.ack IS NOT NULL AS acknowledged,
        p.state='offline' OR p.seen<=? AS unavailable,
        EXISTS(SELECT 1 FROM mail WHERE parent=m.seq) AS answered
        FROM mail m JOIN peer p ON m.dst=p.id WHERE m.seq=? AND m.src=?""",
                     (now - 90, args[0], me)).fetchone()
    if not row:
        raise ValueError("not a sent message")
    return dict(row)
