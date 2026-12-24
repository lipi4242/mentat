"""D3: a társ független próbái (879bea7). Minden teszt a specifikáció egy mondata."""
import tempfile
import unittest
from pathlib import Path

from fleet.pair import connect, run


class D3(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = connect(self.root)
        self.addCleanup(self.db.close)
        self.a, self.b, self.c = (self.call(None, "join", "demo", "h")["session"] for _ in range(3))

    def call(self, me, op, *args, now=0, root=None):
        return run(self.db, "g", me, op, *args, now=now, root=root or self.root, branch="b")

    def view(self, now=0):
        return self.call(self.a, "status", now=now)

    def test_offered_handover_can_be_withdrawn(self):
        """Eltűnt utód mellett az író ne ragadjon be örökre."""
        self.call(self.a, "claim", "k", "D1", "r", "implement", "src")
        self.call(self.a, "checkpoint", "s", "D1", "r", "1", "0", "a" * 40, "note")
        self.call(self.a, "handover", "h", "D1", "r", "1", "1", self.b)
        self.call(self.b, "state", "offline")
        self.call(self.a, "withdraw", "w", "D1", "r", "1", "1", now=86400)
        self.assertRaises(ValueError, self.call, self.b, "take", "t", "D1", "r", "1", "1")
        self.assertRaises(ValueError, self.call, self.b, "take", "t", "D1", "r", "2", "1")
        self.call(self.a, "release", "e", "D1", "r", "2", "1", now=86400)

    def test_a_link_in_one_checkout_does_not_block_unrelated_claims(self):
        other = self.root / "other"
        other.mkdir()
        (other / "lib").symlink_to(self.root)
        self.call(self.a, "claim", "k", "D1", "r", "implement", "lib/x")
        self.call(self.b, "claim", "k", "D2", "r", "implement", "docs", root=other)

    def test_working_session_is_not_stale(self):
        self.call(self.a, "claim", "k", "D1", "r", "implement", "src", now=0)
        self.call(self.a, "checkpoint", "s", "D1", "r", "1", "0", "a" * 40, "note", now=100)
        me = next(s for s in self.view(now=101)["sessions"] if s["id"] == self.a)
        self.assertNotEqual("stale", me["state"])

    def test_review_request_is_visible_in_v1(self):
        self.call(self.a, "review", self.b, "D1", "k", "please", "a" * 40)
        self.assertEqual(["review"], [r["kind"] for r in self.view()["requests"]])

    def test_released_task_stays_visible(self):
        self.call(self.a, "claim", "k", "D1", "r", "implement", "src")
        self.call(self.a, "release", "e", "D1", "r", "1", "0")
        self.assertEqual(["D1"], [w["id"] for w in self.view()["work"]])

    def test_offer_reaches_the_inbox(self):
        self.call(self.a, "offer", self.b, "k", "D", "r", "test", "goal", "crit", "src")
        self.assertTrue(self.call(self.b, "inbox"))
