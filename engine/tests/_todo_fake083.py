"""A small fake of the 0.8.3 todo API read side (design §2.1, §2.2) for the A3 tests.

`srv.features` is the `X-Todo-Features` header: a string on a 0.8.3 Admin, None on an
older one (no header, unknown params ignored, no computed fields from the test data).
The 169-line `_todo_fixture.py` stays as it is; this builds on `_work_fixture.FakeWork`.
"""
from __future__ import annotations

import json
from urllib.parse import parse_qs, urlparse

from _todo_fixture import BASE
from _work_fixture import FakeWork, WorkCase

FEATURES = "archived,older_than,changed_since,next_due,list,last_seq"
ME = "P-ROCKY"


def row(tid: str, **kw) -> dict:
    """A /tasks row as a 0.8.3 server answers it (open todo, no due, nothing computed)."""
    base = {"id": tid, "title": f"Feladat {tid}", "kind": "todo", "status": "open", "archived": 0,
            "due_date": None, "due_time": None, "tz": "Europe/Budapest", "repeat_rule": None,
            "planned_date": None, "owner_id": ME, "assignee_id": None, "rev": 1, "progress": None,
            "updated_at": "2026-11-08T09:00:00.000Z"}
    out = {**base, **kw}
    out.setdefault("outstanding_due", out["due_date"])          # A1 (#249): = due_date
    out.setdefault("last_other_actor_handle", None)              # A1: latest non-caller actor
    return out


def ev(seq: int, task_id: str, actor: str = "P-ALICE", kind: str = "updated", status: str | None = None,
       handle: str | None = "alice", **diff_extra) -> dict:
    diff = {**({"status": status} if status else {"title": "x"}), **diff_extra}
    out = {"seq": seq, "task_id": task_id, "actor_id": actor, "kind": kind,
           "diff_json": json.dumps(diff), "recipients_json": json.dumps([ME])}
    if handle:
        out["actor_handle"] = handle
    return out


class Fake083(FakeWork):
    def _send(self, status, out, headers=None) -> None:   # noqa: D401 — headers on top
        body = json.dumps(out).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        u, srv = urlparse(self.path), self.server
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        path = u.path[len(BASE):]
        if path not in ("/tasks", "/changes", "/items", "/principals"):
            return super().do_GET()
        if not self._auth():
            return
        new = srv.features is not None
        if path == "/principals":
            return self._send(200, [{"id": ME, "handle": "rocky"}, {"id": "P-ALICE", "handle": "alice"},
                                    {"id": "P-BOB", "handle": "bob"}])
        if path == "/items":
            rows = [i for i in srv.items.values()
                    if ("stage" not in q or i["stage"] in q["stage"].split(","))]
            return self._send(200, rows)
        if path == "/changes":
            rows = [e for e in srv.events if e["seq"] > int(q["since"])][:int(q["limit"])]
            if not new:
                rows = [{k: v for k, v in e.items() if k != "actor_handle"} for e in rows]
            return self._send(200, rows)
        rows = list(srv.tasks.values())
        if new and q.get("archived") is not None:
            rows = [r for r in rows if int(bool(r.get("archived"))) == int(q["archived"])]
        if new and q.get("changed_since") is not None:
            since = int(q["changed_since"])
            hit = {e["task_id"] for e in srv.events if e["seq"] > since and e["actor_id"] != ME}
            rows = [r for r in rows if r["id"] in hit]
        if q.get("root") == "1":
            rows = [r for r in rows if not r.get("parent_id")]
        return self._send(200, rows, {"X-Todo-Features": srv.features} if new else {})


class Case083(WorkCase):
    handler = Fake083

    def setUp(self):
        super().setUp()
        self.srv.tasks.clear()
        self.srv.features = FEATURES

    def old_server(self) -> None:
        self.srv.features = None

    def gets(self, part: str = "") -> list[str]:
        return [p for m, p in self.srv.calls if m == "GET" and part in p]
