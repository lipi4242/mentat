#!/usr/bin/env python3
"""0.8.3 `ball`: archived rows gone, `overdue` from `next_due`, `--brief` (the attention view,
design §2.4/§2.5), `--changed [SEQ|acked]` behind the feature header (fails closed).

Compatible with both pytest and direct execution (stdlib unittest).
"""
from __future__ import annotations

import json
import os
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

try:
    import pytest  # noqa: F401
except Exception:  # pragma: no cover
    pytest = None

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from _todo_fake083 import Case083, ev, row  # noqa: E402

NOW = datetime(2026, 11, 9, 9, 0, tzinfo=timezone.utc)   # 10:00 Budapest
OLD = "2026-10-01T09:00:00.000Z"                          # > 14 days before NOW


class Ball(Case083):
    def run_cli(self, *argv):
        with mock.patch("anytime_engine.clock._utcnow", return_value=NOW):
            return self.cli(*argv)

    def ok(self, *argv):
        rc, out = self.run_cli(*argv)
        self.assertEqual(rc, 0, out)
        return json.loads(out)

    def brief(self, *extra) -> dict:
        return self.ok("ball", "--brief", *extra)

    def by_id(self, doc: dict) -> dict:
        return {r["task_id"]: r for r in doc["rows"]}


class TestPlainBall(Ball):
    def test_sends_archived_0_and_drops_archived_rows_even_from_an_old_server(self):
        self.srv.tasks.update(A=row("A"), Z=row("Z", archived=1))
        self.old_server()
        self.assertEqual([r["id"] for r in self.ok("ball")], ["A"])
        self.assertIn("archived=0", self.gets("/tasks?")[0])

    def test_overdue_counts_from_outstanding_due_for_every_repeat_kind(self):
        self.srv.tasks.update(   # final.md §7: a past daily routine IS overdue; next_due is display only
            R=row("R", due_date="2025-03-01", outstanding_due="2025-03-01", repeat_rule="daily",
                  next_due="2026-11-09", overdue_days=618),
            F=row("F", due_date="2026-11-12", outstanding_due="2026-11-12", next_due="2026-11-12"))
        got = {r["id"]: r["overdue"] for r in self.ok("ball")}
        self.assertEqual(got, {"R": True, "F": False})

    def test_due_before_filters_the_list_client_side(self):
        self.srv.tasks.update(A=row("A", due_date="2026-11-05"), B=row("B", due_date="2026-11-20"), N=row("N"))
        self.assertEqual([r["id"] for r in self.ok("ball", "--due-before", "2026-11-10")], ["A"])
        self.assertEqual([r["task_id"] for r in self.brief("--due-before", "2026-11-20")["rows"]], ["A", "B"])
        self.assertFalse(any("due_before" in p for p in self.gets()))
        self.assertEqual(self.run_cli("ball", "--due-before", "nov")[0], 2)

    def test_old_server_keeps_the_due_date_rule(self):
        self.old_server()
        self.srv.tasks["R"] = row("R", due_date="2025-03-01", repeat_rule="daily")
        self.assertTrue(self.ok("ball")[0]["overdue"])


class TestBriefShape(Ball):
    def setUp(self):
        super().setUp()
        self.srv.tasks.update(
            PLAIN=row("PLAIN", updated_at="2026-11-08T09:00:00.000Z"),
            LATE=row("LATE", due_date="2026-11-02", next_due="2026-11-02", overdue_days=7, list="Otthon"),
            LATER=row("LATER", due_date="2026-10-20", next_due="2026-10-20", overdue_days=20),
            CH=row("CH", last_seq=12, last_actor_handle="alice"))
        self.srv.events = [ev(12, "CH")]

    def test_rows_have_reason_ref_and_no_nulls_or_server_noise(self):
        rows = self.by_id(self.brief())
        late = rows["LATE"]
        self.assertEqual(late, {"reason": ["overdue"], "task_id": "LATE", "ref": "LATE", "kind": "todo",
                                "title": "Feladat LATE", "due": "2026-11-02", "next_due": "2026-11-02",
                                "overdue_days": 7, "last_actor_handle": None, "list": "Otthon"})
        self.assertNotIn("list", rows["PLAIN"])
        self.assertNotIn("position", rows["PLAIN"])

    def test_order_changed_first_then_overdue_by_days_then_the_rest(self):
        self.assertEqual([r["task_id"] for r in self.brief()["rows"]], ["CH", "LATER", "LATE", "PLAIN"])

    def test_json_flag_is_accepted_and_plan_follows_the_reasons(self):
        doc = self.brief("--json")
        self.assertTrue(doc["plan"])
        self.srv.events = []
        self.srv.tasks.pop("CH")
        self.assertFalse(self.brief()["plan"])    # overdue alone waits for the daily gate (A5)


class TestChanged(Ball):
    def test_changed_acked_uses_the_feed_cursor(self):
        self.srv.tasks.update(A=row("A"), B=row("B"))
        self.srv.events = [ev(3, "A"), ev(8, "B")]
        self.ok("changes")
        self.assertEqual(self.run_cli("changes", "--ack", "3")[0], 0)
        got = self.ok("ball", "--changed", "acked")
        self.assertEqual([r["id"] for r in got], ["B"])
        self.assertIn("changed_since=3", self.gets("/tasks?ball")[-1])

    def test_explicit_seq_and_brief_combine(self):
        self.srv.tasks.update(A=row("A"))
        self.srv.events = [ev(3, "A")]
        doc = self.ok("ball", "--changed", "0", "--brief")
        self.assertEqual([r["task_id"] for r in doc["rows"]], ["A"])

    def test_an_old_admin_fails_closed_with_the_message(self):
        self.old_server()
        self.srv.tasks.update(A=row("A"), B=row("B"))
        rc, out = self.run_cli("ball", "--changed", "acked")
        self.assertEqual(rc, 3)                              # exit contract: Admin too old = retry later
        self.assertIn("older than 0.8.3", out)
        self.assertIn("changed_since", out)
        self.assertFalse(any("changed_since" in p for p in self.gets()))   # never a wider answer

    def test_the_probe_is_cached_per_process(self):
        self.srv.tasks.update(A=row("A"))
        caps = self.mod("caps")
        c = self.mod("api").Client(os.environ["TODO_API"], "test-token-not-a-secret")
        caps.require(c, "changed_since")
        caps.require(c, "changed_since", "list")
        self.assertEqual(len(self.gets("root=1")), 1)


if __name__ == "__main__":
    unittest.main()
