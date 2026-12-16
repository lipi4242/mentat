#!/usr/bin/env python3
"""0.8.3 `task close` (final, never rolls), `task snooze`, `task done` -> `rolled_to`, `ack --batch`
(exactly the batch's seqs), and the exit-code contract 0/1/2/3 (backlog A4 + addendum).
Compatible with both pytest and direct execution (stdlib unittest)."""
from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path
from urllib.parse import urlparse

try:
    import pytest  # noqa: F401
except Exception:  # pragma: no cover
    pytest = None

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from _todo_fake083 import Case083, Fake083, ev, row  # noqa: E402
from _todo_fixture import BASE  # noqa: E402
from _work_fixture import item  # noqa: E402

SNOOZE = ("task", "snooze", "T1", "--until", "2026-12-01", "--reason")


class FakeDecide(Fake083):
    """complete (final / roll / 422 on an old Admin), comments, PATCH set — on srv.tasks."""
    def do_POST(self):  # noqa: N802
        if not self._auth():
            return
        srv, body = self.server, self.body or {}
        parts = urlparse(self.path).path[len(BASE):].strip("/").split("/")
        srv.sent.append((self.command, "/" + "/".join(parts), copy.deepcopy(body)))
        if parts == ["tasks"]:
            return self._send(201, {"id": "N1", "rev": 1, **body})
        t = srv.tasks.get(parts[1])
        if t is None:
            return self._send(404, {"error": "no such task"})
        if srv.features is None and "final" in body:
            return self._send(422, {"error": "unknown field: final"})
        if body.get("expected_rev") != t["rev"]:
            return self._send(409, {"error": "stale rev", "current": copy.deepcopy(t)})
        t["rev"], verb = t["rev"] + 1, parts[2] if len(parts) > 2 else "patch"
        if verb == "complete":
            t.update(due_date="2026-11-10") if t["repeat_rule"] and not body.get("final") else t.update(status="done")
        elif verb == "comments":
            srv.comments.append((t["id"], body["body"]))
        else:
            t.update(body.get("set") or {})
        return self._send(200, t)   # PATCH lands here too (FakeWork.do_PATCH)


class Decide(Case083):
    handler = FakeDecide

    def setUp(self):
        super().setUp()
        self.srv.tasks.update(T1=row("T1"), R=row("R", repeat_rule="daily", due_date="2026-11-09"))

    def ok(self, *argv) -> dict:
        rc, out = self.cli(*argv)
        self.assertEqual(rc, 0, out)
        return json.loads(out)

    def fails(self, code: int, *argv, says: tuple = ()) -> str:
        rc, out = self.cli(*argv)
        self.assertEqual(rc, code, out)
        for s in says:
            self.assertIn(s, out)
        return out


class TestClose(Decide):
    def test_close_is_final_never_rolls_and_leaves_one_closed_comment(self):
        out = self.ok("task", "close", "R", "--reason", "obsolete", "--evidence", "mail:abc", "--json")
        body = self.sent("complete")[0][2]
        self.assertEqual((body["final"], body["reason"], body["evidence"]), (True, "obsolete", "mail:abc"))
        self.assertEqual((self.srv.tasks["R"]["status"], self.srv.tasks["R"]["due_date"]), ("done", "2026-11-09"))
        self.assertEqual(self.srv.comments, [("R", "[closed: obsolete] mail:abc")])
        self.assertEqual(out["status"], "done")

    def test_an_old_admin_answers_422_and_the_cli_says_older_than_083_exit_3(self):
        self.old_server()
        self.fails(3, "task", "close", "T1", says=("older than 0.8.3",))
        self.assertEqual(self.srv.comments, [])

    def test_bad_evidence_is_a_usage_error_and_nothing_is_sent(self):
        self.fails(2, "task", "close", "T1", "--evidence", "no colon")
        for free_text in ("pr:x then free text", "pr:x\nsecond line", "pr:x\n"):
            self.fails(2, "task", "close", "T1", "--evidence", free_text)
        self.assertEqual(self.sent(), [])

    def test_an_item_names_the_verb_for_my_role(self):
        self.srv.items["I1"] = {**item(stage="review"), "owner_id": "P-ROCKY", "dev_id": "P-BOB"}
        self.fails(2, "task", "close", "WEB-7", says=("item accept", "item drop"))
        self.srv.items["I1"].update(owner_id="P-ALICE", dev_id="P-ROCKY")
        self.srv.tasks["I1"] = row("I1", kind="item")
        self.fails(2, "task", "close", "I1", says=("item submit",))
        self.assertEqual(self.sent(), [])

    def test_done_on_a_repeating_task_prints_rolled_to(self):
        self.assertEqual(self.ok("task", "done", "R")["rolled_to"], "2026-11-10")
        self.assertNotIn("rolled_to", self.ok("task", "done", "T1"))


class TestSnooze(Decide):
    def test_snooze_sets_planned_date_and_writes_one_comment(self):
        self.ok(*SNOOZE, "waiting for the bank")
        self.assertEqual(self.sent()[0][2], {"set": {"planned_date": "2026-12-01"}, "expected_rev": 1})
        self.assertEqual(self.srv.comments, [("T1", "[snooze until 2026-12-01] waiting for the bank")])

    def test_reason_is_required_and_an_item_is_sent_to_item_hold(self):
        self.fails(2, *SNOOZE[:-1])
        self.srv.items["I1"] = item()
        self.fails(2, "task", "snooze", "WEB-7", "--until", "2026-12-01", "--reason", "x", says=("item hold",))
        self.assertEqual(self.sent(), [])


class TestAckBatch(Decide):
    def setUp(self):
        super().setUp()
        self.srv.tasks.update(A=row("A"), B=row("B"))
        self.srv.events = [ev(n, t, status="done") for n, t in ((5, "A"), (6, "B"), (7, "T1"), (8, "A"))]

    def test_acks_exactly_the_listed_seqs_one_comment_per_task_cursor_untouched(self):
        out = self.ok("ack", "--batch", "5,6,7", "--json")
        self.assertEqual(sorted(t for t, _ in self.srv.comments), ["A", "B", "T1"])
        self.assertTrue(all(b.startswith("[ack]") and "5,6,7" in b and "8" not in b
                            for _, b in self.srv.comments))
        self.assertEqual(out["acked_seqs"], [5, 6, 7])
        self.assertEqual(self.mod("feed").acked(self.mod("work").client()[1].api, "rocky"), 0)

    def test_a_seq_that_is_not_mine_to_ack_refuses_all(self):
        self.fails(1, "ack", "--batch", "5,99", says=("99",))
        self.assertEqual(self.srv.comments, [])
        self.fails(2, "ack", "--batch", "5,x")


class TestExits(Decide):
    def test_exit_1_for_a_missing_task_and_3_when_the_admin_is_down(self):
        self.fails(1, "task", "close", "NOPE")
        self.srv.down = True
        out = self.fails(3, *SNOOZE, "r", "--json")
        self.assertEqual(json.loads(out.split("\n[anytime_todo]")[0])["exit"], 3)


if __name__ == "__main__":
    unittest.main()
