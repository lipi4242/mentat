#!/usr/bin/env python3
"""0.8.3 `changes`: who did it (`actor_handle`, `caused_by_me`), what the gaps are
(`own_skipped_ids`), the always-present `cursor_note`, and bulk `batches` that never swallow
a personal event and name their exact `event_seqs` (design §2.9c, final.md §12). Old keys and
the cursor rules are unchanged; there is no head or skipped count.

Compatible with both pytest and direct execution (stdlib unittest).
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

try:
    import pytest  # noqa: F401
except Exception:  # pragma: no cover
    pytest = None

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from _todo_fake083 import Case083, ev  # noqa: E402


class Changes(Case083):
    def changes(self, *extra) -> dict:
        rc, out = self.cli("changes", *extra)
        self.assertEqual(rc, 0, out)
        return json.loads(out)


class TestExplained(Changes):
    def setUp(self):
        super().setUp()
        self.srv.events = [ev(3, "A"), ev(5, "A", actor="P-ROCKY", handle="rocky"), ev(9, "B", handle="bob")]

    def test_actor_handle_caused_by_me_and_own_skipped_ids(self):
        got = self.changes()
        self.assertEqual([(e["seq"], e["actor_handle"], e["caused_by_me"]) for e in got["events"]],
                         [(3, "alice", False), (9, "bob", False)])
        self.assertNotIn("seq_head", got)
        self.assertNotIn("skipped_not_mine", got)
        self.assertEqual(got["own_skipped"], 1)
        self.assertEqual(got["own_skipped_ids"], [{"seq": 5, "task_id": "A", "kind": "updated"}])
        self.assertEqual(got["last_seq"], 9)
        self.assertEqual(got["ack_with"], "changes --ack 9")

    def test_all_marks_my_own_writes(self):
        got = self.changes("--all")
        self.assertEqual([e["caused_by_me"] for e in got["events"]], [False, True, False])
        self.assertEqual(got["own_skipped_ids"], [])

    def test_cursor_note_is_always_there_even_on_an_old_admin(self):
        self.old_server()
        got = self.changes()
        self.assertIn("seq is global across all principals", got["cursor_note"])
        self.assertNotIn("actor_handle", got["events"][0])
        self.assertEqual(got["events"][0]["caused_by_me"], False)

    def test_empty_feed_still_explains(self):
        self.srv.events = []
        got = self.changes()
        self.assertEqual((got["events"], got["batches"], got["own_skipped_ids"]), ([], [], []))
        self.assertIn("cursor_note", got)


class TestBulk(Changes):
    def test_three_like_events_are_one_batch(self):
        self.srv.events = ([ev(n, f"T{n}", kind="updated", status="done") for n in (1, 2, 4)]
                           + [ev(3, "X", kind="commented"), ev(6, "T6", kind="updated", status="open")])
        got = self.changes()
        self.assertEqual(got["batches"], [{"actor_handle": "alice", "kind": "updated", "count": 3,
                                           "task_ids": ["T1", "T2", "T4"], "first_seq": 1, "last_seq": 4,
                                           "event_seqs": [1, 2, 4]}])
        self.assertEqual(len(got["events"]), 5)           # the list itself is unchanged

    def test_a_personal_event_is_never_grouped(self):
        self.srv.events = [ev(1, "A", kind="item_issue", status="open", to="issued", dev_id="P-ROCKY"),
                           ev(2, "B", kind="item_issue", status="open", to="issued", dev_id="P-ROCKY"),
                           ev(3, "C", kind="item_issue", status="open", to="issued", dev_id="P-ROCKY"),
                           ev(4, "D", status="open", assignee_id="P-ROCKY"),
                           ev(5, "E", kind="commented", body="@rocky nézd meg"),
                           ev(6, "F", status="open"), ev(7, "G", status="open"), ev(8, "H", status="open"),
                           ev(9, "I", kind="commented", body="@rocky"), ev(10, "J", kind="commented", body="x"),
                           ev(11, "K", kind="commented", body="y"), ev(12, "L", kind="commented", body="z")]
        got = self.changes()["batches"]
        self.assertEqual([(b["kind"], b["event_seqs"]) for b in got], [("updated", [6, 7, 8]),
                                                                       ("commented", [10, 11, 12])])

    def test_two_are_not_a_batch(self):
        self.srv.events = [ev(1, "A", status="done"), ev(2, "B", status="done")]
        self.assertEqual(self.changes()["batches"], [])

    def test_own_skipped_ids_stop_at_50(self):
        self.srv.events = [ev(n, f"T{n}", actor="P-ROCKY", handle="rocky") for n in range(1, 81)]
        got = self.changes()
        self.assertEqual((got["own_skipped"], len(got["own_skipped_ids"])), (80, 50))
        self.assertEqual(got["own_skipped_ids"][0], {"seq": 1, "task_id": "T1", "kind": "updated"})
        self.assertEqual(got["batches"], [])               # my own writes never form a batch


if __name__ == "__main__":
    unittest.main()
