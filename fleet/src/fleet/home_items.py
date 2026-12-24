"""A közös backlog szondája: a nyitott tételek, és az elvállaltak feltételei. Csak olvas; úgy fut, mint a home_box.py.

Argumentum: az ágens neve, akinek a hozzáférésével olvas; utána egy tétel azonosítója, ha csak az az egy kell.
"""
import concurrent.futures
import json
import os
import subprocess
import sys

ACTIVE = ("issued", "taken", "review", "hold")
KEEP = ("id", "key", "title", "stage", "priority", "position", "due_date", "project_id", "parent_id", "owner_id", "dev_id",
        "updated_at", "created_at", "rev")


def main(agent, one=None):
    tool = os.path.expanduser("~/src/mentat/fleet/bin/mentat-todo")

    def ask(*args):
        r = subprocess.run([tool, *args], env=dict(os.environ, FLEET_AGENT=agent), stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        return json.loads(r.stdout) if r.returncode == 0 else None

    def full(ident):
        try:
            return read(ident)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.TimeoutExpired):
            return None  # egy lassú vagy hibás tétel nem viheti el a listát

    def read(ident):
        d = ask("item", "show", ident)
        if d is None:
            return None  # a hiányzó feltétel nem „nulla feltétel”
        last = (d.get("reports") or [{}])[-1]
        said = {r["ac_id"]: r for r in last.get("results") or []}
        checks = [{"id": a["id"], "text": a["text"], "verdict": said.get(a["id"], {}).get("verdict"), "ok": said.get(a["id"], {}).get("pm_ok"),
                   "note": said.get(a["id"], {}).get("pm_note") or said.get(a["id"], {}).get("evidence")} for a in d.get("acs") or [] if not a.get("removed_at")]
        return {"text": (d.get("description") or "")[:3000], "checks": checks, "links": [k["url"] for k in d.get("links") or [] if k.get("url") and not k.get("removed_at")]}

    if one:
        print(json.dumps({"schema": 1, "item": full(one)}))
        return
    rows, projects = ask("item", "list", "--all"), ask("project", "list")
    if rows is None:
        sys.exit(1)
    live = [i for i in rows if i["stage"] in ACTIVE]
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        more = dict(zip([i["id"] for i in live], pool.map(full, [i["id"] for i in live])))
    print(json.dumps({"schema": 1, "projects": {p["id"]: p["name"] for p in projects or []},
                      "times": [[i["stage"], i.get("taken_at"), i.get("done_at")] for i in rows if i.get("taken_at") or i.get("done_at")],
                      "done": [{k: i.get(k) for k in (*KEEP, "done_at")} for i in sorted((i for i in rows if i["stage"] == "done"),
                                                                                       key=lambda i: i.get("done_at") or "", reverse=True)[:150]],
                      "items": [dict({k: i.get(k) for k in KEEP}, description=(i.get("description") or "")[:3000], more=more.get(i["id"]))
                                for i in rows if i["stage"] not in ("done", "dropped") and not i.get("archived")]}))


if __name__ == "__main__":
    main(*sys.argv[1:3])
