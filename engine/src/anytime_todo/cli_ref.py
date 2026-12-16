"""Refs: typed links from a task to something outside the store (design §3.3, client side only).

    task ref REF --add kind:value… --remove kind:value… [--rev N]   one call (POST /tasks/:id/refs)
    task new … --ref kind:value…                                   refs on create (`source:` dedups)
    task find-ref kind:value [--status open]     exact lookup (GET /tasks?ref=…&archived=0), brief rows
    task close-ref kind:value [--note N] [--reason R] [--include-due] [--dry-run]
        POST /tasks/close-ref, repeated while the server says `more` (50 per call); prints
        {closed, skipped}. The server never closes a task with a due_date unless --include-due (skipped `has_due`: "still open:
        deadline"). --dry-run = find-ref filtered to what would close; writes nothing.

kind: case, mail, event, pr, url, brain, source. value: 1–500 characters, no whitespace.
Conventions: case:<handle>/<case-id>, mail:<message-id>, pr:<https url>, source:<system>:<id>.
Gated on X-Todo-Features (`ref`; `close_ref`): an older Admin -> exit 3, nothing sent.
Every row carries a `todo:<id>` line the outside side may store.
"""
from __future__ import annotations

import argparse
import sys
from typing import Any

from . import caps, cli_decide, exits, screen, work

KINDS = ("case", "mail", "event", "pr", "url", "brain", "source")
VERBS = ("ref", "find-ref", "close-ref")
MAX_PER_CALL = 20
MAX_PAGES = 100  # the server closes at most 50 per page: a hard stop on a runaway cursor
DEADLINE = "still open: deadline"


def parse(text: str) -> dict[str, str]:
    kind, sep, value = (text or "").partition(":")
    if not sep or kind not in KINDS:
        raise work.UsageError(f"ref {text!r}: write it as kind:value, kind one of {', '.join(KINDS)}")
    if not 1 <= len(value) <= 500 or any(ch.isspace() for ch in value):
        raise work.UsageError(f"ref {text!r}: the value is 1–500 characters without whitespace")
    return {"kind": kind, "value": value}


def add_new_ref(n: argparse.ArgumentParser) -> None:
    n.add_argument("--ref", action="append", default=[], metavar="KIND:VALUE",
                   help="a ref on create (repeat); source:<system>:<id> makes an import idempotent")


def new_refs(c, a: argparse.Namespace) -> list[dict[str, str]] | None:
    refs = [parse(r) for r in getattr(a, "ref", None) or []]
    if refs:
        caps.require(c, "ref")
    return refs or None


def add(p) -> None:
    r = p.add_parser("ref", help="add/remove refs (case:, mail:, pr:, source: …)", description=exits.EXIT_HELP)
    r.add_argument("id")
    r.add_argument("--add", action="append", default=[], metavar="KIND:VALUE")
    r.add_argument("--remove", action="append", default=[], metavar="KIND:VALUE")
    work.add_rev(r)
    f = p.add_parser("find-ref", help="the tasks carrying a ref", description=exits.EXIT_HELP)
    f.add_argument("ref")
    f.add_argument("--status", help="e.g. open")
    k = p.add_parser("close-ref", help="close the plain todos carrying a ref (one server call)",
                     description=exits.EXIT_HELP)
    k.add_argument("ref")
    k.add_argument("--note")
    k.add_argument("--reason", choices=cli_decide.REASONS)
    k.add_argument("--include-due", action="store_true", help="also close tasks that have a deadline")
    k.add_argument("--dry-run", action="store_true", help="show what would close; write nothing")
    for q in (r, f, k):
        exits.add_json(q)


def run(c, a: argparse.Namespace) -> int:
    fn = {"ref": _ref, "find-ref": _find, "close-ref": _close}[a.verb]
    return exits.guard(a, lambda: fn(c, a))


def _ref(c, a: argparse.Namespace) -> int:
    add, rm = [parse(x) for x in a.add], [parse(x) for x in a.remove]
    if not add and not rm:
        raise work.UsageError("task ref needs --add or --remove")
    if len(add) + len(rm) > MAX_PER_CALL:
        raise work.UsageError(f"at most {MAX_PER_CALL} refs per call")
    caps.require(c, "ref")
    path = work.task_path(work.resolve(c, a.id))
    return work.show(c.send("POST", path + "/refs", {"add": add or None, "remove": rm or None,
                                                     "expected_rev": work.rev_of(c, path, a.rev)}))


def _rows(c, ref: dict[str, str], status: str | None) -> list[dict[str, Any]]:
    rows = c.get_json("/tasks", {"ref": f"{ref['kind']}:{ref['value']}", "archived": 0, "status": status})
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def brief(raw: dict[str, Any]) -> dict[str, Any]:
    r = screen.output(raw)                       # before the reshape drops created_by
    out = {"task_id": r.get("id"), "kind": r.get("kind"), "title": r.get("title"),
           "status": r.get("status"), "due": r.get("due_date"), "todo": f"todo:{r.get('id')}"}
    return screen.mark({k: v for k, v in out.items() if v is not None}, r)


def _find(c, a: argparse.Namespace) -> int:
    ref = parse(a.ref)
    caps.require(c, "ref")
    return work.show({"ref": a.ref, "rows": [brief(r) for r in _rows(c, ref, a.status)]})


def skip_reason(r: dict[str, Any], include_due: bool) -> str | None:
    """The server's guard (design §3.2 + addendum), as a preview only — the server decides."""
    if r.get("kind") not in (None, "todo"):
        return "not_todo"
    if r.get("status") != "open" or r.get("archived"):
        return "not_open"
    if r.get("repeat_rule"):
        return "repeating"
    return "has_due" if r.get("due_date") and not include_due else None


def _close(c, a: argparse.Namespace) -> int:
    ref = parse(a.ref)
    caps.require(c, "ref", "close_ref")
    if a.dry_run:
        rows = _rows(c, ref, None)
        return work.show({"ref": a.ref, "dry_run": True,
                          "would_close": [brief(r) for r in rows if not skip_reason(r, a.include_due)],
                          "would_skip": [{"id": r.get("id"), "reason": skip_reason(r, a.include_due)}
                                         for r in rows if skip_reason(r, a.include_due)]})
    closed: list[Any] = []
    skipped_all: list[Any] = []
    after: str | None = None
    incomplete = remaining = None
    for _ in range(MAX_PAGES):
        out = c.send("POST", "/tasks/close-ref", {"ref": a.ref, "note": work.text(a.note, "note"), "reason": a.reason,
                                                  "include_due": True if a.include_due else None, "after": after})
        out = out if isinstance(out, dict) else {}
        closed += out.get("closed") or []
        skipped_all += [s for s in out.get("skipped") or [] if isinstance(s, dict)]
        if not out.get("more"):  # an older server has no `more`: one call, as before
            incomplete = None
            break
        nxt = out.get("next_after")
        remaining, incomplete = out.get("remaining"), True
        if not nxt or nxt == after:  # a cursor that does not advance would loop forever
            break
        after = nxt
    skipped = [{**s, "note": DEADLINE} if s.get("reason") == "has_due" else s for s in skipped_all]
    result = {"ref": a.ref, "closed": closed, "skipped": skipped,
              "still_open_deadline": [s.get("id") for s in skipped if s.get("reason") == "has_due"],
              "todo": [f"todo:{i}" for i in closed]}
    if incomplete:
        work.show({**result, "incomplete": True, "remaining": remaining})
        print("[anytime_todo] close-ref stopped before the end; run it again to continue", file=sys.stderr)
        return 3
    return work.show(result)
