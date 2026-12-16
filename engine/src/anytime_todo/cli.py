"""The agent's side of the todo store — run from the agent repo root.

    python3 -m anytime_todo.cli list                          # what is owed now (JSON, read only)
    python3 -m anytime_todo.cli start <id> --due D            # before the work
    python3 -m anytime_todo.cli done  <id> --due D [--rev N]  # ONLY after the work happened
    python3 -m anytime_todo.cli note  <id> --due D --text T   # cannot do it: comment, keep open
    python3 -m anytime_todo.cli ack <id|KEY> [--note T]       # todo wake-up: seen, nothing to do

The recurring duty (list/start/done/note): cli_duty.py. The work store (todos, cases, backlog
items): `me | ball | changes [--ack SEQ]` (cli_me.py), `task …` (cli_task.py), `case …`
(cli_case.py), `item …` (cli_item.py), `import-linear EXPORT --map MAP [--dry-run]`
(cli_import.py -> linear_import.py).

Exit codes (every verb, exits.py): 0 ok · 1 not found / not visible / refused · 2 usage ·
3 infrastructure (network, unconfigured, auth, 408/425/429, 5xx, Admin too old): retry. For
`done`, 3 means the work is recorded but the completion did not land (complete_pending: run
`done` again, never the work). Every verb's --help shows them, and every verb takes --json.
"""
from __future__ import annotations

import argparse
import sys

from . import cli_case, cli_duty, cli_import, cli_item, cli_me, cli_task, exits

NOUNS = {"task": cli_task.run, "case": cli_case.run, "item": cli_item.run,
         "me": cli_me.run, "ball": cli_me.run, "changes": cli_me.run, "ack": cli_me.run}
NOUNS["project"] = cli_me.run   # külön sor: a NOUNS-sort más PR-ek is bővítik
HELP = """The recurring-duty verbs (list, start, done, note) take the occurrence's --due
date and come from the todo_esedekes concern. To complete a plain todo or a case:
`task done ID`; a backlog item ends with `item accept` or `item drop`.
The work-store commands print JSON; `list` too. start, done and note print one line,
or JSON with --json. `<noun> --help` lists the verbs (e.g. `item --help`)."""


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python3 -m anytime_todo.cli", epilog=HELP,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    cli_duty.add(sub)
    for mod in (cli_me, cli_task, cli_case, cli_item):
        mod.add(sub)
    exits.wire(p)                 # every verb: the exit codes in --help, and --json
    return p


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == [cli_import.NAME]:
        return cli_import.run(argv[1:])
    a = parser().parse_args(argv)
    return exits.guard(a, lambda: (NOUNS[a.cmd] if a.cmd in NOUNS else cli_duty.run)(a))


if __name__ == "__main__":
    raise SystemExit(main())
