#!/usr/bin/env python3
"""0.8.3 `ball --brief`: every attention reason (design §2.5, §2.9b) from the real CLI output.

Compatible with both pytest and direct execution (stdlib unittest).
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

try:
    import pytest  # noqa: F401
except Exception:  # pragma: no cover
    pytest = None

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from _todo_fake083 import ev, row  # noqa: E402
from test_todo_ball083 import NOW, OLD, Ball  # noqa: E402

FRESH = "2026-11-08T09:00:00.000Z"


class TestEveryReason(Ball):
    def test_items_issued_review_and_a_stale_draft(self):
        self.srv.items.update(
            I1={"id": "I1", "key": "WEB-1", "stage": "issued", "owner_id": "P-ALICE", "dev_id": "P-ROCKY",
                "title": "kiadva"},
            I2={"id": "I2", "key": "WEB-2", "stage": "review", "owner_id": "P-ROCKY", "dev_id": "P-BOB",
                "title": "átnézni", "pm_handle": "rocky", "dev_handle": "bob"},
            I3={"id": "I3", "key": "WEB-3", "stage": "draft", "owner_id": "P-ROCKY", "updated_at": OLD},
            I4={"id": "I4", "key": "WEB-4", "stage": "draft", "owner_id": "P-ROCKY",
                "updated_at": "2026-11-08T09:00:00.000Z"})
        for i in self.srv.items.values():
            self.srv.tasks[i["id"]] = row(i["id"], kind="item", updated_at=i.get("updated_at", FRESH))
        rows = self.by_id(self.brief())
        self.assertEqual(rows["I1"]["reason"], ["issued"])
        self.assertEqual((rows["I1"]["ref"], rows["I1"]["stage"], rows["I1"]["pm"], rows["I1"]["dev"]),
                         ("WEB-1", "issued", "alice", "rocky"))
        self.assertEqual((rows["I2"]["reason"], rows["I2"]["pm"]), (["review"], "rocky"))
        self.assertEqual(rows["I3"]["reason"], ["stale_draft"])
        self.assertNotIn("I4", rows)                 # a fresh draft of mine is not a ball

    def test_woke_snoozed_stale_container_and_review_due(self):
        self.srv.review_due = [{"id": "CASE"}]
        self.srv.tasks.update(
            WOKE=row("WOKE", planned_date="2026-11-09"),
            SNZ=row("SNZ", planned_date="2026-11-20", due_date="2026-11-01", next_due="2026-11-01",
                    overdue_days=8),
            OLDR=row("OLDR", updated_at=OLD),
            BOX=row("BOX", updated_at=OLD, overdue_days=3, next_due="2026-11-06",
                    progress={"done": 4, "total": 4, "percent": 100}, children_open=0),
            CASE=row("CASE", kind="case"))
        rows = self.by_id(self.brief())
        self.assertEqual(rows["WOKE"]["reason"], ["woke"])
        self.assertEqual((rows["SNZ"]["reason"], rows["SNZ"]["snoozed_until"]), ([], "2026-11-20"))
        self.assertEqual(rows["OLDR"]["reason"], ["stale"])
        self.assertEqual(rows["BOX"]["reason"], ["container_done"])   # never overdue or stale
        self.assertEqual(rows["CASE"]["reason"], ["review_due"])

    def test_an_outside_event_then_my_own_is_still_changed_and_names_the_outsider(self):
        self.srv.tasks["T"] = row("T", last_seq=6, last_actor_handle="rocky")
        self.srv.events = [ev(5, "T", handle="bob", actor="P-BOB"), ev(6, "T", actor="P-ROCKY", handle="rocky")]
        r = self.by_id(self.brief())["T"]
        self.assertEqual((r["reason"], r["last_actor_handle"]), (["changed"], "bob"))

    def test_changed_names_last_other_actor_handle_from_the_server(self):
        self.srv.tasks["T"] = row("T", last_seq=6, last_actor_handle="rocky", last_other_actor_handle="bob")
        self.srv.events = [ev(5, "T", actor="P-BOB", handle=None)]       # no actor_handle on the event
        r = self.by_id(self.brief())["T"]
        self.assertEqual((r["reason"], r["last_actor_handle"]), (["changed"], "bob"))
        b = self.mod("brief")                                              # the row-only fallback (A5)
        ctx = b.Ctx(handle="rocky", me_id="P-ROCKY", acked=0, now_utc=NOW)
        self.assertEqual(b.classify(self.srv.tasks["T"], ctx), ["changed"])
        self.assertEqual(b.classify({**self.srv.tasks["T"], "last_other_actor_handle": None}, ctx), [])

    def test_changed_by_me_is_not_changed(self):
        self.srv.tasks["MINE"] = row("MINE", last_seq=5, last_actor_handle="rocky")
        self.srv.events = [ev(5, "MINE", actor="P-ROCKY", handle="rocky")]
        self.assertEqual(self.by_id(self.brief())["MINE"]["reason"], [])


class TestCapAndBatches(Ball):
    def test_decision_rows_are_capped_oldest_first_with_more(self):
        for n in range(7):
            self.srv.tasks[f"O{n}"] = row(f"O{n}", due_date="2026-11-01", next_due="2026-11-01",
                                          overdue_days=n + 1)
        doc = self.brief()
        self.assertEqual([r["task_id"] for r in doc["rows"]], ["O6", "O5", "O4", "O3", "O2"])
        self.assertEqual(doc["more"], 2)

    def test_three_like_events_are_one_batch_and_not_three_changed_rows(self):
        for n in (1, 2, 3):
            self.srv.tasks[f"B{n}"] = row(f"B{n}", last_seq=n, last_actor_handle="alice")
        self.srv.events = [ev(n, f"B{n}", kind="updated", status="done") for n in (1, 2, 3)]
        doc = self.brief()
        self.assertEqual(doc["batches"], [{"actor_handle": "alice", "kind": "updated", "count": 3,
                                           "task_ids": ["B1", "B2", "B3"], "first_seq": 1, "last_seq": 3,
                                           "event_seqs": [1, 2, 3]}])
        self.assertEqual({r["task_id"]: r["reason"] for r in doc["rows"]}, {"B1": [], "B2": [], "B3": []})
        self.assertTrue(doc["plan"])


if __name__ == "__main__":
    unittest.main()
