"""The todo CLI's exit contract, in one place (every verb of `python3 -m anytime_todo.cli`).

    0  done (also an idempotent no-op)
    1  the target does not exist, is not visible, or the server refused it (4xx)
    2  usage error, nothing sent
    3  infrastructure: no HTTP answer (down, unconfigured, Admin too old), 401, 408, 425, 429,
       5xx — retry later. For `done`: the work is recorded, the completion did not land.

    code(e) -> int          the table above for an exception
    guard(a, fn) -> int     run a verb under it: the error to stderr (and as JSON with --json)
    wire(parser)            every leaf sub-parser: EXIT_HELP in its description, and --json
    day(text) -> str        a YYYY-MM-DD argparse type
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from typing import Callable

from . import feed, form, settings, work
from .api import TodoApiError

EXIT_HELP = ("exit codes: 0 done (also an idempotent no-op) · 1 the target does not exist, is not "
             "visible, or the server refused it · 2 usage error, nothing sent · 3 infrastructure "
             "(network, unconfigured, auth, rate limit or timeout, Admin older than 0.8.3, 5xx): retry later")
JSON_HELP = "JSON output (the work verbs always print JSON; errors as JSON too)"
RETRY = frozenset({401, 408, 425, 429})     # with any 5xx and no answer at all: 3, retry later
ERRORS = (work.UsageError, TodoApiError, settings.TodoConfigError, feed.CursorError, form.FormError)


def code(e: Exception) -> int:
    if isinstance(e, work.UsageError):
        return 2
    if isinstance(e, (form.FormError, feed.CursorError)):
        return 1
    st = getattr(e, "status", None)
    return 3 if st is None or st in RETRY or st >= 500 else 1


def fail(a: argparse.Namespace, e: Exception) -> int:
    n = code(e)
    if getattr(a, "json", False):
        print(json.dumps({"error": str(e), "exit": n}, ensure_ascii=False))
    print(f"[anytime_todo] {e}", file=sys.stderr)
    return n


def guard(a: argparse.Namespace, fn: Callable[[], int]) -> int:
    try:
        return fn()
    except ERRORS as e:
        return fail(a, e)


def add_json(p: argparse.ArgumentParser) -> None:
    p.add_argument("--json", action="store_true", help=JSON_HELP)


def wire(p: argparse.ArgumentParser) -> None:
    """Every parser shows EXIT_HELP; every leaf (a verb) takes --json. Run once, after all add()."""
    if EXIT_HELP not in (p.description or ""):
        p.description = f"{p.description}\n\n{EXIT_HELP}" if p.description else EXIT_HELP
    subs = [x for x in p._actions if isinstance(x, argparse._SubParsersAction)]
    for s in subs:
        for q in dict.fromkeys(s.choices.values()):
            wire(q)
    if not subs and not any("--json" in x.option_strings for x in p._actions):
        add_json(p)


def day(text: str) -> str:
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a YYYY-MM-DD date: {text!r}") from None
