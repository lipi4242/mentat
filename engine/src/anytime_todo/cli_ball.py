"""The request side of `ball [--brief] [--changed SEQ|acked] [--drafts]` and `changes` (cli_me parses).

ball            every open row whose ball is mine; `archived=0` is always sent (an older Admin
                ignores it, so archived rows are also dropped here). Each row gets `overdue`
                from outstanding_due (= due_date, every repeat kind: a past daily routine IS
                overdue); next_due is display only. Overdue rows first.
--due-before D  only rows owed on or before D (client side; no server filter, final.md §13)
ball --brief    the attention view, contract mentat.attention/1 (brief.py). Reads: /tasks,
                /items?ball=me, /me, my un-acked /changes (never moves or marks the cursor),
                /cases/review-due, and /principals only when an item row lacks pm/dev handles.
                A stranger's text is screened as in the tick (attention_rows.screen, trust list).
--changed X     only rows others touched after seq X (`acked` = my feed cursor). Needs the
                0.8.3 `changed_since` feature (caps.py): an older Admin -> exit 1, never wider.
changes         feed.read plus: `caused_by_me` on every event, `own_skipped_ids` (seq, task_id,
                kind; at most 50), `batches` (brief.batches: personal events never batch; each
                batch names its `event_seqs`), and `cursor_note` always. No head or skipped
                counts: an honest one needs a per-event visibility join (final.md §12).
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from anytime_engine import clock, trust

from . import attention_rows, brief, caps, feed, occurrence, screen, work
from .api import Client

OWN_IDS_MAX = 50
CURSOR_NOTE = ("seq is global across all principals, so gaps between the seqs you see are events for "
               "others, not losses; own_skipped are your own writes, hidden (use --all); last_seq "
               "covers them, so `changes --ack <last_seq>` steps over them")


def ball(c: Client, s, a) -> int:
    q: dict[str, Any] = {"ball": s.handle, "status": "open", "kind": "all", "archived": 0}
    if a.changed is not None:
        caps.require(c, "changed_since")
        q["changed_since"] = feed.acked(c.api, s.handle) if a.changed == "acked" else a.changed
    rows, headers = c.get_with_headers("/tasks", q)
    feats = caps.remember(c, headers)
    if isinstance(rows, list):
        rows = [r for r in screen.authored(rows, feats) if not (isinstance(r, dict) and (r.get("archived") or _after(r, a.due_before)))]
    if a.brief:
        return work.show(attention(c, s.handle, rows if isinstance(rows, list) else []))
    if a.drafts or not isinstance(rows, list):
        return work.show(by_overdue(rows))
    drafts = c.get_json("/items", {"stage": "draft", "ball": s.handle})
    skip = {d.get("id") for d in drafts} if isinstance(drafts, list) else set()
    return work.show(by_overdue([r for r in rows if r.get("id") not in skip]))


def _after(row: dict[str, Any], before: str | None) -> bool:
    """--due-before D (client side, the ball list is bounded): no due, or due after D -> out."""
    due = row.get("outstanding_due") or row.get("due_date")
    return before is not None and (not due or str(due) > before)


_dicts = attention_rows.dicts
_events = attention_rows.events          # cli_decide reads my events through this name


def attention(c: Client, handle: str, rows: list[Any]) -> dict[str, Any]:
    merged = attention_rows.merged(c, handle, rows)
    me = feed.me_id(c)
    acked = feed.acked(c.api, handle)
    others = attention_rows.others(c, handle, me, acked)
    review = {r.get("id") for r in _dicts(c.get_json("/cases/review-due", {"for": handle}))}
    handles: dict[str, str] = {}
    if any(r.get("kind") == "item" and not (r.get("pm_handle") and r.get("dev_handle")) for r in merged):
        handles = brief.handle_map(c.get_json("/principals"))
    ctx = brief.Ctx(handle=handle, me_id=me, acked=acked, now_utc=clock._utcnow(),
                    review_due_ids=frozenset(review))
    doc = brief.build(merged, ctx, handles, others)
    trusted, by_id = trust.trusted_list(handle), {r.get("id"): r for r in merged}
    doc["rows"] = [attention_rows.screen(x, by_id.get(x["task_id"], {}), trusted) for x in doc["rows"]]
    return doc


def changes(c: Client, handle: str, include_own: bool) -> dict[str, Any]:
    me = feed.me_id(c)
    out = feed.read(c, handle, include_own=True)       # mine are split off here, with their ids
    events = [{**e, "caused_by_me": me is not None and e.get("actor_id") == me} for e in out["events"]]
    own = [e for e in events if e["caused_by_me"]]
    shown = events if include_own else [e for e in events if not e["caused_by_me"]]
    out.update(events=shown, own_skipped=0 if include_own else len(own),
               own_skipped_ids=[] if include_own else
               [{"seq": e.get("seq"), "task_id": e.get("task_id"), "kind": e.get("kind") or e.get("event")}
                for e in own[:OWN_IDS_MAX]],
               batches=brief.batches([e for e in shown if not e["caused_by_me"]], me, handle),
               cursor_note=CURSOR_NOTE)
    return out


def overdue(row: Any, now_utc: datetime) -> bool:
    """Past its outstanding_due (= due_date, every repeat kind; next_due is display only), or that
    day with its due time reached (the row's tz).
    That day without a time is due, not overdue. An unreadable date or zone is not overdue."""
    if not isinstance(row, dict):
        return False
    if row.get("outstanding_due"):
        row = {**row, "due_date": row["outstanding_due"]}
    try:
        if not occurrence.is_due(row, now_utc):
            return False
        local = now_utc.astimezone(ZoneInfo(row.get("tz") or occurrence.DEFAULT_TZ)).date()
        return local > date.fromisoformat(str(row["due_date"])) or bool(row.get("due_time"))
    except (ValueError, ZoneInfoNotFoundError):
        return False


def by_overdue(rows: Any) -> Any:
    """Every row gets `overdue`; the overdue ones first, the rest in the server's order."""
    if not isinstance(rows, list):
        return rows
    now = clock._utcnow()
    out = [{**r, "overdue": overdue(r, now)} if isinstance(r, dict) else r for r in rows]
    return sorted(out, key=lambda r: not (isinstance(r, dict) and r["overdue"]))
