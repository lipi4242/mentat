import tempfile
import unittest
from pathlib import Path

from fleet.pair import connect, run


class Review(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = connect(self.root)
        self.addCleanup(self.db.close)
        self.a, self.b, self.other = [self.call(None, "join", x, "codex")["session"]
                                      for x in ("author", "checker", "author")]
        self.head = "a"*40
        self.call(self.a, "claim", "k", "D", "r", "test", "src")
        self.call(self.a, "checkpoint", "c", "D", "r", "1", "0", self.head, "done")
        self.call(self.a, "review", self.b, "D", "ask", "test locally", self.head)

    def call(self, me, op, *args):
        return run(self.db, "g", me, op, *args, root=self.root, branch="test")

    def test_exact_head(self):
        self.assertRaises(ValueError, self.call, self.b, "verdict", "1", "b"*40, "accepted")
        self.call(self.b, "verdict", "1", self.head, "accepted")
        self.assertEqual("accepted", self.call(self.a, "status")["work"][0]["status"])
        self.assertRaises(ValueError, self.call, self.b, "verdict", "1", self.head, "changes_requested")
        self.call(self.a, "checkpoint", "d", "D", "r", "1", "1", "b"*40, "changed")
        self.assertEqual("working", self.call(self.a, "status")["work"][0]["status"])
        self.assertRaises(ValueError, self.call, self.b, "verdict", "1", self.head, "accepted")

    def test_other_tab(self):
        self.call(self.a, "review", self.other, "D", "new", "check", self.head)
        self.assertRaises(ValueError, self.call, self.other, "verdict", "2", self.head, "accepted")

    def test_swap(self):
        self.call(self.a, "handover", "give", "D", "r", "1", "1", self.b)
        self.call(self.b, "take", "take", "D", "r", "1", "1")
        self.call(self.b, "review", self.a, "D", "again", "check", self.head)
        self.assertRaises(ValueError, self.call, self.a, "verdict", "2", self.head, "accepted")

    def test_return_to_previous_sha(self):
        self.call(self.b, "verdict", "1", self.head, "accepted")
        self.call(self.a, "checkpoint", "next", "D", "r", "1", "1", "b"*40, "change")
        self.call(self.a, "checkpoint", "back", "D", "r", "1", "2", self.head, "rollback")
        self.assertEqual("working", self.call(self.a, "status")["work"][0]["status"])
        self.assertRaises(ValueError, self.call, self.b, "verdict", "1", self.head, "accepted")

    def test_delivery(self):
        view = self.call(self.a, "status")
        self.assertEqual("review", view["work"][0]["status"])
        self.assertEqual("review", view["requests"][0]["kind"])
        for _ in range(2):
            self.call(self.b, "verdict", "1", self.head, "changes_requested")
        msg, = self.call(self.a, "inbox")
        self.assertEqual((1, "changes_requested"), (msg["parent"], msg["body"]))
        self.assertTrue(self.call(self.a, "receipt", "1")["answered"])
        self.assertEqual([], self.call(self.a, "status")["requests"])

    def test_upgrade_v1(self):
        self.db.executescript("DROP TABLE label; PRAGMA user_version=1;")
        db = connect(self.root)
        self.addCleanup(db.close)
        self.assertEqual(3, db.execute("PRAGMA user_version").fetchone()[0])
        self.assertEqual("review", run(db, "g", self.a, "status")["work"][0]["status"])
        self.assertEqual(self.head, run(db, "g", self.b, "inbox")[0]["head"])

    def test_equal_clock_and_same_head(self):
        # A clock adjustment must not resurrect the previous review.
        run(self.db, "g", self.a, "checkpoint", "again", "D", "r", "1", "1",
            self.head, "second check", now=0, root=self.root, branch="test")
        with self.assertRaisesRegex(ValueError, "stale review"):
            self.call(self.b, "verdict", "1", self.head, "accepted")
        self.assertEqual([], self.call(self.a, "status")["requests"])
        self.assertEqual("superseded", self.call(self.b, "inbox")[0]["kind"])
        self.assertRaises(ValueError, self.call, self.a, "review", self.b, "D",
                          "ask", "test locally", self.head)

    def test_withdraw_fences_old_review(self):
        self.call(self.a, "handover", "give", "D", "r", "1", "1", self.other)
        self.call(self.a, "withdraw", "back", "D", "r", "1", "1")
        self.assertRaises(ValueError, self.call, self.b, "verdict", "1", self.head, "accepted")
        self.assertEqual("working", self.call(self.a, "status")["work"][0]["status"])
