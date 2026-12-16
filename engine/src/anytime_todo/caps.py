"""What the Admin at TODO_API can answer: the `X-Todo-Features` header of `GET /tasks`.

A 0.8.3 Admin lists its read features (design §2.1), e.g.
`archived,older_than,changed_since,next_due,list,last_seq` (wave B adds `ref,refs`).
An older Admin sends no header, and it IGNORES unknown query parameters, so a filter
it does not know would come back as a WIDER answer. Hence this module fails closed:
no header means no features, and `require` refuses before the filter is ever sent.

Interface (for the cli_* modules and the attention concern):

    features(c) -> frozenset[str]     the server's features; one probe per process and API
                                      (`GET /tasks?root=1&archived=0`), unless already known
    remember(c, headers) -> frozenset  record the header of a /tasks answer already in hand
                                      (saves the probe); a missing header records "none"
    has(c, feature) -> bool
    require(c, *features) -> None     raises TodoApiError naming the first missing one:
        "the Admin at <api> is older than 0.8.3: <feature> missing; ask the owner to deploy it"

A failed probe (HTTP error, unreachable) raises its TodoApiError and caches nothing.
"""
from __future__ import annotations

from typing import Any

from .api import Client, TodoApiError

HEADER = "x-todo-features"
PROBE = ("/tasks", {"root": 1, "archived": 0})

_known: dict[str, frozenset[str]] = {}


def parse(value: str | None) -> frozenset[str]:
    """`a, b,,c` -> {a, b, c}; None or blank -> empty (fail closed)."""
    return frozenset(p.strip() for p in (value or "").split(",") if p.strip())


def remember(c: Client, headers: dict[str, Any]) -> frozenset[str]:
    got = parse(headers.get(HEADER))
    _known[c.api] = got
    return got


def features(c: Client) -> frozenset[str]:
    if c.api not in _known:
        _, headers = c.get_with_headers(*PROBE)
        remember(c, headers)
    return _known[c.api]


def has(c: Client, feature: str) -> bool:
    return feature in features(c)


def require(c: Client, *wanted: str) -> None:
    have = features(c)
    for f in wanted:
        if f not in have:
            raise TodoApiError(f"the Admin at {c.api} is older than 0.8.3: {f} missing; "
                               "ask the owner to deploy it")


def forget() -> None:
    """Drop what is known (tests; a long-running process after a deploy)."""
    _known.clear()
