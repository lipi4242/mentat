"""One output path for the server's text (CISO 0.8.3 M3): what a stranger wrote never reaches stdout.

    activate(handle, root) -> trusted | None   work.client() calls it: the trust list for this run
    output(value) -> value                      work.show runs everything it prints through it
    mark(shaped, screened) -> shaped            a verb that reshapes rows screens them (output) BEFORE
                                                shaping, then carries the mark over
    authored(rows, feats) -> rows               the `text_updated_by` feature gate (M2)

With a trust list (anytime_engine.trust), the walker replaces every dict a stranger wrote with a
notice: the non-text keys in KEEP, `withheld: true` and NOTE. Who wrote a dict: `created_by` and
`text_updated_by` (task, item, case, AC, link rows), `author_id` (a comment), `submitted_by` (a
report), `actor_id` on an event (a dict with a `seq`). A trusted row keeps its text, but `list` (the
root's title) only when `list_created_by` is trusted, as in the tick (attention.screen). No trust
list = every value unchanged.
"""
from __future__ import annotations

from typing import Any

from anytime_engine import trust

NOTE = "withheld (untrusted author)"
KEEP = ("id", "task_id", "item_id", "key", "kind", "status", "stage", "archived", "rev", "seq", "at",
        "due_date", "due_time", "tz", "repeat_rule", "outstanding_due", "next_due", "planned_date",
        "overdue_days", "missed_since", "owner_id", "assignee_id", "dev_id", "project_id", "number",
        "priority", "round", "created_by", "text_updated_by", "author_id", "submitted_by", "actor_id",
        "actor_handle", "caused_by_me", "updated_at", "created_at")
UNKNOWN = "?"   # an advertised `text_updated_by` that a row lacks: nobody on any list

_trusted: set[str] | None = None


def activate(handle: str | None, root=None) -> set[str] | None:
    global _trusted
    _trusted = trust.trusted_list(handle, root)
    return _trusted


def _stranger(d: dict[str, Any], t: set[str]) -> bool:
    if "created_by" in d or "text_updated_by" in d:
        return trust.from_stranger(d, t)
    for k in ("author_id", "submitted_by"):
        if k in d:
            return trust.from_stranger({"created_by": d[k]}, t)
    if "seq" in d and "actor_id" in d:
        return trust.from_stranger({"created_by": d["actor_id"]}, t)
    return False


def _list_ok(d: dict[str, Any], t: set[str]) -> bool:
    root = d.get("list_created_by")
    return bool(root) and not trust.from_stranger({"created_by": root}, t)


def _walk(v: Any, t: set[str]) -> Any:
    if isinstance(v, list):
        return [_walk(x, t) for x in v]
    if not isinstance(v, dict):
        return v
    if _stranger(v, t):
        return {**trust.notice(v, KEEP), "note": NOTE}
    row_like = "created_by" in v
    return {k: _walk(x, t) for k, x in v.items() if not (row_like and k == "list" and not _list_ok(v, t))}


def output(value: Any, trusted: set[str] | None | bool = True) -> Any:
    """`trusted=True`: the list activate() set for this run."""
    t = _trusted if trusted is True else trusted
    return value if t is None else _walk(value, t)


def mark(shaped: dict[str, Any], r: dict[str, Any]) -> dict[str, Any]:
    """A reshaped row (brief) of a screened `r`: a notice's mark carried over, no text key."""
    if not r.get("withheld"):
        return shaped
    return {**{k: v for k, v in shaped.items() if k not in ("title", "description", "list")},
            "withheld": True, "note": NOTE}


def authored(rows: list[Any], feats: frozenset[str], trusted: set[str] | None | bool = True) -> list[Any]:
    """With a trust list and an Admin that advertises `text_updated_by`, a row that lacks it is not
    trusted (fail closed). Not advertised, or no list: rows as they came (created_by, and any
    text_updated_by a source sends, as before)."""
    t = _trusted if trusted is True else trusted
    if t is None or "text_updated_by" not in feats:
        return rows
    return [{**r, "text_updated_by": UNKNOWN} if isinstance(r, dict) and "text_updated_by" not in r else r
            for r in rows]
