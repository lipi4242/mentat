"""The attention gates, kept in engine state (design §2.5, §2.9b; Codex round-2 addendum).

Config (components.engine.attention in mentat.json; env ANYTIME_TODO_ATTENTION_TZ,
ANYTIME_TODO_DAILY_AT, ANYTIME_TODO_QUIET win): `tz` (default the agent's), `daily_at`
(07:00), `quiet` (e.g. 22:00-07:00; none by default).

GATE  anytime_todo.attention_gate = {
        "daily":  {"key": "<handle>|<tz>|<due day>", "shown": [task ids], "complete": bool},
        "weekly": "<handle>|<tz>|<ISO year>-W<week>",
        "woke":   {task_id: planned_date}}      a woke row is told once per planned_date
RUNS  anytime_todo.attention_runs = {"<local date>": runs}   (the last 14 days)

The due day is today once daily_at has passed, else yesterday: after any downtime the
latest missed day gets ONE catch-up run, never one per missed day (a first run, with no
checkpoint yet, simply waits for daily_at). A delivery counts only once the executor
succeeded: `commit` stages it (PENDING) and `finalize`, at the next read, applies it when
todo_labda was marked done after the stage, else drops it (the rows plan again).
Nothing to deliver moves the gates at once.
"""
from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from anytime_engine import clock, engine_manifest, mentat_manifest as mm

GATE, RUNS = "anytime_todo.attention_gate", "anytime_todo.attention_runs"
PENDING, CONCERN = "anytime_todo.attention_pending", "todo_labda"
RUNS_KEEP = 14


def conf() -> dict[str, str]:
    try:
        sec = engine_manifest.section().get("attention") or {}
    except mm.ManifestError:
        sec = {}
    sec = sec if isinstance(sec, dict) else {}
    env = os.environ.get
    return {"tz": env("ANYTIME_TODO_ATTENTION_TZ") or sec.get("tz") or clock.tz_name() or "",
            "daily_at": env("ANYTIME_TODO_DAILY_AT") or sec.get("daily_at") or "07:00",
            "quiet": env("ANYTIME_TODO_QUIET") or sec.get("quiet") or ""}


def _hm(text: str) -> int | None:
    try:
        h, m = str(text).strip().split(":")
        return int(h) * 60 + int(m)
    except ValueError:
        return None


def local_now(state, tz: str) -> datetime:
    """The tick's instant (state.now(): naive agent-local) in the attention tz."""
    z = clock.zone()
    t = state.now().replace(tzinfo=z) if z else state.now().astimezone()
    try:
        return t.astimezone(ZoneInfo(tz)) if tz else t.astimezone()
    except (ZoneInfoNotFoundError, ValueError):
        return t.astimezone()


def in_quiet(local: datetime, quiet: str) -> bool:
    start, _, end = quiet.partition("-")
    s, e, t = _hm(start), _hm(end), local.hour * 60 + local.minute
    if s is None or e is None or s == e:
        return False
    return s <= t < e if s < e else (t >= s or t < e)


def passed(local: datetime, daily_at: str) -> bool:
    at = _hm(daily_at)
    return at is None or local.hour * 60 + local.minute >= at


def due_day(local: datetime, daily_at: str) -> date:
    return local.date() if passed(local, daily_at) else local.date() - timedelta(days=1)


def keys(handle: str, tz: str, day: date) -> tuple[str, str]:
    iso = day.isocalendar()
    base = f"{handle}|{tz or 'local'}"
    return f"{base}|{day.isoformat()}", f"{base}|{iso[0]}-W{iso[1]:02d}"


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def load(state) -> dict[str, Any]:
    return dict(_dict(state.cache.get(GATE)))


def commit(state, ran: bool) -> None:
    """The read at this instant (once). Nothing planned (`ran` False): nothing can be lost, so
    the gates move now. Planned: the delivery is only STAGED (PENDING, saved with the state
    before the executor runs); `finalize` applies it once the executor marked todo_labda."""
    p = getattr(state, "_attention_pending", None)
    if not p or p["at"] != state.now().isoformat() or p["applied"]:
        return
    p["applied"] = True
    if ran:
        state.set_cache(PENDING, {k: v for k, v in p.items() if k != "applied"})
    else:
        _apply(state, p, ran=False)


def finalize(state) -> None:
    """At the next read: a staged delivery whose tick the executor marked done (todo_labda's
    mark_run, at or after the stage) is applied; an unmarked one (failed or unrouted executor)
    is dropped, so its rows plan again."""
    p = _dict(state.cache.get(PENDING))
    if not p or p.get("at") == state.now().isoformat():
        return
    last = state.concern_last_run.get(CONCERN)
    try:
        done = bool(last) and clock.read(last) >= clock.read(p["at"])
    except (KeyError, TypeError, ValueError):
        done = False
    if done:
        _apply(state, p, ran=True)
    state.cache.pop(PENDING, None)
    state.cache_timestamps.pop(PENDING, None)


def _apply(state, p: dict[str, Any], ran: bool) -> None:
    gate = load(state)
    if p["dkey"]:
        old = _dict(gate.get("daily"))
        prev = set(old.get("shown") or []) if old.get("key") == p["dkey"] else set()
        gate["daily"] = {"key": p["dkey"], "shown": sorted(prev | set(p["shown"])),
                         "complete": p["complete"]}
    if p["wkey"]:
        gate["weekly"] = p["wkey"]
    woke = {t: d for t, d in _dict(gate.get("woke")).items() if p["live"].get(t) == d}
    gate["woke"] = {**woke, **p["woke"]}
    state.set_cache(GATE, gate)
    if ran:
        runs = dict(_dict(state.cache.get(RUNS)))
        runs[p["local_date"]] = int(runs.get(p["local_date"]) or 0) + 1
        state.set_cache(RUNS, dict(sorted(runs.items())[-RUNS_KEEP:]))
