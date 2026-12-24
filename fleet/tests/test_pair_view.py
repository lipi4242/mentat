"""Amit a Home lát: állapot a pontos commitból, cím, projektnév, tagság nélküli olvasás."""
import json
import tempfile
import unittest
from pathlib import Path

from fleet.pair import connect, run, status


class View(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "projekt"
        (self.root / ".git").mkdir(parents=True)
        self.db = connect(self.root / ".git")
        self.addCleanup(self.db.close)
        self.a, self.b = (self.call(None, "join", str(_), "h")["session"] for _ in range(2))

    def call(self, me, op, *args, now=0, **kw):
        return run(self.db, "g", me, op, *args, now=now, root=self.root, branch="b", **kw)

    def state(self):
        return status(self.db, "g", 0)["work"][0]["status"]

    def saved(self, sha, step):
        self.call(self.a, "checkpoint", "s%s" % step, "D1", "r", "1", str(step), sha * 40, "note")

    def asked(self, sha):
        return self.call(self.a, "review", self.b, "D1", "r" + sha, "private text", sha * 40)["seq"]

    def test_verdict_belongs_to_one_commit(self):
        self.call(self.a, "claim", "k", "D1", "r", "implement", "src")
        self.assertEqual("working", self.state())
        self.saved("a", 0)
        seq = self.asked("a")
        self.assertEqual("review", self.state())
        self.call(self.b, "verdict", seq, "a"*40, "changes_requested")
        self.assertEqual("changes_requested", self.state())
        self.saved("b", 1)
        self.assertEqual("working", self.state())
        self.call(self.b, "verdict", self.asked("b"), "b"*40, "accepted")
        self.assertEqual("accepted", self.state())
        self.assertEqual([], status(self.db, "g", 0)["requests"])
        self.saved("c", 2)
        self.assertEqual("working", self.state())

    def test_plain_reply_is_not_a_verdict(self):
        self.call(self.a, "claim", "k", "D1", "r", "implement", "src")
        self.saved("a", 0)
        seq = self.asked("a")
        self.call(self.b, "verdict", seq, "a"*40, "accepted")
        self.call(self.b, "reply", seq, "w", "thanks")
        self.assertEqual("accepted", self.state())
        question = self.call(self.a, "ask", self.b, "D1", "q", "?")["seq"]
        self.assertRaises(ValueError, self.call, self.b, "verdict", question, "a"*40, "accepted")

    def test_author_cannot_approve_after_handover(self):
        self.call(self.a, "claim", "k", "D1", "r", "implement", "src")
        self.saved("a", 0)
        self.call(self.a, "handover", "h", "D1", "r", "1", "1", self.b)
        self.assertEqual("blocked", self.state())
        self.call(self.b, "take", "t", "D1", "r", "1", "1")
        seq = self.call(self.b, "review", self.a, "D1", "k", "?", "a" * 40)["seq"]
        self.assertRaises(ValueError, self.call, self.a, "verdict", seq, "a"*40, "accepted")

    def test_title_and_workspace(self):
        self.call(self.a, "claim", "k", "D1", "r", "implement", "src", title="Közös  munkatábla")
        self.asked("a")
        view = self.call(None, "status")
        self.assertEqual("projekt", view["workspace"])
        self.assertEqual("Közös munkatábla", view["work"][0]["title"])
        self.assertEqual("Közös munkatábla", view["requests"][0]["summary"])
        self.assertNotIn("private text", str(view))
        self.assertNotIn(str(self.root), str(view))

    def test_wrong_role_names_the_valid_ones(self):
        with self.assertRaisesRegex(ValueError, "implement, test, design"):
            self.call(self.a, "claim", "k", "D1", "r", "implementer", "src")

    def test_offer_window_and_notices(self):
        args = (self.b, "k", "D1", "r", "test", "goal", "crit", "src")
        self.assertRaises(ValueError, self.call, self.a, "offer", *args, window=0)
        self.call(self.a, "offer", *args, window=600)
        self.call(self.b, "counter", "1", "1", "more", now=500)
        self.call(self.a, "revise", "1", "1", "two", now=500)
        policy = self.root / ".git/mentat-pair-v1/policy.json"
        policy.write_text(json.dumps({"g": {self.b: {"roles": ["test"], "paths": ["src"]}}}))
        policy.chmod(0o600)
        self.call(self.b, "accept", "1", "2", now=510)
        self.assertEqual(["offer", "revise"], [m["body"].split(":")[0] for m in self.call(self.b, "inbox")])
        self.assertEqual(["counter", "accepted"], [m["body"].split(":")[0] for m in self.call(self.a, "inbox")])
        self.assertEqual([], status(self.db, "g", 0)["requests"])

    def test_title_bound_to_retry_key(self):
        args = (self.a, "claim", "k", "D", "r", "test", "src")
        self.call(*args, title="First")
        self.assertRaises(ValueError, self.call, *args, title="Second")
        self.assertEqual("First", self.call(None, "status")["work"][0]["title"])
