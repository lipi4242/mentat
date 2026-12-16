"""The attention rows, built in one place for `ball --brief` (cli_ball.attention) and the tick
(attention.read), so the two views cannot drift apart.

    merged(c, handle, rows)            the ball rows with /items?ball=me merged in
    events(c, handle, since)           my un-acked events, at most feed.MAX_EVENTS; read only
    others(c, handle, me, since)       those events, minus mine
    shape_all(rows, ctx, trusted, keep, latest)   classify -> keep -> shape -> screen
    screen(shaped, row, trusted)       no stranger's text (title, list)

`keep(why, row)` is the tick's gate filter; `ball --brief` builds through brief.build and
screens its rows here.
"""
from __future__ import annotations

from typing import Any, Callable

from anytime_engine import trust

from . import brief, feed
from .api import Client


def dicts(value: Any) -> list[dict[str, Any]]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def merged(c: Client, handle: str, rows: Any) -> list[dict[str, Any]]:
    items = {i.get("id"): i for i in dicts(c.get_json("/items", {"ball": handle}))}
    return [{**r, **items.get(r.get("id"), {})} for r in dicts(rows)]


def events(c: Client, handle: str, since: int) -> list[dict[str, Any]]:
    """My un-acked events, at most feed.MAX_EVENTS; read only (no `seen` mark)."""
    out: list[dict[str, Any]] = []
    while len(out) < feed.MAX_EVENTS:
        rows = feed._page(c, handle, since, feed.PAGE)
        out += rows
        if len(rows) < feed.PAGE:
            break
        since = rows[-1]["seq"]
    return out[:feed.MAX_EVENTS]


def others(c: Client, handle: str, me: Any, since: int) -> list[dict[str, Any]]:
    return [e for e in events(c, handle, since) if e.get("actor_id") != me]


def shape_all(rows: list[dict[str, Any]], ctx: brief.Ctx, trusted: set[str] | None,
              keep: Callable[[list[str], dict[str, Any]], list[str]],
              latest: dict[Any, str]) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        why = keep(brief.classify(r, ctx), r)
        if "changed" in why:                                # name who changed it, never me
            r = {**r, "last_actor_handle": latest.get(r.get("id")) or brief.other_actor(r, ctx.handle)}
        if why:
            out.append(screen(brief.shape(r, why, ctx, {}), r, trusted))
    return out


def screen(shaped: dict[str, Any], row: dict[str, Any], trusted: set[str] | None) -> dict[str, Any]:
    """No stranger's text: a stranger's row loses title AND list (withheld); with a trust list,
    `list` (the root's title) stays only when its creator (`list_created_by`) is trusted."""
    if trusted is None:
        return shaped
    out = {k: v for k, v in shaped.items() if k != "list"}
    if trust.from_stranger(row, trusted):
        return {**out, "title": None, "withheld": True}
    root = row.get("list_created_by")
    if shaped.get("list") is not None and root and not trust.from_stranger({"created_by": root}, trusted):
        out["list"] = shaped["list"]
    return out
