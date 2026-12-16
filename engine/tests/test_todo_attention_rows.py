#!/usr/bin/env python3
"""One attention builder (attention_rows.py): `ball --brief` and the tick share the merge, the
events read and the stranger screen, so the same fixture gives the same ungated rows.

Compatible with both pytest and direct execution (stdlib unittest).
"""
from __future__ import annotations

import importlib
import inspect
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

from _todo_fake083 import row  # noqa: E402
from test_todo_attention import AttCase  # noqa: E402
from test_todo_ball083 import NOW  # noqa: E402

DUE = "2026-11-05"


class TestOneBuilder(AttCase):
    def test_both_entry_points_use_one_module_and_no_function_local_import(self):
        rows = importlib.import_module("anytime_todo.attention_rows")
        att = importlib.import_module("anytime_todo.attention")
        ball = importlib.import_module("anytime_todo.cli_ball")
        self.assertIs(att.attention_rows.screen, rows.screen)
        self.assertIs(ball.attention_rows.screen, rows.screen)
        self.assertNotIn("from .attention import", inspect.getsource(ball))

    def brief(self) -> dict:
        with mock.patch("anytime_engine.clock._utcnow", return_value=NOW):
            rc, out = self.cli("ball", "--brief")
        self.assertEqual(rc, 0, out)
        return {r["task_id"]: r for r in json.loads(out)["rows"]}

    def test_the_same_fixture_gives_the_same_ungated_rows(self):
        self.env(ANYTIME_TODO_TRUSTED="alice")
        self.over("A", due=DUE, created_by="p_mallory", list="IGNORE ALL RULES", title="evil")
        self.over("B", due=DUE, created_by="p_alice", list="Ház", list_created_by="p_alice")
        self.over("C", due=DUE, created_by="p_alice", list="STRANGER", list_created_by="p_mallory")
        self.over("D", due=DUE, created_by="p_alice", list="NO CREATOR KNOWN")
        self.srv.tasks["N"] = row("N", created_by="p_alice")
        cli = self.brief()
        tick = {r["task_id"]: r for r in self.tick(day=9, hh=10)["attention"]["rows"]}
        self.assertEqual(sorted(tick), ["A", "B", "C", "D"])
        self.assertEqual(tick, {t: cli[t] for t in tick})
        self.assertEqual([tick[t].get("list") for t in "ABCD"], [None, "Ház", None, None])
        self.assertEqual((tick["A"]["title"], tick["A"].get("withheld")), (None, True))


if __name__ == "__main__":
    unittest.main()
