"""Command line of fleet.pair."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import subprocess

from . import pair, pair_process, pair_protocol, pair_roles, pair_watch

COMMANDS = (
    "setup", "protocol", "mine", "join agent harness", "status", "watch", "state state", "ask to task key text",
    "review to task key text sha", "reply seq key text", "verdict seq sha outcome",
    "card tools context preference capacity quota", "cards", "suggest task role tools context paths", "inbox", "ack seq", "role name", "offers",
    "offer to key task revision role goal criteria paths", "accept id version",
    "decline id version reason", "counter id version reason", "revise id version criteria",
    "receipt seq", "recover task", "claim key task revision role paths",
    "checkpoint key task revision generation checkpoint sha note",
    "handover key task revision generation checkpoint successor",
    "budget key confirmation",
    "quota key task revision generation checkpoint",
    "resume key task revision generation checkpoint confirmation",
    "withdraw key task revision generation checkpoint",
    "take key task revision generation checkpoint",
    "reassign key task revision generation checkpoint successor",
    "check key task revision generation checkpoint",
    "release key task revision generation checkpoint")


REASSIGN = """Give a vanished session's task to SUCCESSOR. Only after the human owner's explicit
yes to this very takeover: an agent must not run it, or supply the approval, on its own.
Refused while the old session or its process may still live. Its worktree is reported, never changed."""


def arguments():
    parser = argparse.ArgumentParser(prog="fleet.pair", description=pair.__doc__)
    parser.add_argument("--group", help="name of the shared work")
    parser.add_argument("--me", default=os.environ.get("MENTAT_SESSION"))
    commands = parser.add_subparsers(dest="op", required=True)
    for spec in COMMANDS:
        name, *fields = spec.split()
        cmd = commands.add_parser(name, description=REASSIGN if name == "reassign" else None)
        cmd.set_defaults(fields=fields)
        if name == "status":
            cmd.add_argument("--json", action="store_true")
        if name == "watch":
            cmd.add_argument("--keep", action="store_true", help="do not end on new mail")
            cmd.add_argument("--after", type=int, default=0, metavar="SEQ",
                             help="mail up to this number was already announced")
        if name == "claim":
            cmd.add_argument("--title", help="short human name of the task, shown in Home")
        if name == "reassign":
            cmd.add_argument("--owner-approved-by", required=True, metavar="HUMAN",
                             help="the human owner who said yes to this takeover; an agent must "
                                  "never supply this on its own")
        if name in ("offer", "revise"):
            cmd.add_argument("--window", type=float, default=60, help="seconds the offer stays valid")
        for field in fields:
            cmd.add_argument(field, nargs="+") if field == "paths" else cmd.add_argument(field)
    return parser


def git(*args):
    return Path(subprocess.check_output(["git", "rev-parse", *args], encoding="utf-8").strip())


def main():
    parser = arguments()
    a = parser.parse_args()
    if not a.group and a.op not in ("setup", "protocol", "role", "mine"):
        parser.error("--group is required: the name of the shared work")
    try:
        if a.op == "protocol":
            print(pair_protocol.text(), end="")
            return
        if a.op == "role":
            print(json.dumps(pair_roles.resolve(git("--show-toplevel"), None if a.name == "-" else a.name)))
            return
        db = pair.connect(git("--path-format=absolute", "--git-common-dir"))
        if a.op == "setup":
            private = git("--path-format=absolute", "--git-common-dir") / "mentat-pair-v1"
            print(json.dumps(pair_protocol.setup(git("--show-toplevel"), private)))
            return
        process = pair_process.session(str(git("--show-toplevel")))
        if a.op == "mine":
            print(json.dumps(pair_process.mine(db, process)))
            return
        if a.op == "watch":
            print(json.dumps(pair_watch.watch(
                lambda: pair.run(db, a.group, a.me, "beat", process=process), a.keep, a.after)))
            return
        args = [getattr(a, f) for f in a.fields]
        if a.op in ("claim", "offer", "suggest"):
            args = args[:-1] + args[-1]
        if a.op == "reassign":
            args.append(a.owner_approved_by)
        print(json.dumps(pair.run(db, a.group, a.me, a.op, *args, title=getattr(a, "title", None),
                                  window=getattr(a, "window", 60), process=process)))
    except (ValueError, sqlite3.Error) as exc:
        parser.error(str(exc))
