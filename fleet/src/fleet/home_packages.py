"""A backlog tételei a Home közös alakjában: munkacsomag (elvállalt tétel) és backlog-sor.

A feltételt a tétel vezetője fogadja el; amit a fejlesztő késznek mond, az itt „review”, nem „accepted”.
"""
from __future__ import annotations
import re
import time

from fleet.home_pairs import stamp

_REPO = re.compile(r"https://github\.com/([\w.-]+/[\w.-]+)(?:/|$)")
ACTIVE = ("issued", "taken", "review", "hold")


def check(c: dict) -> dict:
    ok, said = c.get("ok"), c.get("verdict")
    state = "accepted" if ok == 1 else "rejected" if ok == 0 else "review" if said == "met" else "open"
    return {"id": c["id"], "text": c["text"], "note": c.get("note"), "state": state, "agent": None}


def packages(data: dict | None, who: dict[str, str], declared: dict[str, dict]) -> list[dict]:
    """`who`: a backlog személye → ágens; `declared`: munkamenet → {"item", "lead"}, amit az ágens maga jelzett."""
    out = []
    for i in (data or {}).get("items", []):
        said = {a: d for a, d in declared.items() if d["item"] == i["key"]}
        if i["stage"] not in ACTIVE and not said:
            continue
        more = i.get("more")
        links = [u for u in (more or {}).get("links", []) if u.startswith("https://")]
        repo = next((m[1] for m in map(_REPO.match, links) if m), None) or next((d["repo"] for d in said.values() if d.get("repo")), None)
        lead = next((a for a, d in said.items() if d["lead"]), None) or who.get(i["owner_id"])
        people = [lead, who.get(i["dev_id"]), *said]
        out.append({"id": i["id"], "source": "backlog", "key": i["key"], "title": i["title"], "repo": repo, "updated": stamp(i["updated_at"]),
                    "stage": i["stage"], "lead": lead, "agents": list(dict.fromkeys(p for p in people if p)), "due": i.get("due_date"),
                    "checks": [check(c) for c in more["checks"]] if more else None, "text": i.get("description") or None, "links": links, "guests": []})
    return out


def done(data: dict | None, who: dict[str, str]) -> list[dict]:
    """A legutóbb lezárt tételek; az adatlapon a „mit végzett el” lista."""
    return [{"id": i["id"], "key": i["key"], "title": i["title"], "at": stamp(i["done_at"]),
             "agents": list(dict.fromkeys(who[p] for p in (i["owner_id"], i["dev_id"]) if p in who))} for i in (data or {}).get("done", [])]


def state(boxes) -> str:
    row = boxes.items
    return "off" if not boxes.cfg.get("tasks") else "silent" if row and row["silent"] or getattr(boxes, "lost", False) else "ready" if row and row["data"] else "loading"


def tasks(row: dict | None, now: float) -> dict | None:
    """Az elmúlt nap számai; régi adatból nem lesz mai nulla."""
    if not row or not row["data"] or now - row["at"] > 3600:
        return None
    data = row["data"]
    cut = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(now - 86400))
    rows = data["times"]
    return {"started": sum(bool(t) and t >= cut for _, t, _ in rows), "finished": sum(s == "done" and bool(d) and d >= cut for s, _, d in rows),
            "ongoing": sum(s in ("taken", "review") and not (t and t >= cut) for s, t, _ in rows)}


def backlog(boxes, store) -> dict:
    """A teljes nyitott lista a gazda sorrendjében."""
    row = boxes.items
    data = row and row["data"]
    if not data:
        return {"schema": 1, "state": state(boxes), "at": None, "items": []}
    return {"schema": 1, "state": state(boxes), "at": row["at"], "items": [
        {"id": i["id"], "key": i["key"], "title": i["title"], "stage": i["stage"], "priority": i["priority"], "due": i["due_date"],
         "project": data["projects"].get(i["project_id"]), "updated": stamp(i["updated_at"]),
         "checks": [check(c) for c in i["more"]["checks"]] if i.get("more") else None} for i in store.rank(data["items"])]}
