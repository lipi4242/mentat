"""The attention view, pure: classify ball rows, shape them, order, cap, collapse bulk events.

Contract `mentat.attention/1` (design §2.9e, docs: engine/docs/todo-attention-contract.md):
    {schema, handle, generated_at, plan, more, rows: [row], batches: [batch]}
    row:   reason, task_id, ref, kind, title, due, next_due, overdue_days, last_actor_handle
           are always there (may be null); list, stage, snoozed_until, missed_since, pm, dev
           only when they have a value. ref = the item key, else the task id.
    batch: actor_handle, kind, count, task_ids, first_seq, last_seq, event_seqs (the exact
           events covered; personal ones — issued, review, assigned, mention — never batch)
Keys may be added; renaming or removing one is `/2` (pinned by test_todo_brief_contract.py).

The reasons and the classifier live in reasons.py (re-exported here: brief.classify, brief.Ctx).

    build(rows, ctx, handles, events) -> the whole document (rows already merged with /items)
    batches(events) -> [batch]            cap(rows) -> (rows, more)      handle_map(principals)
"""
from __future__ import annotations

import json
from dataclasses import replace
from typing import Any, Iterable

from .reasons import (DECIDE, PLAN_NOW, REASONS, Ctx, classify, env_int, next_due,  # noqa: F401
                      other_actor, overdue_days, snoozed_until)

SCHEMA = "mentat.attention/1"
TOP_KEYS = ("schema", "handle", "generated_at", "plan", "more", "rows", "batches")
ROW_KEYS = ("reason", "task_id", "ref", "kind", "title", "due", "next_due", "overdue_days",
            "last_actor_handle")
ROW_OPTIONAL = ("list", "stage", "snoozed_until", "missed_since", "pm", "dev")
BATCH_KEYS = ("actor_handle", "kind", "count", "task_ids", "first_seq", "last_seq", "event_seqs")
BATCH_MIN, CONTAINER_CAP = 3, 3


def handle_map(principals: Any) -> dict[str, str]:
    """GET /principals -> {id: handle} (for pm/dev on an item row without the handles)."""
    return {p["id"]: p["handle"] for p in principals or [] if isinstance(p, dict)
            and p.get("id") and p.get("handle")} if isinstance(principals, list) else {}


def shape(row: dict[str, Any], reasons: list[str], ctx: Ctx, handles: dict[str, str]) -> dict[str, Any]:
    item = row.get("kind") == "item"
    out = {"reason": reasons, "task_id": row.get("id"), "ref": row.get("key") if item and row.get("key")
           else row.get("id"), "kind": row.get("kind") or "todo", "title": row.get("title"),
           "due": row.get("due_date"), "next_due": next_due(row),
           "overdue_days": overdue_days(row, ctx.now_utc), "last_actor_handle": row.get("last_actor_handle")}
    opt = {"list": row.get("list"), "stage": row.get("stage") if item else None,
           "snoozed_until": snoozed_until(row, ctx.now_utc), "missed_since": row.get("missed_since"),
           "pm": (row.get("pm_handle") or handles.get(row.get("owner_id"))) if item else None,
           "dev": (row.get("dev_handle") or handles.get(row.get("dev_id"))) if item else None}
    return {**out, **{k: v for k, v in opt.items() if v is not None}}


