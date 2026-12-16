"""`task new|update|done|comment|show|list` — plain todos (and closing a case).

    task new --title T [--description D] [--due YYYY-MM-DD] [--parent REF] [--assignee PID]
             [--repeat RULE [--repeat-from schedule|completion]] [--idem K]
    task update REF [--title T] [--description D] [--due D] [--assignee PID]
             [--repeat RULE|none] [--repeat-from …] [--rev N]
    task done REF [--children close|keep] [--rev N]     # a case with open todos needs --children
    task comment REF --text T [--rev N]                  # also on a backlog item
    task show REF                                        # read back one task (an item key: the item)
    task list [--ball H] [--owner H] [--assignee H] [--status S] [--kind K] [--due-before D] [--parent ID]
              [--archived 0|1] [--older-than DAYS] [--changed-since SEQ] [--next-due-before D]  # 0.8.3
    task close|snooze …   (cli_decide.py)       task ref|find-ref|close-ref …   (cli_ref.py)

--assignee takes a handle or an id (cli_item_more.who). REF is the task id, or a
backlog key (WEB-12) where an item fits. RULE: daily,
weekdays, weekly:mon[,thu…], every:N:days|weeks|months, monthly:15, monthly:last,
monthly:2:tue, yearly:…; the server checks it. A backlog item is not a plain todo:
the server refuses status and assignee writes on it; use the `item` verbs.
"""
from __future__ import annotations

import argparse
from typing import Any

from . import caps, cli_decide, cli_item_more, cli_ref, exits, work
from .api import TodoApiError, seg

LIST_FILTERS = ("ball", "owner", "assignee", "status", "kind", "due_before", "parent", "label")
NEW_FILTERS = ("archived", "older_than", "changed_since")     # each is its own X-Todo-Features name


def add(sub) -> None:
    p = sub.add_parser("task", help="plain todos: new, update, done, comment, show, list"
                       ).add_subparsers(dest="verb", required=True)
    n = p.add_parser("new", help="create a todo")
    n.add_argument("--title", required=True)
    _fields(n)
    n.add_argument("--parent", help="parent task id, or an item key (WEB-12)")
    work.add_idem(n)
    cli_ref.add_new_ref(n)
    u = p.add_parser("update", help="change fields of a todo or case")
    u.add_argument("id")
    u.add_argument("--title")
    _fields(u)
    work.add_rev(u)
    d = p.add_parser("done", help="complete it (a repeating todo rolls to its next date)")
    d.add_argument("id")
    d.add_argument("--children", choices=("close", "keep"),
                   help="a case with open todos: close them too, or keep them open")
    work.add_rev(d)
    c = p.add_parser("comment", help="comment on a todo, case or item (id or key)")
    c.add_argument("id")
    c.add_argument("--text", required=True)
    work.add_rev(c)
    s = p.add_parser("show", help="one task with children, comments, labels")
    s.add_argument("id")
    ls = p.add_parser("list", help="tasks by ball/owner/assignee/status/kind/due (GET /tasks)")
    for f in LIST_FILTERS:
        ls.add_argument("--" + f.replace("_", "-"))
    ls.add_argument("--archived", choices=("0", "1"))
    ls.add_argument("--older-than", type=int, metavar="DAYS")
    ls.add_argument("--changed-since", type=int, metavar="SEQ")
    ls.add_argument("--next-due-before", type=exits.day, metavar="YYYY-MM-DD", help="client-side, on next_due")
    cli_decide.add(p)
    cli_ref.add(p)


def _fields(p: argparse.ArgumentParser) -> None:
    p.add_argument("--description")
    p.add_argument("--due", help="YYYY-MM-DD")
    p.add_argument("--assignee", help="a handle or a principal id")
    p.add_argument("--repeat", metavar="RULE", help="daily, weekly:mon, every:2:weeks, … (none = stop repeating)")
    p.add_argument("--repeat-from", choices=("schedule", "completion"),
                   help="the next date counts from the due date (default) or from the completion")


def _set(c, a: argparse.Namespace) -> dict[str, Any]:
    rule = work.text(a.repeat, "repeat")
    out = {"title": work.text(getattr(a, "title", None), "title"), "description": a.description,
           "due_date": a.due, "assignee_id": cli_item_more.who(c, a.assignee, "id"), "repeat_from": a.repeat_from,
           "repeat_rule": rule if rule != "none" else None}
    keep_null = {"repeat_rule"} if rule == "none" else set()
    return {k: v for k, v in out.items() if v is not None or k in keep_null}


def run(a: argparse.Namespace) -> int:   # every task verb, the client too, under exits.guard
    return exits.guard(a, lambda: _run(a))


def _run(a: argparse.Namespace) -> int:
    c, _ = work.client()
    if a.verb in cli_decide.VERBS + cli_ref.VERBS:
        return (cli_decide if a.verb in cli_decide.VERBS else cli_ref).run(c, a)
    if a.verb in ("new", "list"):
        return (_new if a.verb == "new" else _list)(c, a)
    if a.verb == "show":
        if work.KEY.match(a.id):
            return work.show(c.get_json("/items/" + seg(a.id)))
        return work.show(c.get_json(work.task_path(a.id)))
    path = work.task_path(work.resolve(c, a.id))
    if a.verb == "update":
        fields = _set(c, a)
        if not fields:
            raise work.UsageError("task update needs at least one field to change")
        return work.show(c.send("PATCH", path, {"set": fields,
                                                "expected_rev": work.rev_of(c, path, a.rev)}))
    if a.verb == "done":
        out = c.send("POST", path + "/complete", {
            "expected_rev": work.rev_of(c, path, a.rev), "children": a.children})
        if isinstance(out, dict) and out.get("repeat_rule") and out.get("status") == "open":
            out = {**out, "rolled_to": out.get("due_date")}   # one occurrence done; `task close` ends it
        return work.show(out)
    return comment(c, work.resolve(c, a.id), work.required(a.text, "text"), a.rev)


def _new(c, a: argparse.Namespace) -> int:
    body = {"kind": "todo", **_set(c, a), "parent_id": work.resolve(c, a.parent) if a.parent else None}
    if refs := cli_ref.new_refs(c, a):          # only when given: the derived idem key stays the same
        body["refs"] = refs
    body["idem_key"] = work.idem(a.idem, "task", body)
    return work.show(c.send("POST", "/tasks", body))


def _list(c, a: argparse.Namespace) -> int:
    q = {k: getattr(a, k) for k in LIST_FILTERS + NEW_FILTERS}
    q["assignee"] = cli_item_more.who(c, a.assignee)
    need = [f for f in NEW_FILTERS if q[f] is not None] + (["next_due"] if a.next_due_before else [])
    if need:
        caps.require(c, *need)
    rows = c.get_json("/tasks", q)
    if a.next_due_before and isinstance(rows, list):   # bounded list, no LIMIT: client side (final §13)
        rows = [r for r in rows if isinstance(r, dict) and r.get("next_due") and r["next_due"] <= a.next_due_before]
    return work.show(rows)


def comment(c, task_id: str, body: str, rev: int | None) -> int:
    """A comment changes no field, so a rev that moved meanwhile is retried once
    (only when the rev was read here, not given by the caller)."""
    path = work.task_path(task_id)
    for attempt in (1, 2):
        try:
            return work.show(c.send("POST", path + "/comments",
                                    {"body": body, "expected_rev": work.rev_of(c, path, rev)}))
        except TodoApiError as e:
            if e.status != 409 or rev is not None or attempt == 2:
                raise
    return 1   # pragma: no cover
