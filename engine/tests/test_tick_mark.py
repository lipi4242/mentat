#!/usr/bin/env python3
"""tick --mark: the receipt first, then a check of the name.

The hazard ("marked done" for a typo): the attention gate and the daily
message key on the exact name, so `--mark todo-labda` used to print
"marked done", exit 0, and leave the real concern due forever. Now an unknown
name is still recorded (the work happened), but it gets a stderr line with
suggestions, no "marked done", and exit 1.

Compatible with both pytest and direct execution (stdlib unittest).
"""
from __future__ import annotations

import contextlib
import io
import sys
import unittest
from pathlib import Path

try:
    import pytest  # noqa: F401
except Exception:  # pragma: no cover
    pytest = None

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from _engine_isolation import IsolatedTestCase  # noqa: E402
from anytime_engine import receipts, tick  # noqa: E402
from anytime_engine.registry import Concern, clear, register  # noqa: E402


def _concern(name):
    return Concern(name=name, description="x", triggers=["hourly"],
                   should_run=lambda s: True, action=name, staleness_minutes=60)


class _MarkCase(IsolatedTestCase):
    def setUp(self):
        super().setUp()
        clear()
        register(_concern("todo_labda"))

    def tearDown(self):
        clear()
        super().tearDown()

    def run_mark(self, *names):
        out, err = io.StringIO(), io.StringIO()
        argv = [x for n in names for x in ("--mark", n)]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = tick.main(argv)
        return rc, out.getvalue(), err.getvalue()


class TestKnownNames(_MarkCase):
    def test_a_registered_concern_is_marked_done(self):
        rc, out, err = self.run_mark("todo_labda")
        self.assertEqual((rc, out.strip(), err), (0, "marked done: todo_labda", ""))

    def test_mark_shaped_names_need_no_registration(self):
        names = ("delivered:todo:T1:2026-11-10:due", "delivered:todo-outage:2026-11-10",
                 "review-window:morning")
        rc, out, err = self.run_mark(*names)
        self.assertEqual((rc, err), (0, ""))
        self.assertIn("marked done", out)


class TestUnknownNames(_MarkCase):
    def test_a_typo_is_recorded_but_fails_with_a_suggestion(self):
        rc, out, err = self.run_mark("todo-labda")
        self.assertEqual(rc, 1)
        self.assertNotIn("marked done", out)
        self.assertIn("todo-labda", err)
        self.assertIn("todo_labda", err)                     # the difflib suggestion
        self.assertIn("todo-labda", receipts.latest())       # receipt-first: still written

    def test_a_mixed_call_marks_the_known_and_fails_for_the_rest(self):
        rc, out, err = self.run_mark("todo_labda", "labda")
        self.assertEqual(rc, 1)
        self.assertEqual(out.strip(), "marked done: todo_labda")
        self.assertIn("labda", err)

    def test_no_concern_packs_means_every_concern_name_is_unknown(self):
        clear()
        rc, out, err = self.run_mark("nosuch_concern")
        self.assertEqual(rc, 1)
        self.assertNotIn("marked done", out)
        self.assertIn("nosuch_concern", err)

    def test_unavailable_state_still_reports_the_unknown_name(self):
        from anytime_engine import config
        config.state_path().parent.mkdir(parents=True, exist_ok=True)
        config.state_path().write_text('{"schema_version": 99}')
        rc, _, err = self.run_mark("todo-labda")
        self.assertEqual(rc, 1)
        self.assertIn("receipts recorded", err)
        self.assertIn("todo_labda", err)
        self.assertIn("todo-labda", receipts.latest())


if __name__ == "__main__":
    unittest.main()
