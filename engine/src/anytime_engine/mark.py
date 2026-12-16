"""tick --mark: the executor's "I did it", receipt first, then a name check.

The receipt is written FIRST and is what counts: the work is done, so a broken
state file must not make the executor believe it failed (and retry an outbound
action). The state update is best effort on top.

Only then is the name checked. Known = a registered concern, or a mark-shaped
name (a `delivered:` message receipt — the todo outage mark too — or a
`review-window:`). An unknown name is still recorded, but it gets a stderr line
with suggestions, no "marked done", and exit 1: the attention gate and the daily
message key on the exact name, so a typo used to leave them due forever behind
a success line.
"""
from __future__ import annotations

import difflib
import sys

from . import clock, receipts, registry
from .state import State, StateUnavailable

MARK_PREFIXES = (receipts.DELIVERY_PREFIX, receipts.REVIEW_PREFIX)


def _concern_names(plugins: list[str] | None) -> tuple[set[str], str]:
    """Registered concerns; when none are loaded yet (the CLI), load the packs.
    Returns the names and, if the packs could not be loaded, why."""
    names = set(registry.all_concerns())
    if names:
        return names, ""
    try:
        registry.discover(plugins)
    except Exception as e:   # no packs here: every concern name is unknown
        return set(), f" (no concern packs loaded: {e})"
    return set(registry.all_concerns()), ""


def unknown(names: list[str], plugins: list[str] | None = None) -> dict[str, str]:
    """{unknown name: its stderr line}; empty when every name is known."""
    todo = [n for n in names if not n.startswith(MARK_PREFIXES)]
    if not todo:
        return {}
    known, why = _concern_names(plugins)
    lines = {}
    for n in todo:
        if n in known:
            continue
        near = difflib.get_close_matches(n, sorted(known), n=3, cutoff=0.6)
        hint = f" — did you mean: {', '.join(near)}?" if near else ""
        lines[n] = (f"[tick] --mark {n}: not a registered concern{hint}{why}; "
                    "recorded, but nothing waits for this name")
    return lines


def mark(names: list[str], result: str, plugins: list[str] | None = None) -> int:
    try:
        state = State.load()
    except StateUnavailable as e:
        now = clock.now()
        for name in names:
            receipts.append(name, trigger=None, result=result, at=now)
        print(f"[tick] receipts recorded; state NOT updated ({e})", file=sys.stderr)
        state = None
    else:
        for name in names:
            state.mark_run(name, result)
        state.save()
    bad = unknown(names, plugins)
    for line in bad.values():
        print(line, file=sys.stderr)
    done = [n for n in names if n not in bad]
    if state is not None and done:
        print(f"marked done: {', '.join(done)}")
    return 1 if bad else 0
