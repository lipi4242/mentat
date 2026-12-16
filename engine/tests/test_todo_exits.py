#!/usr/bin/env python3
"""The todo CLI's exit contract in one place (exits.py): the code table (408/425/429 are "retry
later" = 3, like 401 and 5xx), `list` exits 3 when the API is down or the pack is unconfigured,
every leaf sub-parser shows the exit codes and takes --json, every `case` verb has a help string,
the duty verbs (start/done/note) answer JSON on --json, and the duplicate helpers are gone.

Compatible with both pytest and direct execution (stdlib unittest).
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

try:
    import pytest  # noqa: F401
except Exception:  # pragma: no cover
    pytest = None

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from _work_fixture import WorkCase, item  # noqa: E402

from anytime_todo import cli, cli_me, exits, feed, form, work  # noqa: E402
from anytime_todo.api import TodoApiError  # noqa: E402
from anytime_todo.settings import TodoConfigError  # noqa: E402

CODES = [(None, 3), (400, 1), (401, 3), (403, 1), (404, 1), (408, 3), (409, 1), (422, 1),
         (425, 3), (429, 3), (500, 3), (502, 3), (503, 3)]


def leaves(p: argparse.ArgumentParser, path=()):
    subs = [a for a in p._actions if isinstance(a, argparse._SubParsersAction)]
    if not subs:
        yield path, p
    for s in subs:
        for name, q in s.choices.items():
            yield from leaves(q, path + (name,))


class TestCodeTable(unittest.TestCase):
    def test_http_statuses(self):
        for status, want in CODES:
            with self.subTest(status=status):
                self.assertEqual(exits.code(TodoApiError("x", status)), want)

    def test_local_errors(self):
        for e, want in ((work.UsageError("x"), 2), (TodoConfigError("x"), 3),
                        (feed.CursorError("x"), 1), (form.FormError("x"), 1)):
            with self.subTest(e=type(e).__name__):
                self.assertEqual(exits.code(e), want)


class TestParsers(unittest.TestCase):
    def test_every_leaf_shows_the_exit_codes_and_takes_json(self):
        found = list(leaves(cli.parser()))
        self.assertGreater(len(found), 30)
        for path, p in found:
            with self.subTest(verb=" ".join(path)):
                self.assertIn(exits.EXIT_HELP, p.description or "")
                self.assertTrue(any("--json" in a.option_strings for a in p._actions))

    def test_one_json_help_string(self):
        helps = {a.help for _, p in leaves(cli.parser()) for a in p._actions if "--json" in a.option_strings}
        self.assertEqual(helps, {exits.JSON_HELP})

    def test_every_case_verb_has_a_help_string(self):
        sub = next(a for a in cli.parser()._actions if isinstance(a, argparse._SubParsersAction))
        case = next(a for a in sub.choices["case"]._actions if isinstance(a, argparse._SubParsersAction))
        helps = {c.dest: c.help for c in case._choices_actions}
        self.assertEqual(set(helps), {"new", "update", "review", "confirm", "review-due"})
        for verb, text in helps.items():
            with self.subTest(verb=verb):
                self.assertTrue(text)

    def test_the_duplicates_are_gone(self):
        for mod, name in ((cli, "_day"), (cli, "_client"), (cli_me, "_day"), (cli_me, "KEY")):
            with self.subTest(name=f"{mod.__name__}.{name}"):
                self.assertFalse(hasattr(mod, name))

    def test_the_exit_helpers_come_from_exits_not_through_cli_decide(self):
        from anytime_todo import cli_decide
        self.assertFalse(hasattr(cli_decide, "code"))               # the re-export is gone
        src = Path(cli_decide.__file__).parent
        for name in ("cli_item.py", "cli_item_more.py", "cli_ref.py", "cli_task.py", "cli_me.py"):
            with self.subTest(name=name):
                self.assertNotRegex((src / name).read_text(encoding="utf-8"),
                                    r"cli_decide\.(EXIT_HELP|add_json|code|day|guard)\b")


def run(*argv) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = cli.main(list(argv))
    return rc, out.getvalue(), err.getvalue()


class TestList(unittest.TestCase):
    def test_list_exits_through_the_contract(self):
        for doc, want in (({"configured": False}, 3), ({"configured": True, "status": "error", "error": "down"}, 3),
                          ({"configured": True, "status": "ok", "due": []}, 0)):
            duty = cli.cli_duty           # the module objects this test's `cli` runs (others reload them)
            with self.subTest(doc=doc), mock.patch.object(duty.due, "compute", return_value=doc), \
                    mock.patch.object(duty.State, "load", return_value=None):
                rc, out, _ = run("list")
                self.assertEqual((rc, json.loads(out)), (want, doc))


class TestJsonOnEveryVerb(WorkCase):
    def test_duty_verbs_answer_json(self):
        self.srv.tasks["T1"] = {"id": "T1", "title": "Napi", "status": "open", "rev": 1, "due_date": "2026-11-01"}
        rc, out, _ = run("start", "T1", "--due", "2026-11-01", "--json")
        self.assertEqual((rc, json.loads(out)), (0, {"started": "T1", "due": "2026-11-01"}))
        rc, out, _ = run("note", "T1", "--due", "2026-11-01", "--text", "holnap", "--json")
        self.assertEqual((rc, json.loads(out)["noted"]), (0, "T1"))

    def test_an_error_outside_guard_is_json_too(self):
        rc, out, _ = run("case", "review", "NOPE", "--note", "n", "--json")
        self.assertEqual((rc, json.loads(out)["exit"]), (1, 1))

    def test_ack_resolves_a_key_like_every_other_verb(self):
        self.srv.items["I1"] = item()
        self.srv.tasks["I1"] = {"id": "I1", "kind": "item", "status": "open", "rev": 1}
        w = cli.cli_me.work
        with mock.patch.object(w, "resolve", wraps=w.resolve) as res:
            rc, out, err = run("ack", "WEB-7")
        self.assertEqual(rc, 0, out + err)
        res.assert_called_once()


if __name__ == "__main__":
    unittest.main()
