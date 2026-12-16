"""`task close|snooze` and `ack --batch` (the exit contract: exits.py).

close: /complete {final:true} ENDS it (a repeating task does not roll) + one `[closed: reason]`
comment. snooze: planned_date + one `[snooze until D] why` comment. An item exits 2 naming
`item accept`/`item drop` (PM), `item submit` (dev) or `item hold`. ack --batch SEQ,…: a batch's
exact event_seqs, one `[ack]` per task; never completes or moves the cursor. Retry-safe: a rerun
writes no comment twice (cli_once), a closed task is exit 0 + already. --json: errors as JSON too."""
from __future__ import annotations

import argparse
import re
from typing import Any

from . import cli_ball, feed, work
from .cli_once import comment_once
from .api import TodoApiError, seg
from .exits import EXIT_HELP, add_json, day, guard

REASONS = ("done", "obsolete", "done-elsewhere", "duplicate")
EVIDENCE = re.compile(r"^[^:\s]+:\S+\Z")  # kind:value, one token: no free text, no trailing newline
VERBS = ("close", "snooze")


def add_ack(ak: argparse.ArgumentParser) -> None:
    ak.add_argument("--batch", metavar="SEQ,SEQ,…", help="a batch's event_seqs: one [ack] per task")
    add_json(ak)


def add(p) -> None:
    cl = p.add_parser("close", help="END it (final; a repeating task does not roll)", description=EXIT_HELP)
    sn = p.add_parser("snooze", help="not now: planned_date + why (a todo or case)", description=EXIT_HELP)
    for q in (cl, sn):
        q.add_argument("id")
        work.add_rev(q)
        add_json(q)
    cl.add_argument("--reason", choices=REASONS, default="done")
    cl.add_argument("--evidence", metavar="KIND:VALUE", help="e.g. mail:<message-id>, pr:<url>")
    cl.add_argument("--children", choices=("close", "keep"), help="a case with open todos")
    sn.add_argument("--until", required=True, type=day, metavar="YYYY-MM-DD")
    sn.add_argument("--reason", required=True)


def _no_item(c, a: argparse.Namespace, verb: str) -> dict[str, Any]:
    """The task behind a.id (its rev: --rev if given); an item exits 2 with the verb for my role."""
    ref = a.id
    task = None if work.KEY.match(ref) else c.get_json(work.task_path(ref))
    if task is not None and task.get("kind") != "item":
        return {**task, "rev": task["rev"] if a.rev is None else a.rev}
    if verb == "snooze":
        raise work.UsageError(f"{ref} is a backlog item: pause it with `item hold {ref} --note …` (PM)")
    item, me = c.get_json("/items/" + seg(ref)), feed.me_id(c)
    r = item.get("key") or ref
    pm, dev = f"PM: `item accept {r} --checked` or `item drop {r} --note …`", f"dev: `item submit {r} --form FILE`"
    say = pm if item.get("owner_id") == me else dev if item.get("dev_id") == me else f"{pm}; {dev}"
    raise work.UsageError(f"{ref} is a backlog item, `task close` does not end it — {say}")


def run(c, a: argparse.Namespace) -> int:
    return guard(a, lambda: _close(c, a) if a.verb == "close" else _snooze(c, a))


def _close(c, a: argparse.Namespace) -> int:
    if a.evidence is not None and not (len(a.evidence) <= 500 and EVIDENCE.match(a.evidence)):
        raise work.UsageError("--evidence is kind:value (e.g. mail:<id>), at most 500 characters")
    task = _no_item(c, a, "close")
    path = work.task_path(task["id"])
    text = f"[closed: {a.reason}]" + (f" {a.evidence}" if a.evidence else "")
    try:
        if task.get("status") == "open":
            done = c.send("POST", path + "/complete", {"expected_rev": task["rev"], "final": True,
                          "reason": a.reason, "evidence": a.evidence, "children": a.children})
            comment_once(c, task["id"], text, done.get("rev"))
            return work.show({"closed": task["id"], "status": done.get("status"), "reason": a.reason,
                              "comment": text})
    except TodoApiError as e:      # an old Admin: 422 on the unknown key -> exit 3 (status None)
        if e.status == 422 and "unknown field: final" in str(e):
            raise TodoApiError(f"the Admin at {c.api} is older than 0.8.3: final missing; "
                               "ask the owner to deploy it") from None
        if e.status != 422 or c.get_json(path).get("status") == "open":
            raise
    task = c.get_json(path)        # already ended (a retry, or someone else): exit 0, never twice
    if task.get("status") == "done":
        comment_once(c, task["id"], text)
    return work.show({"closed": task["id"], "status": task.get("status"), "already": True})


def _snooze(c, a: argparse.Namespace) -> int:
    why = work.required(a.reason, "reason")
    task = _no_item(c, a, "snooze")
    rev = task["rev"]
    if task.get("planned_date") != a.until:     # a retry: the date is set already, no new event
        rev = c.send("PATCH", work.task_path(task["id"]), {"set": {"planned_date": a.until},
                                                            "expected_rev": rev}).get("rev")
    text = f"[snooze until {a.until}] {why}"
    comment_once(c, task["id"], text, rev)
    return work.show({"snoozed": task["id"], "until": a.until, "comment": text})


def ack_batch(c, s, a: argparse.Namespace) -> int:   # cli_me runs it under guard()
    parts = [p.strip() for p in a.batch.split(",")]
    if not all(p.isdigit() for p in parts):
        raise work.UsageError("--batch takes the batch's event_seqs: SEQ,SEQ,… (numbers)")
    want = sorted({int(p) for p in parts})
    events = {e.get("seq"): e for e in cli_ball._events(c, s.handle, feed.acked(c.api, s.handle))}
    if missing := [str(n) for n in want if n not in events]:
        raise TodoApiError(f"not among your un-acked events (acked already, or not yours): "
                           f"{','.join(missing)}; nothing written", 404)
    seqs, tasks = ",".join(map(str, want)), list(dict.fromkeys(events[n].get("task_id") for n in want))
    me = feed.me_id(c)
    for tid in tasks:                            # a rerun skips the acks already written
        comment_once(c, tid, f"[ack] láttam, nincs teendő: batch seq {seqs}", me=me)
    return work.show({"acked_seqs": want, "tasks": tasks,
                      "cursor": "unchanged: `changes --ack <last_seq>` once every event shown is handled"})
