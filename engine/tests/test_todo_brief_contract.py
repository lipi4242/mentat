#!/usr/bin/env python3
"""Pins the `mentat.attention/1` contract of `ball --brief [--json]` (design §2.9e).

Forked reducers parse this output every tick. Keys may be ADDED; renaming or removing
one means `mentat.attention/2`. This test fails on either, from the real CLI output.

Compatible with both pytest and direct execution (stdlib unittest).
"""
from __future__ import annotations

import json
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

NOW = datetime(2026, 11, 9, 9, 0, tzinfo=timezone.utc)
TOP = {"schema", "handle", "generated_at", "plan", "more", "rows", "batches"}
ROW_ALWAYS = {"reason", "task_id", "ref", "kind", "title", "due", "next_due", "overdue_days",
              "last_actor_handle"}
ROW_OPTIONAL = {"list", "stage", "snoozed_until"}
BATCH = {"actor_handle", "kind", "count", "task_ids", "first_seq", "last_seq", "event_seqs"}
REASONS = {"changed", "issued", "review", "woke", "overdue", "stale", "stale_draft", "review_due",
           "container_done"}


class TestContract(Case083):
    def setUp(self):
        super().setUp()
        self.srv.tasks.update(
            A=row("A", list="Otthon", planned_date="2026-12-01", due_date="2026-11-01",
                  next_due="2026-11-01", overdue_days=8),
            **{f"B{n}": row(f"B{n}", last_seq=n, last_actor_handle="alice") for n in (1, 2, 3)})
        self.srv.items["I1"] = {"id": "I1", "key": "WEB-1", "stage": "issued", "dev_id": "P-ROCKY",
                                "owner_id": "P-ALICE", "title": "kiadva"}
        self.srv.tasks["I1"] = row("I1", kind="item")
        self.srv.events = [ev(n, f"B{n}", status="done") for n in (1, 2, 3)]

    def doc(self, *extra) -> dict:
        with mock.patch("anytime_engine.clock._utcnow", return_value=NOW):
            rc, out = self.cli("ball", "--brief", *extra)
        self.assertEqual(rc, 0, out)
        return json.loads(out)

    def test_top_level_keys_and_schema(self):
        d = self.doc("--json")
        self.assertEqual(set(d), TOP)
        self.assertEqual(d["schema"], "mentat.attention/1")
        self.assertEqual((d["handle"], d["generated_at"]), ("rocky", "2026-11-09T09:00:00Z"))
        self.assertIsInstance(d["plan"], bool)
        self.assertIsInstance(d["more"], int)

    def test_row_keys(self):
        for r in self.doc()["rows"]:
            self.assertLessEqual(ROW_ALWAYS, set(r), r)
            self.assertLessEqual(set(r) - ROW_ALWAYS, ROW_OPTIONAL | {"missed_since", "pm", "dev"}, r)
            self.assertLessEqual(set(r["reason"]), REASONS)
        rows = {r["task_id"]: r for r in self.doc()["rows"]}
        self.assertLessEqual(ROW_OPTIONAL - {"stage"}, set(rows["A"]))
        self.assertEqual((rows["I1"]["ref"], rows["I1"]["stage"]), ("WEB-1", "issued"))

    def test_batch_keys(self):
        (b,) = self.doc()["batches"]
        self.assertEqual(set(b), BATCH)

    def test_the_module_declares_the_same_contract(self):
        brief = self.mod("brief")
        self.assertEqual(brief.SCHEMA, "mentat.attention/1")
        self.assertEqual(set(brief.TOP_KEYS), TOP)
        self.assertEqual(set(brief.ROW_KEYS), ROW_ALWAYS)
        self.assertLessEqual(ROW_OPTIONAL, set(brief.ROW_OPTIONAL))
        self.assertEqual(set(brief.BATCH_KEYS), BATCH)
        self.assertEqual(set(brief.REASONS), REASONS)


if __name__ == "__main__":
    unittest.main()
