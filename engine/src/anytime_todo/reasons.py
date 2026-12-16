"""The attention classifier, pure: why a ball row needs me (design §2.5, §2.9b).

    classify(row, ctx) -> [reason]   in REASONS order; [] = on my ball, nothing to decide

changed    any non-self event after my cursor (Ctx.changed_ids: from the feed or the server's
           changed_since; without it a weaker guess: last_seq > acked, last actor not me)
issued     an item issued to me as its developer     review   an item in review, I am its PM
woke       planned_date (a snooze) is today or past  overdue  overdue_days > 0, not snoozed
stale      updated_at older than Ctx.stale_days (ANYTIME_TODO_STALE_DAYS, 14), not snoozed
container_done  a row with children (`progress`, or `children_open` > 0; never overdue or
           stale) whose server count of open DIRECT children (`children_open`: every child, also
           the ones I cannot see; done/dropped count as finished) is 0. No field -> never (fail
           closed): leaf progress done==total can hide an open middle child or a hidden one.
stale_draft  my draft item, untouched for stale_days (a fresh draft gets no reason)
review_due   listed by /cases/review-due (Ctx.review_due_ids)
Overdue counts from `outstanding_due` (= due_date) for every repeat kind (final.md §7): a past
daily routine IS overdue until done. `next_due` is display only. An older Admin sends neither
field nor overdue_days: they are computed from due_date here.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

REASONS = ("changed", "issued", "review", "woke", "overdue", "stale", "container_done",
           "stale_draft", "review_due")
PLAN_NOW = frozenset({"changed", "issued", "review", "woke"})   # these plan the tick at once
DECIDE = frozenset({"overdue", "woke", "stale"})                 # capped decision rows
DEFAULT_TZ = "Europe/Budapest"


def env_int(name: str, default: int) -> int:
    try:
        return max(0, int(os.environ.get(name, default)))
    except ValueError:
        return default


def default_stale_days() -> int:
    return env_int("ANYTIME_TODO_STALE_DAYS", 14)


@dataclass(frozen=True)
class Ctx:
    handle: str
    me_id: str | None
    acked: int
    now_utc: datetime
    changed_ids: frozenset[str] | None = None   # None: judge by last_seq/last_actor_handle
    review_due_ids: frozenset[str] = frozenset()
    stale_days: int = field(default_factory=default_stale_days)


def today(row: dict[str, Any], now_utc: datetime) -> date:
    try:
        return now_utc.astimezone(ZoneInfo(row.get("tz") or DEFAULT_TZ)).date()
    except (ZoneInfoNotFoundError, ValueError):
        return now_utc.astimezone(ZoneInfo(DEFAULT_TZ)).date()


def next_due(row: dict[str, Any]) -> str | None:
    """Display only."""
    return row["next_due"] if "next_due" in row else row.get("due_date")


def outstanding_due(row: dict[str, Any]) -> str | None:
    """The occurrence still owed: what overdue counts from."""
    return row.get("outstanding_due") or row.get("due_date")


def overdue_days(row: dict[str, Any], now_utc: datetime) -> int:
    """The server's value; an older Admin's row: whole days past outstanding_due/due_date."""
    if isinstance(row.get("overdue_days"), int):
        return row["overdue_days"]
    try:
        return max(0, (today(row, now_utc) - date.fromisoformat(str(outstanding_due(row)))).days)
    except ValueError:
        return 0


def _older(stamp: Any, now_utc: datetime, days: int) -> bool:
    try:
        at = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
        return at.tzinfo is not None and now_utc - at > timedelta(days=days)
    except ValueError:
        return False


def _is_me(row: dict[str, Any], role: str, ctx: Ctx) -> bool:
    handle, pid = (("dev_handle", "dev_id") if role == "dev" else ("pm_handle", "owner_id"))
    if row.get(handle) is None and row.get(pid) is None:
        return True                       # the ball query already says it is mine
    return row.get(handle) == ctx.handle or (ctx.me_id is not None and row.get(pid) == ctx.me_id)


def snoozed_until(row: dict[str, Any], now_utc: datetime) -> str | None:
    p = row.get("planned_date")
    return p if p and str(p) > today(row, now_utc).isoformat() else None


def other_actor(row: dict[str, Any], handle: str) -> str | None:
    """Who else touched it last: the server's last_other_actor_handle (A1), else
    last_actor_handle when that is not me."""
    last = row.get("last_actor_handle")
    return row.get("last_other_actor_handle") or (last if last != handle else None)


def classify(row: dict[str, Any], ctx: Ctx) -> list[str]:
    item, stage, now = row.get("kind") == "item", row.get("stage"), ctx.now_utc
    stale = _older(row.get("updated_at"), now, ctx.stale_days)
    if item and stage == "draft":
        return ["stale_draft"] if stale else []
    if ctx.changed_ids is not None:
        changed = row.get("id") in ctx.changed_ids
    else:
        changed = int(row.get("last_seq") or 0) > ctx.acked and other_actor(row, ctx.handle) is not None
    snoozed, planned = snoozed_until(row, now), row.get("planned_date")
    open_kids = row.get("children_open")
    open_kids = open_kids if type(open_kids) is int else None
    container = row.get("progress") is not None or bool(open_kids)   # a leaf may say 0: no children
    hits = {"changed": changed,
            "issued": item and stage == "issued" and _is_me(row, "dev", ctx),
            "review": item and stage == "review" and _is_me(row, "pm", ctx),
            "woke": bool(planned) and not snoozed,
            "overdue": not container and not snoozed and overdue_days(row, now) > 0,
            "stale": not container and not snoozed and stale,
            "container_done": row.get("progress") is not None and open_kids == 0,
            "review_due": row.get("id") in ctx.review_due_ids}
    return [r for r in REASONS if hits.get(r)]
