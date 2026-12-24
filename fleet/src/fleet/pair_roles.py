"""Read-only Mentat role lookup and bounded, session-specific offers."""
import json
import os
from pathlib import Path
import subprocess
import uuid
import sys

from . import pair_mail, pair_work

SCHEMA = """
CREATE TABLE IF NOT EXISTS proposal(
    id INTEGER PRIMARY KEY, grp TEXT, sender TEXT, recipient TEXT, nonce TEXT,
    terms TEXT, expires REAL, stage TEXT, version INTEGER, answer TEXT,
    UNIQUE(sender, nonce));
"""


def resolve(repo, name=None):
    # Locate code relative to this installation, never the supplied target project.
    package = Path(__file__).resolve().parents[3]
    cli = next((base / "reference/manifest/mentat_cli.py" for base in
                (package / "brain/release", package)
                if (base / "reference/manifest/mentat_cli.py").is_file()), None)
    if not cli:
        raise ValueError("Mentat role resolver unavailable")
    env = os.environ.copy()
    if name:
        env["MENTAT_ROLE"] = name
    result = subprocess.run([sys.executable, "-IB", str(cli), "role", "--json", "--repo", str(repo)],
                            env=env, encoding="utf-8", capture_output=True)
    if result.returncode:
        raise ValueError("invalid or uninstalled role")
    role = json.loads(result.stdout)
    if not role.get("role"):
        raise ValueError("no installed role")
    path = (repo / role["file"]).resolve()
    if not path.is_relative_to(repo.resolve()) or not path.is_file():
        raise ValueError("missing local role description")
    return dict(role=role["role"], file=role["file"], description=path.read_text(encoding="utf-8"))


def tell(db, me, to, ident, version, step, task, now, detail):
    """The offer table is the truth; this only makes the inbox show that something changed."""
    pair_mail.notify(db, me, to, task, "%s:%s:%s" % (ident, version, step),
                     "%s: offer %s version %s. %s" % (step, ident, version, detail), now)


def negotiate(db, group, me, op, args, now, root, branch, window=60):
    if not 1 <= window <= 86400:
        raise ValueError("offer window must be 1..86400 seconds")
    if op == "offers":
        return [dict(r) for r in db.execute("""SELECT * FROM proposal WHERE grp=? AND
                (sender=? OR recipient=?) ORDER BY id""", (group, me, me))]
    if op == "offer":
        recipient, nonce, task, revision, role, goal, criteria, *paths = args
        if me == recipient or not db.execute("SELECT 1 FROM peer WHERE id=? AND grp=?",
                                            (recipient, group)).fetchone():
            raise ValueError("another participant required")
        pair_mail.token(task)
        if role not in pair_work.ROLES:
            raise ValueError("unknown role, use one of: " + ", ".join(pair_work.ROLES))
        if not paths or not goal.strip() or not criteria.strip():
            raise ValueError("goal, criteria and paths required")
        for path in paths:
            pair_work.normalized(root, path)
        terms = json.dumps(dict(task=task, revision=revision, role=role, goal=goal,
                                criteria=criteria, paths=paths))
        old = db.execute("SELECT * FROM proposal WHERE sender=? AND nonce=?", (me, nonce)).fetchone()
        if old:
            if old["terms"] != terms or old["recipient"] != recipient:
                raise ValueError("retry key conflict")
            return {"id": old["id"]}
        cur = db.execute("""INSERT INTO proposal(grp,sender,recipient,nonce,terms,expires,stage,version)
                         VALUES(?,?,?,?,?,?,'pending',1)""", (group, me, recipient, nonce, terms, now+window))
        tell(db, me, recipient, cur.lastrowid, 1, op, task, now, goal)
        return {"id": cur.lastrowid}
    ident, version, *extra = args
    row = db.execute("SELECT * FROM proposal WHERE id=? AND grp=?", (ident, group)).fetchone()
    if not row or row["sender" if op == "revise" else "recipient"] != me:
        raise ValueError("not addressed to this session")
    if row["version"] != int(version):
        raise ValueError("stale proposal")
    if row["stage"] == "accepted" and op == "accept":
        return json.loads(row["answer"])
    if row["expires"] <= now:
        raise ValueError("expired proposal")
    if op == "revise":
        if row["stage"] != "counter" or row["version"] != 1:
            raise ValueError("no outstanding counter")
        terms = json.loads(row["terms"])
        terms["criteria"], = extra
        if not terms["criteria"].strip():
            raise ValueError("criteria required")
        db.execute("""UPDATE proposal SET terms=?, stage='pending', version=2, expires=?
                      WHERE id=?""", (json.dumps(terms), now+window, ident))
        tell(db, me, row["recipient"], ident, 2, op, terms["task"], now, terms["criteria"])
        return {"version": 2}
    if row["stage"] != "pending":
        raise ValueError("proposal no longer pending")
    terms = json.loads(row["terms"])
    if op == "accept":
        claim = (uuid.uuid4().hex, terms["task"], terms["revision"],
                 terms["role"], *terms["paths"])
        result = pair_work.apply(db, group, me, "claim", claim, now, root, branch,
                                 " ".join(terms["goal"].split())[:120])
        stage = "accepted"
    else:
        stage = "counter" if op == "counter" and row["version"] == 1 else "declined"
        result = {"stage": stage, "reason": extra[0]}
    db.execute("UPDATE proposal SET stage=?,answer=? WHERE id=?", (stage, json.dumps(result), ident))
    tell(db, me, row["sender"], ident, version, stage, terms["task"], now, extra[0] if extra else "")
    return result
