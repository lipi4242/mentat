#!/usr/bin/env python3
"""A5 — attention in the tick (`todo_labda` on a 0.8.3 Admin): which rows plan, the cap and
`more`, bulk, snooze/woke, containers, trust screening, and the old-Admin fallback (0.8.2's
result exactly). The gates over time are in test_todo_attention_gate.py.

Compatible with both pytest and direct execution (stdlib unittest).
"""
from __future__ import annotations

import os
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

from _todo_fake083 import ME, Case083, ev, row  # noqa: E402
from anytime_engine.prompts import get_prompt  # noqa: E402
from anytime_engine.reducer import reduce  # noqa: E402
from anytime_engine.state import State  # noqa: E402

OLD_KEYS = {"configured", "status", "handle", "pending", "issued", "untrusted", "review_due"}


class AttCase(Case083):
    def setUp(self):
        super().setUp()
        os.environ["ANYTIME_TZ"] = "Europe/Budapest"
        self.state = State()

    def tick(self, day: int = 10, hh: int = 7, state: State | None = None, done: bool = True):
        """One reduce; when todo_labda is planned and `done`, the executor marks it (success)."""
        st, now = state or self.state, datetime(2026, 11, day, hh, 0)
        acts = reduce("hourly", st, now=now)["actions"]
        ctx = next((a["context"]["todo.labda"] for a in acts if a["concern"] == "todo_labda"), None)
        if ctx is not None and done:
            with st.at(now):
                st.mark_run("todo_labda", durable=False)
        return ctx

    def why(self, ctx) -> dict[str, list[str]]:
        return {r["task_id"]: r["reason"] for r in ctx["attention"]["rows"]}

    def over(self, *ids: str, due: str = "2026-11-05", **kw) -> None:
        for i in ids:
            self.srv.tasks[i] = row(i, due_date=due, **kw)

    def env(self, **kw: str) -> None:
        for k, v in kw.items():
            os.environ[k] = v
            self.addCleanup(os.environ.pop, k, None)


class TestReasons(AttCase):
    def test_an_overdue_row_plans_the_daily_tick(self):
        self.over("A")
        self.assertEqual(self.why(self.tick()), {"A": ["overdue"]})

    def test_a_review_item_plans_at_once(self):
        self.srv.tasks["I1"] = row("I1", kind="item")
        self.srv.items["I1"] = {"id": "I1", "key": "WEB-7", "stage": "review", "owner_id": ME}
        ctx = self.tick(hh=15)
        self.assertEqual(self.why(ctx), {"I1": ["review"]})
        self.assertEqual(ctx["attention"]["rows"][0]["ref"], "WEB-7")

    def test_a_snoozed_row_is_not_listed_but_an_event_on_it_is(self):
        self.over("A", planned_date="2026-11-20")
        self.assertIsNone(self.tick())
        self.srv.events = [ev(5, "A")]
        ctx = self.tick(hh=8)
        self.assertEqual(self.why(ctx), {"A": ["changed"]})
        self.assertEqual(ctx["attention"]["rows"][0]["last_actor_handle"], "alice")

    def test_woke_once_then_simply_unsnoozed(self):
        self.srv.tasks["A"] = row("A", planned_date="2026-11-10")
        self.assertEqual(self.why(self.tick(hh=15)), {"A": ["woke"]})
        self.assertIsNone(self.tick(hh=16))

    def test_bulk_events_give_one_bulk_row(self):
        for t in "ABC":
            self.srv.tasks[t] = row(t)
        self.srv.events = [ev(s, t, status="done") for s, t in ((3, "A"), (4, "B"), (5, "C"))]
        a = self.tick(hh=15)["attention"]
        self.assertEqual((a["rows"], len(a["bulk"]), a["bulk"][0]["count"]), ([], 1, 3))

    def test_the_feed_cursor_never_moves(self):
        self.over("A")
        self.srv.events = [ev(9, "A")]
        self.tick()
        self.assertEqual(self.mod("feed").acked(os.environ["TODO_API"], "rocky"), 0)


class TestCap(AttCase):
    def test_five_decisions_oldest_first_then_the_rest_on_the_next_tick(self):
        for n in range(7):
            self.over(f"T{n}", due=f"2026-11-0{n + 1}")
        a = self.tick()["attention"]
        self.assertEqual(([r["task_id"] for r in a["rows"]], a["more"]),
                         (["T0", "T1", "T2", "T3", "T4"], 2))
        a = self.tick(hh=8)["attention"]
        self.assertEqual(([r["task_id"] for r in a["rows"]], a["more"]), (["T5", "T6"], 0))
        self.assertIsNone(self.tick(hh=9))

    def test_the_cap_comes_from_the_env(self):
        self.env(ANYTIME_TODO_DECIDE_CAP="1")
        self.over("A", "B")
        self.assertEqual(self.tick()["attention"]["more"], 1)


class TestTrustAndPrompt(AttCase):
    def test_a_strangers_title_is_withheld(self):
        self.env(ANYTIME_TODO_TRUSTED="alice")
        self.over("A", created_by="p_mallory")
        self.over("B", created_by="p_alice")
        rows = {r["task_id"]: r for r in self.tick()["attention"]["rows"]}
        self.assertEqual((rows["A"]["title"], rows["A"]["withheld"]), (None, True))
        self.assertEqual(rows["B"]["title"], "Feladat B")
        self.assertNotIn("Feladat A", get_prompt("todo_labda", {"todo.labda": self.tick(day=11)}))

    def test_the_prompt_gives_the_exits_and_the_order(self):
        self.over("A")
        p = get_prompt("todo_labda", {"todo.labda": self.tick()})
        for part in ("changes →\nball → work → ack", "task snooze <ref> --until", "item handback"):
            self.assertIn(part, p)


class TestOldAdmin(AttCase):
    def test_the_result_is_0_8_2s_exactly(self):
        self.old_server()
        self.over("A")
        self.assertIsNone(self.tick())
        self.srv.events = [ev(4, "A")]
        ctx = self.tick(hh=8)
        self.assertEqual(set(ctx), OLD_KEYS)
        self.assertNotIn("task snooze", get_prompt("todo_labda", {"todo.labda": ctx}))


if __name__ == "__main__":
    unittest.main()
