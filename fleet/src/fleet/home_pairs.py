"""A gép minden közös munkatáblája: ahol egy repóban több munkamenet egyeztet. Csak olvasásra nyitja, létre sem hozza őket."""
from __future__ import annotations
from contextlib import closing
from datetime import datetime
from pathlib import Path
import sqlite3

from fleet import home_open

STATE = {"accepted": "accepted", "review": "review", "changes_requested": "rejected", "blocked": "blocked", "working": "working", "open": "open"}
SESSION = {"available": "idle", "waiting": "idle", "working": "working", "review": "working", "offline": "off"}
QUIET = 7 * 24 * 3600


def stamp(text) -> float | None:
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return None


def _package(repo: str, v: dict, sessions: list) -> dict:
    """Egy tábla → egy munkacsomag; a tábla feladatai a csomag részei."""
    by_pid = {s.pid: s.id for s in sessions if s.pid}
    ids, guests = {}, []
    for p in v["sessions"]:
        # a tábla saját azonosítót ad: a futó munkamenethez a feljegyzett folyamat köti
        ids[p["id"]] = by_pid.get(p.get("pid")) or "tabla:" + p["id"]
        if p["id"] == ids[p["id"]][6:]:
            guests.append({"id": ids[p["id"]], "harness": p["harness"].removesuffix("-code"), "seen": stamp(p["seen_at"]),
                           "state": "off" if p.get("open") is False else SESSION.get(p["state"], "unknown")})
    checks = [{"id": w["id"], "text": w["title"], "note": w.get("needs"), "state": STATE.get(w["status"], "unknown"),
               "agent": ids.get(w["owner"])} for w in v["work"]]
    times = [stamp(p["seen_at"]) for p in v["sessions"]] + [stamp(w.get("checkpoint_at")) for w in v["work"]]
    return {"id": f"tabla:{repo}:{v['collaboration_id']}", "source": "board", "key": None, "title": v["collaboration_id"], "repo": repo,
            "updated": max((t for t in times if t), default=None), "stage": "taken", "lead": None, "agents": list(ids.values()),
            "checks": checks, "text": None, "links": [], "due": None, "guests": guests}


def boards(repos: dict[str, str], sessions: list, now: float) -> tuple[list[dict], int]:
    """(munkacsomagok, olvashatatlan táblák száma). `repos`: a repó azonosítója → a helyi git-mappája."""
    out, bad = [], 0
    for repo, root in repos.items():
        path = Path(root) / "mentat-pair-v1/local.sqlite3"
        if not path.is_file():
            continue
        try:
            from fleet import pair
            with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
                db.row_factory = sqlite3.Row
                for (group,) in db.execute("SELECT DISTINCT grp FROM peer ORDER BY grp").fetchall():
                    p = _package(repo, home_open.mark(db, pair.status(db, group, now)), sessions)
                    if p["updated"] and now - p["updated"] < QUIET:
                        out.append(p)
        except Exception:  # noqa: BLE001 — a sérült vagy ismeretlen tábla nem viheti el a többit, de nem is tűnhet el szó nélkül
            bad += 1
    return out, bad
