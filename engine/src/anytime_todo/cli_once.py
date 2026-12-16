"""Comments that a retry never doubles (close, snooze, ack --batch, item receipt).

Every comment is a feed event for the task's people, so a command that is run again after a
lost answer or a partial failure must not write the same words twice:

    comment(c, task_id, body, rev=None) -> answer     one comment; a moved rev is retried once
    said(c, task_id, body, me=None) -> bool           my own comment with exactly this body exists
                                                      (GET /tasks/<id> comments, author == me)
    comment_once(c, task_id, body, rev=None) -> bool  writes only when not said(); True if written

Only MY comment counts: anyone who can see a task can comment on it, and someone else's
identical words must not stand in for my receipt (review finding 6).
"""
from __future__ import annotations

from typing import Any

from . import feed, work
from .api import TodoApiError


def comment(c, task_id: str, body: str, rev: int | None = None) -> Any:
    """One comment; a rev that moved meanwhile is retried once (a comment changes no field)."""
    path = work.task_path(task_id)
    try:
        return c.send("POST", path + "/comments", {"body": body, "expected_rev": work.rev_of(c, path, rev)})
    except TodoApiError as e:
        if e.status != 409:
            raise
    return c.send("POST", path + "/comments", {"body": body, "expected_rev": work.rev_of(c, path, None)})


def said(c, task_id: str, body: str, me: str | None = None) -> bool:
    me = me or feed.me_id(c)
    task = c.get_json(work.task_path(task_id))
    rows = task.get("comments") if isinstance(task, dict) else None
    return any(isinstance(r, dict) and r.get("body") == body and r.get("author_id") == me
               for r in rows or [])


def comment_once(c, task_id: str, body: str, rev: int | None = None, me: str | None = None) -> bool:
    if said(c, task_id, body, me):
        return False
    comment(c, task_id, body, rev)
    return True
