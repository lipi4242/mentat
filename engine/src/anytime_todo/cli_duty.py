"""The recurring-duty verbs (todo_esedekes): `list`, `start`, `done`, `note` — moved out of cli.py.

    list                     what is owed now (JSON, read only); down or unconfigured: exit 3
    start ID --due D         before the work
    done  ID --due D [--rev] ONLY after the work happened; 3 = work recorded, completion did not land
    note  ID --due D --text  cannot do it now: a comment, the duty stays open

They print one line, or JSON with --json (the exit contract: exits.py).

`done` guards the occurrence by its date, not only by its rev: a 409 whose
current task is no longer open on D means this occurrence is already closed
(a lost response, or someone else) — success, not a retry. Still open on D
(only the rev moved, e.g. a comment) -> one retry with the current rev; that
cannot complete the NEXT occurrence, because D would have moved.
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from anytime_engine.state import State

from . import due, exits, marks, settings, work
from .api import Client, TodoApiError

VERBS = ("list", "start", "done", "note")


def add(sub) -> None:
    sub.add_parser("list", help="my recurring duties owed now (todo_esedekes)")
    for name, hint in (("start", "a recurring duty: before the work"),
                       ("done", "a recurring duty: ONLY after the work (plain todo: `task done`)"),
                       ("note", "a recurring duty: cannot do it now, say why")):
        sp = sub.add_parser(name, help=hint)
        sp.add_argument("id")
        sp.add_argument("--due", required=True, type=exits.day, help="the occurrence's due_date (YYYY-MM-DD)")
        if name == "done":
            sp.add_argument("--rev", type=int)
        if name == "note":
            sp.add_argument("--text", required=True)


def run(a: argparse.Namespace) -> int:
    if a.cmd == "list":
        return cmd_list()
    if a.cmd == "start":
        marks.record(a.id, a.due, "started")
        return _say(a, f"started {a.id} ({a.due})", {"started": a.id, "due": a.due})
    if a.cmd == "done":
        return cmd_done(a.id, a.due, a.rev, a)
    return cmd_note(a.id, a.due, a.text, a)


def _say(a: argparse.Namespace | None, line: str, doc: dict[str, Any]) -> int:
    print(json.dumps(doc, ensure_ascii=False) if getattr(a, "json", False) else line)
    return 0


def _closed(task: dict[str, Any], due_date: str) -> bool:
    return (task.get("status") != "open" or bool(task.get("archived"))
            or str(task.get("due_date")) != due_date)


def _current(e: TodoApiError, c: Client, task_id: str) -> dict[str, Any]:
    cur = e.body.get("current") if isinstance(e.body, dict) else None
    return cur if isinstance(cur, dict) else c.get(task_id)


def cmd_done(task_id: str, due_date: str, rev: int | None, a: argparse.Namespace | None = None) -> int:
    marks.record(task_id, due_date, "worked")      # first: the work is a fact now
    try:
        c, _ = work.client()
        if rev is None:
            task = c.get(task_id)
            if _closed(task, due_date):
                return _already(task_id, due_date, a)
            rev = int(task["rev"])
        try:
            c.complete(task_id, rev)
        except TodoApiError as e:
            if e.status is None or e.status >= 500:
                raise
            cur = _current(e, c, task_id)
            if _closed(cur, due_date):
                return _already(task_id, due_date, a)
            if e.status != 409:
                raise
            c.complete(task_id, int(cur["rev"]))   # still open on D: only the rev moved
    except (TodoApiError, settings.TodoConfigError) as e:
        if getattr(a, "json", False):
            print(json.dumps({"error": str(e), "exit": 3, "work_recorded": True}, ensure_ascii=False))
        print(f"work recorded, completion NOT confirmed: {e}\n"
              f"run again later: python3 -m anytime_todo.cli done {task_id} --due {due_date}",
              file=sys.stderr)
        return 3
    marks.record(task_id, due_date, "completed")
    return _say(a, f"completed {task_id} ({due_date})", {"completed": task_id, "due": due_date})


def _already(task_id: str, due_date: str, a: argparse.Namespace | None) -> int:
    marks.record(task_id, due_date, "completed")
    return _say(a, f"already completed: {task_id} ({due_date} is closed on the server)",
                {"completed": task_id, "due": due_date, "already": True})


def cmd_note(task_id: str, due_date: str, text: str, a: argparse.Namespace | None = None) -> int:
    c, s = work.client()
    body = f"{text.strip()}\n\n({s.handle}, {due_date})"
    for attempt in (1, 2):
        task = c.get(task_id)
        try:
            c.comment(task_id, body, int(task["rev"]))
            break
        except TodoApiError as e:
            if e.status != 409 or attempt == 2:
                raise
    marks.record(task_id, due_date, "held")
    hours = due.retry_hours()
    return _say(a, f"noted on {task_id}; it stays open and comes back in {hours:g} h",
                {"noted": task_id, "due": due_date, "back_in_hours": hours})


def cmd_list() -> int:
    """JSON always. Unconfigured, or the API down (status error): exit 3, retry later."""
    r = due.compute(State.load(migrate=False))
    print(json.dumps(r, indent=2, ensure_ascii=False, default=str))
    return 3 if not r.get("configured") or r.get("status") == "error" else 0
