#!/usr/bin/env python3
"""A5 — the attention gates over time: daily from daily_at once per local day, a durable
checkpoint (restart, one catch-up), quiet hours that consume nothing, the weekly drafts, the
run counter, and delivery recorded only once the row went into the plan.

Compatible with both pytest and direct execution (stdlib unittest).
"""
from __future__ import annotations

import sys
import unittest
from datetime import datetime
from pathlib import Path

try:
    import pytest  # noqa: F401
except Exception:  # pragma: no cover
    pytest = None

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from _todo_fake083 import ME, ev, row  # noqa: E402
from anytime_engine.state import State  # noqa: E402
from test_todo_attention import AttCase  # noqa: E402

GATE, RUNS = "anytime_todo.attention_gate", "anytime_todo.attention_runs"


class TestDaily(AttCase):
    def test_not_before_daily_at_then_once_per_day(self):
        self.over("A")
        self.assertIsNone(self.tick(hh=6))
        self.assertIsNotNone(self.tick(hh=7))
        self.assertIsNone(self.tick(hh=8))
        self.assertIsNotNone(self.tick(day=11, hh=9))

    def test_daily_at_is_configurable(self):
        self.env(ANYTIME_TODO_DAILY_AT="10:00")
        self.over("A")
        self.assertIsNone(self.tick(hh=9))
        self.assertIsNotNone(self.tick(hh=10))

    def test_a_restart_the_same_day_does_not_replan(self):
        self.over("A")
        self.assertIsNotNone(self.tick())
        self.state.save()
        again = State.load()
        self.assertIsNone(self.tick(hh=9, state=again))
        self.assertEqual(again.cache[GATE]["daily"]["key"], "rocky|Europe/Budapest|2026-11-10")

    def test_after_downtime_one_catch_up_not_one_per_missed_day(self):
        self.over("A")
        self.state.set_cache(GATE, {"daily": {"key": "rocky|Europe/Budapest|2026-11-06",
                                              "shown": [], "complete": True}})
        self.assertIsNotNone(self.tick(hh=5))                  # the latest missed day, once
        self.assertIsNone(self.tick(hh=6))
        self.assertIsNotNone(self.tick(hh=7))                  # then today, as usual

    def test_the_tz_is_part_of_the_key(self):
        self.env(ANYTIME_TODO_ATTENTION_TZ="America/New_York")
        self.over("A")
        self.assertIsNone(self.tick(hh=7))                     # 01:00 in New York
        self.assertIsNotNone(self.tick(hh=13))
        self.assertIsNone(self.tick(hh=14))                    # the marked delivery is applied
        self.assertEqual(self.state.cache[GATE]["daily"]["key"], "rocky|America/New_York|2026-11-10")


class TestQuiet(AttCase):
    def setUp(self):
        super().setUp()
        self.env(ANYTIME_TODO_QUIET="06:00-08:00")

    def test_daily_inside_quiet_waits_and_is_not_consumed(self):
        self.over("A")
        self.assertIsNone(self.tick(hh=7))
        self.assertNotIn("daily", self.state.cache.get(GATE) or {})
        self.assertEqual(self.why(self.tick(hh=8)), {"A": ["overdue"]})

    def test_only_review_plans_in_quiet(self):
        self.srv.events = [ev(4, "A")]
        self.srv.tasks["A"] = row("A")
        self.assertIsNone(self.tick(hh=7))
        self.srv.tasks["I1"] = row("I1", kind="item")
        self.srv.items["I1"] = {"id": "I1", "key": "WEB-7", "stage": "review", "owner_id": ME}
        ctx = self.tick(hh=6)
        self.assertEqual((self.why(ctx), ctx["attention"]["bulk"]), ({"I1": ["review"]}, []))


class TestWeeklyAndRuns(AttCase):
    def test_stale_drafts_once_a_week(self):
        self.srv.items["D1"] = {"id": "D1", "key": "WEB-9", "stage": "draft", "owner_id": ME,
                                "updated_at": "2026-10-01T09:00:00Z"}
        self.assertEqual(self.why(self.tick()), {"D1": ["stale_draft"]})
        self.assertIsNone(self.tick(day=11))
        self.assertEqual(self.why(self.tick(day=16)), {"D1": ["stale_draft"]})
        self.assertEqual(len([p for p in self.gets("stage=draft") if "pm=rocky" in p]), 2)

    def test_runs_are_counted_per_local_day(self):
        self.over("A")
        self.srv.events = [ev(4, "A")]
        self.tick(hh=7)
        self.tick(hh=8)
        self.tick(hh=9)                                        # a run counts once it was marked
        self.assertEqual(self.state.cache[RUNS], {"2026-11-10": 2})

    def test_delivery_is_recorded_only_after_the_executor_marked_it(self):
        self.over("A")
        with self.state.at(datetime(2026, 11, 10, 7, 0)):
            self.assertTrue(self.mod("labda").should_run(self.state))
            self.mod("labda").provide(self.state)
            self.assertNotIn(GATE, self.state.cache)           # in the plan, not yet done
            self.state.mark_run("todo_labda", durable=False)
        self.assertIsNone(self.tick(hh=8))
        self.assertEqual(self.state.cache[GATE]["daily"]["shown"], ["A"])

    def test_a_dry_run_consumes_nothing(self):
        self.over("A")
        self.assertIsNotNone(self.tick())
        self.assertIsNotNone(self.tick(state=State.load()))   # nothing saved: plans again


if __name__ == "__main__":
    unittest.main()
