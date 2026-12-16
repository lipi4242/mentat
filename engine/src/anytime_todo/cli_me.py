"""`me`, `ball`, `changes [--ack SEQ] [--all]`, `project list` — who I am, what is on me, what changed.

    me                 my principal (from the token: the token IS the actor)
    ball               every open task, case and item whose ball is mine; each row gets
                       `overdue` (true: its outstanding/due date passed, or that day's due time did,
                       in the row's tz), and the overdue rows come first (otherwise the server's order)
    ball --brief       the attention view (mentat.attention/1): why each row needs me (cli_ball.py)
    ball --changed [SEQ|acked]  only rows others touched after SEQ / my cursor (0.8.3 Admin)
    ball --due-before D  only rows owed on or before D (client-side filter)
    changes            the events for me after the cursor (JSON; `last_seq`, `more`, and
                       `ack_command`: the exact command to run once every event shown is handled;
                       `cursor_note`, `batches`, `own_skipped_ids`, `seq_head`: cli_ball.py)
    changes --ack SEQ  after handling the events up to SEQ: move the cursor there
    ack REF [--note T] "seen, nothing to do" on a task/item (id or PREFIX-N): one comment starting
                       with ACK_MARK. The bridge's todo wake-up counts it as the receipt, and it wakes
                       nobody (fleet/bridge/lib/todo-relevance.mjs skips it).

Reading never moves the cursor (feed.py), so an event is never lost to a crash.

`changes` shows only others' writes (`own_skipped` counts mine, `--all` shows them;
`last_seq` still covers them, so the ack steps over), says `acked` and `ack_with`;
`changes --ack` answers JSON. `project list`: the backlog projects (11-08 terep).
`ball` leaves out my own draft items (unissued work is not a ball); `ball --drafts`
shows them too (or: `item list --stage draft --pm <me>`).
"""
from __future__ import annotations

import argparse

from . import cli_ball, cli_decide, cli_task, exits, feed, work

ACK_MARK = "[ack]"
CLI = "python3 -m anytime_todo.cli"
CHANGES_HELP = ("Reading never moves the cursor: the same events come back until you ack. WHEN: after you "
                "handled (answered, did, or decided to skip) every event shown. HOW: run the `ack_command` "
                f"of the output, i.e. `{CLI} changes --ack <last_seq>`. `{CLI} ack <id|KEY>` is something "
                "else: the receipt for one task's wake-up when there is nothing to do.")


def add(sub) -> None:
    sub.add_parser("project", help="backlog projects").add_subparsers(dest="verb", required=True) \
        .add_parser("list", help="every project (GET /projects)")
    sub.add_parser("me", help="my principal")
    b = sub.add_parser("ball", help="everything whose ball is mine, overdue first (`overdue`; not my drafts: "
                       "--drafts); --brief: the attention view (why each row needs me)")
    b.add_argument("--drafts", action="store_true", help="also my draft items (unissued)")
    b.add_argument("--brief", action="store_true", help="the attention view, contract mentat.attention/1")
    b.add_argument("--due-before", type=exits.day, metavar="YYYY-MM-DD", help="only rows owed on or before it")
    b.add_argument("--changed", nargs="?", const="acked", type=_since, metavar="SEQ|acked",
                   help="only rows others touched after SEQ (default: my feed cursor); needs a 0.8.3 Admin")
    ch = sub.add_parser("changes", help="events for me after the cursor; ack with `changes --ack <last_seq>`",
                        description=CHANGES_HELP)
    ch.add_argument("--all", action="store_true", help="include my own writes")
    ch.add_argument("--ack", type=int, metavar="SEQ", help="handled up to SEQ: move the cursor")
    ak = sub.add_parser("ack", help="seen, nothing to do: the receipt for a todo wake-up")
    ak.add_argument("ref", nargs="?", help="task id or backlog key (PREFIX-N); or --batch")
    ak.add_argument("--note", help="why there is nothing to do (optional)")
    cli_decide.add_ack(ak)   # --batch SEQ,… (a batch's event_seqs), --json


def run(a: argparse.Namespace) -> int:
    if a.cmd == "changes" and a.ack is not None:
        _, s = work.client()
        feed.ack(s.api, s.handle, a.ack)
        return work.show({"handle": s.handle, "acked": a.ack})
    if a.cmd == "ack" and (a.batch is None) == (a.ref is None):
        raise work.UsageError("ack takes exactly one of REF or --batch SEQ,…")
    if a.cmd == "ack" and a.batch is not None:     # the client too under guard (exit 3 + --json)
        return exits.guard(a, lambda: cli_decide.ack_batch(*work.client(), a))
    c, s = work.client()
    if a.cmd == "ack":
        ref = a.ref.removeprefix("task:")                    # a [Todo | task:<id> | …] line works too
        tid = work.resolve(c, ref.upper() if work.KEY.match(ref) else ref)
        note = work.text(a.note, "note")
        return cli_task.comment(c, tid, f"{ACK_MARK} láttam, nincs teendő" + (f": {note}" if note else ""), None)
    if a.cmd == "me":
        return work.show(c.get_json("/me"))
    if a.cmd == "ball":
        return cli_ball.ball(c, s, a)
    if a.cmd == "project":
        return work.show(c.get_json("/projects"))
    out = cli_ball.changes(c, s.handle, include_own=a.all)
    if isinstance(out, dict):
        out["ack_command"] = f"{CLI} {out['ack_with']}" if out.get("ack_with") else None
        out["ack_when"] = CHANGES_HELP
    return work.show(out)



def _since(text: str) -> str | int:
    if text == "acked":
        return text
    if not text.isdigit():
        raise argparse.ArgumentTypeError(f"--changed takes a seq (0 or more) or `acked`, not {text!r}")
    return int(text)
