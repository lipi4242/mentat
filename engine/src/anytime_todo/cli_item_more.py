"""`item list` (0.8.3 defaults, --brief, --pr) and `item receipt`; handle resolution (`who`).

    item list [--project WEB] [--stage S,…] [--all] [--pm H] [--dev H] [--ball H]
              [--older-than 30|30d] [--pr URL] [--brief] [--json]
        done and dropped are left out unless --all or an explicit --stage.
        --brief: rows of key, stage, age_days (since issue when issued), pm, dev, title.
        --pr URL: the items linking that PR (a 0.8.3 Admin; an older one ignores the filter
        and would answer every item, so the CLI refuses first: exit 3).
    item receipt KEY --pr URL [--merged REPO#N] [--deployed ok|unknown] [--sha SHA] [--json]
        links the PR if it is not linked yet, then ONE `[receipt] pr URL …` comment. Idempotent
        per (item, PR URL): a second run writes nothing and answers "already": true. The item
        stays where it is; the PM decides.

--pm, --dev, --ball, --assignee take a handle or a principal id (GET /principals, once per
process); an unknown one exits 2 and lists the close matches.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
from datetime import datetime
from typing import Any

from anytime_engine import clock

from . import brief, caps, cli_once, exits, feed, screen, work
from .api import seg

OPEN_STAGES = "draft,issued,taken,review,hold"
# /items?pr has no feature name of its own: `last_seq` (A1) stands in for A2's filter. This holds
# only while A1 and A2 deploy as one worker; the server should advertise `items_pr` (review note).
PR_FEATURE = "last_seq"
SHA = re.compile(r"^[0-9a-f]{7,40}$")
_principals: dict[str, dict[str, str]] = {}


def who(c, value: str | None, want: str = "handle") -> str | None:
    """A handle or an id -> the handle (want="handle") or the id (want="id")."""
    if not value:
        return value
    if c.api not in _principals:
        _principals[c.api] = brief.handle_map(c.get_json("/principals"))
    ids = _principals[c.api]
    by_handle = {h: i for i, h in ids.items()}
    pid = value if value in ids else by_handle.get(value)
    if pid is None:
        near = difflib.get_close_matches(value, list(by_handle), n=3, cutoff=0.5)
        raise work.UsageError(f"unknown handle {value!r}" + (f"; did you mean: {', '.join(near)}" if near
                                                             else f"; known: {', '.join(sorted(by_handle))}"))
    return pid if want == "id" else ids[pid]


def _days(text: str) -> int:
    m = re.fullmatch(r"(\d{1,5})d?", text or "")
    if not m:
        raise argparse.ArgumentTypeError("--older-than takes days: 30 or 30d")
    return int(m.group(1))


def add(p) -> None:
    ls = p.add_parser("list", help="items (done/dropped hidden unless --all or --stage); --brief, --pr",
                      description=exits.EXIT_HELP)
    for opt in ("--project", "--stage", "--pm", "--dev", "--ball"):
        ls.add_argument(opt)
    ls.add_argument("--older-than", type=_days, help="days since the last move (issued: since issue); 30 or 30d")
    ls.add_argument("--all", action="store_true", help="also done and dropped")
    ls.add_argument("--pr", metavar="URL", help="only items linking this PR")
    ls.add_argument("--brief", action="store_true", help="key, stage, age_days, pm, dev, title")
    r = p.add_parser("receipt", help="a PR landed: link it (once) and leave one [receipt] comment",
                     description=exits.EXIT_HELP)
    r.add_argument("ref")
    r.add_argument("--pr", required=True, metavar="URL")
    r.add_argument("--merged", metavar="REPO#N")
    r.add_argument("--deployed", choices=("ok", "unknown"))
    r.add_argument("--sha")
    for q in (ls, r):
        exits.add_json(q)


def run(c, a: argparse.Namespace) -> int:
    return exits.guard(a, lambda: (_list if a.verb == "list" else _receipt)(c, a))


def _list(c, a: argparse.Namespace) -> int:
    q = {"project": a.project, "stage": a.stage or (None if a.all else OPEN_STAGES),
         "pm": who(c, a.pm), "dev": who(c, a.dev), "ball": who(c, a.ball), "older_than": a.older_than}
    if a.pr is not None:
        caps.require(c, PR_FEATURE)
        q["pr"] = a.pr
    rows = c.get_json("/items", q)
    if not a.brief or not isinstance(rows, list):
        return work.show(rows)
    handles = brief.handle_map(c.get_json("/principals"))
    now = clock._utcnow()
    return work.show([_brief(r, handles, now) for r in rows if isinstance(r, dict)])


def _brief(raw: dict[str, Any], handles: dict[str, str], now: datetime) -> dict[str, Any]:
    r = screen.output(raw)                       # before the reshape drops created_by
    return screen.mark(_shape(r, handles, now), r)


def _shape(r: dict[str, Any], handles: dict[str, str], now: datetime) -> dict[str, Any]:
    since = (r.get("issued_at") if r.get("stage") == "issued" else None) or r.get("updated_at")
    try:
        age = (now - datetime.fromisoformat(str(since).replace("Z", "+00:00"))).days
    except ValueError:
        age = None
    return {"key": r.get("key"), "stage": r.get("stage"), "age_days": age,
            "pm": handles.get(r.get("owner_id")), "dev": handles.get(r.get("dev_id")), "title": r.get("title")}


def _said(item: dict[str, Any], mark: str, me: str | None) -> bool:
    """MY receipt only: anyone who sees the item may comment, and their words must not block mine."""
    for e in item.get("events") or []:
        if e.get("actor_id") != me:
            continue
        try:
            body = json.loads(e.get("diff_json") or "{}").get("body") if e.get("kind") == "commented" else None
        except (TypeError, ValueError, AttributeError):
            body = None
        if isinstance(body, str) and (body == mark or body.startswith(mark + " ")):
            return True
    return False


def _receipt(c, a: argparse.Namespace) -> int:
    if a.sha is not None and not SHA.match(a.sha):
        raise work.UsageError("--sha is a commit sha: 7–40 lowercase hex characters")
    if not re.fullmatch(r"https?://\S{1,2000}", a.pr):
        raise work.UsageError("--pr is an http(s) URL")
    item = c.get_json("/items/" + seg(a.ref))
    key, mark = item.get("key") or a.ref, f"[receipt] pr {a.pr}"
    if _said(item, mark, feed.me_id(c)):
        return work.show({"item": key, "pr": a.pr, "already": True, "linked": False})
    rev, linked = item["rev"], not any(lk.get("kind") == "pr" and lk.get("url") == a.pr and not lk.get("removed_at")
                                       for lk in item.get("links") or [])
    if linked:
        rev = c.send("POST", f"/items/{seg(item['id'])}/links", {"kind": "pr", "url": a.pr, "expected_rev": rev})["rev"]
    extra = [f"merged {a.merged}" if a.merged else "", f"deployed {a.deployed}" if a.deployed else "",
             f"sha={a.sha}" if a.sha else ""]
    text = " · ".join([mark, *[x for x in extra if x]])
    cli_once.comment(c, item["id"], text, rev)
    return work.show({"item": key, "pr": a.pr, "already": False, "linked": linked, "comment": text})
