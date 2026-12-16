#!/usr/bin/env python3
"""A4 post-merge review: the 0/1/2/3 exit contract on EVERY verb (cli.main maps through
cli_decide.code), retry-safe close/snooze/ack --batch (no duplicate comment, an already closed
task is exit 0 + already), item receipt counts only MY receipt, brief.cap keeps the oldest
stale rows. Compatible with both pytest and direct execution (stdlib unittest)."""
from __future__ import annotations

import json
import os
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

from _todo_fake083 import ME, ev, row  # noqa: E402
from _todo_fixture import BASE  # noqa: E402
from _work_fixture import item  # noqa: E402
from test_todo_decide import Decide, FakeDecide  # noqa: E402

PR = "https://github.com/acme/web/pull/5"


class FakeReview(FakeDecide):
    """/tasks/<id> carries its comments (author = me); complete on a closed task is a 422;
    an item comment lands as an item event with its actor."""
    def do_GET(self):  # noqa: N802
        parts = urlparse(self.path).path[len(BASE):].strip("/").split("/")
        srv = self.server
        if parts[0] == "tasks" and len(parts) == 2 and parts[1] in srv.tasks and self._auth():
            mine = [{"body": b, "author_id": ME} for t, b in srv.comments if t == parts[1]]
            return self._send(200, {**srv.tasks[parts[1]], "comments": mine})
        if len(parts) == 2 and parts[1] in srv.tasks:
            return None                                   # _auth already answered
        return super().do_GET()

    def do_POST(self):  # noqa: N802
        parts = urlparse(self.path).path[len(BASE):].strip("/").split("/")
        it = next((i for i in self.server.items.values() if len(parts) > 1 and i["id"] == parts[1]), None)
        if it is not None and parts[0] == "tasks" and self._auth():
            self.server.sent.append(("POST", self.path, self.body))
            it["events"].append({"kind": "commented", "actor_id": ME,
                                 "diff_json": json.dumps({"body": self.body["body"]})})
            return self._send(200, it)
        t = self.server.tasks.get(parts[1]) if len(parts) == 3 and parts[2] == "complete" else None
        if t is not None and t["status"] != "open" and self._auth():
            return self._send(422, {"error": "complete requires an open, unarchived task"})
        return super().do_POST()


class Review(Decide):
    handler = FakeReview


class TestExitContract(Review):
    def test_infrastructure_is_3_on_old_verbs_too(self):
        self.srv.down = True
        for argv in (("task", "done", "T1"), ("task", "show", "T1"), ("ack", "T1"), ("me",)):
            self.fails(3, *argv)

    def test_refused_or_missing_stays_1_and_usage_2(self):
        self.fails(1, "task", "done", "NOPE")
        self.fails(2, "task", "update", "T1")

    def test_a_missing_config_is_3_even_for_ack_batch_with_json(self):
        os.environ.pop("TODO_API")
        out = self.fails(3, "ack", "--batch", "5", "--json")
        self.assertEqual(json.loads(out.split("\n[anytime_todo]")[0])["exit"], 3)


class TestRetrySafe(Review):
    def test_closing_a_closed_task_is_exit_0_already_and_adds_only_a_missing_comment(self):
        self.srv.tasks["T1"]["status"] = "done"
        self.assertIs(self.ok("task", "close", "T1", "--reason", "obsolete")["already"], True)
        self.assertEqual(self.srv.comments, [("T1", "[closed: obsolete]")])
        self.assertIs(self.ok("task", "close", "T1", "--reason", "obsolete")["already"], True)
        self.assertEqual(len(self.srv.comments), 1)
        self.assertEqual(self.sent("complete"), [])

    def test_snooze_twice_writes_one_comment_and_one_patch(self):
        for _ in range(2):
            self.ok("task", "snooze", "T1", "--until", "2026-12-01", "--reason", "bank")
        self.assertEqual(len(self.srv.comments), 1)
        self.assertEqual(len([s for s in self.srv.sent if s[0] == "PATCH"]), 1)

    def test_ack_batch_twice_writes_one_ack_per_task(self):
        self.srv.tasks.update(A=row("A"))
        self.srv.events = [ev(n, t, status="done") for n, t in ((5, "A"), (6, "T1"), (7, "A"))]
        for _ in range(2):
            self.ok("ack", "--batch", "5,6,7")
        self.assertEqual(sorted(t for t, _ in self.srv.comments), ["A", "T1"])


class TestReceiptAuthor(Review):
    def test_someone_elses_receipt_does_not_count_mine_does(self):
        mark = json.dumps({"body": f"[receipt] pr {PR}"})
        self.srv.items["I1"] = {**item(stage="taken"), "links": [{"kind": "pr", "url": PR}], "events": [
            {"kind": "commented", "actor_id": "P-ALICE", "diff_json": mark}]}
        first = self.ok("item", "receipt", "WEB-7", "--pr", PR)
        self.assertIs(first["already"], False)
        self.assertIs(self.ok("item", "receipt", "WEB-7", "--pr", PR)["already"], True)


class TestCapOldestStale(unittest.TestCase):
    def test_stale_only_rows_keep_the_oldest_by_updated_at(self):
        from anytime_todo import brief
        rows = [{"task_id": t, "reason": ["stale"], "overdue_days": 0} for t in ("new", "old", "mid")]
        age = {"new": "2026-11-01", "old": "2026-08-01", "mid": "2026-10-01"}
        kept, more = brief.cap(rows, decide=2, age=age)
        self.assertEqual(([r["task_id"] for r in kept], more), (["old", "mid"], 1))


if __name__ == "__main__":
    unittest.main()
