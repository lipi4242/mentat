"""Deterministic, advisory ranking. Cards never grant access.

The local owner may install a private policy.json beside local.sqlite3:
{"group":{"session-uuid":{"roles":["test"],"paths":["fleet/tests"]}}}
Once present, missing grants deny new reservations, including transfers.
"""
import json
from pathlib import Path
import re

from . import pair_quota, pair_review, pair_work
from .pair_paths import private

SCHEMA = """
CREATE TABLE IF NOT EXISTS card(
    sid TEXT PRIMARY KEY, tools TEXT, context TEXT, preference TEXT,
    capacity INTEGER, quota TEXT);
"""


def policy(db, group):
    path = Path(db.execute("PRAGMA database_list").fetchone()["file"]).with_name("policy.json")
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if path.is_symlink() or not path.is_file() or not private(info):
        raise ValueError("private local policy required")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get(group, {}), dict):
        raise ValueError("invalid policy")
    return data.get(group, {})


def permitted(grants, sid, role, paths, root):
    if grants is None:
        return True  # same trusted-account advisory mode as direct claims
    grant = grants.get(sid, {})
    if not isinstance(grant, dict):
        return False
    roles, roots = grant.get("roles"), grant.get("paths")
    if not isinstance(roles, list) or role not in roles or not isinstance(roots, list):
        return False
    allowed = [pair_work.normalized(root, p) for p in roots if isinstance(p, str)]
    return bool(paths) and all(any(pair_work.covers(base, pair_work.normalized(root, p))
                                   for base in allowed) for p in paths)


def tags(value):
    if value == "-":
        return set()
    parts = value.split(",")
    if len(parts) > 16 or any(not re.fullmatch("[a-zA-Z0-9._-]{1,48}", p) for p in parts):
        raise ValueError("expected short comma-separated tags")
    return set(parts)


def handle(db, group, me, op, args, now, root):
    if op == "card":
        tools, context, preference, capacity, quota = args
        tags(tools)
        tags(context)
        if preference not in ("implement", "design", "test", "review", "-"):
            raise ValueError("invalid preference")
        if quota not in ("unknown", "available", "exhausted") or not 0 <= int(capacity) <= 100:
            raise ValueError("invalid capacity or quota")
        db.execute("INSERT OR REPLACE INTO card VALUES(?,?,?,?,?,?)",
                   (me, tools, context, preference, int(capacity), quota))
        return {"session": me}
    rows = db.execute("""SELECT c.*,p.state,p.seen FROM card c JOIN peer p ON c.sid=p.id
                         WHERE p.grp=? ORDER BY c.sid""", (group,)).fetchall()
    if op == "cards":
        return [dict(r) for r in rows]
    task, role, tools, context, *paths = args
    if role not in ("implement", "design", "test", "review"):
        raise ValueError("invalid assignment")
    needed, relevant = tags(tools), tags(context)
    grants = policy(db, group)
    candidates = []
    if role != "review":
        for work in db.execute("SELECT task,paths FROM work WHERE owner IS NOT NULL"):
            if work["task"] == task:
                return []
            for p in json.loads(work["paths"]):
                a = pair_work.folded(p)
                for q in paths:
                    b = pair_work.normalized(root, q)
                    if a.startswith(b) or b.startswith(a):
                        return []
    for row in rows:
        sid = row["sid"]
        if (row["state"] == "offline" or now-row["seen"] >= 90 or
                row["quota"] == "exhausted" or not row["capacity"] or
                pair_quota.exhausted(db, group, grants, sid) or
                not needed <= tags(row["tools"]) or
                not permitted(grants, sid, role, paths, root)):
            continue
        if role == "review" and not pair_review.independent(db, group, task, sid):
            continue
        candidates.append((-len(relevant & tags(row["context"])),
                           row["preference"] != role, -row["capacity"], sid))
    return [entry[-1] for entry in sorted(candidates)]