def order(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """changed/issued/review/woke first, then overdue by days (most first), then the rest."""
    def rank(r):
        if PLAN_NOW & set(r["reason"]):
            return (0, 0)
        return (1, -r["overdue_days"]) if "overdue" in r["reason"] else (2, 0)
    return sorted(rows, key=rank)


def cap(rows: list[dict[str, Any]], decide: int | None = None, containers: int = CONTAINER_CAP,
        age: dict[str, Any] | None = None) -> tuple[list[dict[str, Any]], int]:
    """Rows whose only reasons are decisions (overdue/woke/stale): at most `decide`
    (ANYTIME_TODO_DECIDE_CAP, 5), oldest first (most overdue, then the oldest `age`
    {task_id: updated_at}, so stale-only rows keep the oldest); container_done-only rows: at most 3."""
    decide = env_int("ANYTIME_TODO_DECIDE_CAP", 5) if decide is None else decide
    def pick(test, n):
        hit = [r for r in rows if r["reason"] and test(set(r["reason"]))]
        old = sorted(hit, key=lambda r: (-r["overdue_days"], str((age or {}).get(r.get("task_id")) or "~")))
        return {id(r) for r in old[n:]}
    drop = pick(lambda s: s <= DECIDE, decide) | pick(lambda s: s == {"container_done"}, containers)
    return [r for r in rows if id(r) not in drop], len(drop)


def _diff(e: dict[str, Any]) -> dict[str, Any]:
    try:
        d = json.loads(e.get("diff_json") or "{}")
    except (TypeError, ValueError):
        d = {}
    return d if isinstance(d, dict) else {}


def _key(e: dict[str, Any]) -> tuple:
    return (e.get("actor_handle") or e.get("actor_id"), e.get("kind") or e.get("event"), _diff(e).get("status"))


def personal(e: dict[str, Any], me_id: str | None, handle: str | None) -> bool:
    """Issued to me, a review request, an assignment to me, or a mention: never grouped."""
    d = _diff(e)
    if d.get("to") in ("issued", "review") or (e.get("kind") or "") in ("item_issue", "item_submit"):
        return True
    if me_id and me_id in (d.get("assignee_id"), d.get("dev_id"), d.get("owner_id")):
        return True
    return bool(handle) and f"@{handle}" in str(d.get("body") or "") + str(d.get("description") or "")


def _groups(events: Iterable[dict[str, Any]], me_id: str | None = None,
            handle: str | None = None) -> dict[tuple, list[dict[str, Any]]]:
    out: dict[tuple, list[dict[str, Any]]] = {}
    for e in events:
        if not personal(e, me_id, handle):
            out.setdefault(_key(e), []).append(e)
    return {k: v for k, v in out.items() if len(v) >= BATCH_MIN}


def batches(events: Iterable[dict[str, Any]], me_id: str | None = None,
            handle: str | None = None) -> list[dict[str, Any]]:
    """>= 3 non-personal events with the same (actor, kind, resulting status) -> one batch,
    oldest first. `event_seqs` is the exact set it covers (ack --batch acks only these)."""
    out = [{"actor_handle": k[0], "kind": k[1], "count": len(v),
            "task_ids": list(dict.fromkeys(e.get("task_id") for e in v)),
            "first_seq": v[0].get("seq"), "last_seq": v[-1].get("seq"),
            "event_seqs": [e.get("seq") for e in v]} for k, v in _groups(events, me_id, handle).items()]
    return sorted(out, key=lambda b: b["first_seq"] or 0)


def build(rows: list[dict[str, Any]], ctx: Ctx, handles: dict[str, str] | None = None,
          events: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """`events`: others' un-acked events. When given they decide `changed` (any of them, even
    if a later one is mine). A changed row's `last_actor_handle` is the latest non-self actor
    (events, else the server's last_other_actor_handle); a task whose
    events all fall in a batch is not `changed` (the batch carries it)."""
    latest: dict[str, str] = {}
    if events is not None:
        events = list(events)
        batched = {e.get("seq") for es in _groups(events, ctx.me_id, ctx.handle).values() for e in es}
        ctx = replace(ctx, changed_ids=frozenset(e.get("task_id") for e in events
                                                 if e.get("seq") not in batched))
        latest = {e.get("task_id"): e["actor_handle"] for e in events if e.get("actor_handle")}
    shaped = []
    for r in (r for r in rows if isinstance(r, dict) and not r.get("archived")):
        reasons = classify(r, ctx)
        if r.get("kind") == "item" and r.get("stage") == "draft" and not reasons:
            continue                                   # my fresh draft is not a ball
        if "changed" in reasons:                       # name who changed it, never me
            r = {**r, "last_actor_handle": latest.get(r.get("id")) or other_actor(r, ctx.handle)}
        shaped.append(shape(r, reasons, ctx, handles or {}))
    kept, more = cap(order(shaped), age={r.get("id"): r.get("updated_at") for r in rows if isinstance(r, dict)})
    bs = batches(events or [], ctx.me_id, ctx.handle)
    return {"schema": SCHEMA, "handle": ctx.handle,
            "generated_at": ctx.now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "plan": bool(bs) or any(PLAN_NOW & set(r["reason"]) for r in kept),
            "more": more, "rows": kept, "batches": bs}
