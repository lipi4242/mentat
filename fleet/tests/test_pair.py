import tempfile
from types import SimpleNamespace
import unittest
import os
from pathlib import Path

from fleet.pair import connect, run
from fleet.pair_paths import private


class Pair(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = connect(self.root)
        self.addCleanup(self.db.close)
        self.a, self.b, self.c = [self.call(None, "join", "demo", h)["session"]
                                  for h in ("codex", "claude", "codex")]

    def call(self, me, op, *args, now=0):
        return run(self.db, "demo", me, op, *args, now=now)

    def test_roundtrip(self):
        for i in ("one", "two"):
            msg = self.call(self.a, "ask", self.b, "D1", i, "?")
            self.assertEqual(msg, self.call(self.a, "ask", self.b, "D1", i, "?"))
            self.assertEqual([], self.call(self.c, "inbox"))
            seq = msg["seq"]
            self.assertEqual([seq], [m["seq"] for m in self.call(self.b, "inbox")])
            self.call(self.b, "ack", seq)
            self.assertFalse(self.call(self.a, "receipt", seq)["answered"])
            self.call(self.b, "reply", seq, i, "yes")
            self.assertTrue(self.call(self.a, "receipt", seq)["answered"])
            reply, = self.call(self.a, "inbox")
            self.assertEqual(reply["parent"], seq)
            self.call(self.a, "ack", reply["seq"])

    def test_isolation(self):
        remote = run(self.db, "other", None, "join", "demo", "codex")["session"]
        for target in (remote, self.a, "missing"):
            self.assertRaises(ValueError, self.call, self.a, "ask", target, "D", "k", "?")
        self.assertRaises(ValueError, self.call, remote, "status")
        self.assertNotEqual(self.a, self.c)

    def test_review(self):
        self.assertRaises(ValueError, self.call, self.a, "review", self.b, "D", "k", "?", "abc")
        self.call(self.a, "review", self.b, "D", "k", "?", "a"*40)
        self.assertEqual("a"*40, self.call(self.b, "inbox")[0]["head"])
        self.assertRaises(ValueError, self.call, self.a, "review", self.b, "D", "k", "?", "b"*40)

    def test_privacy(self):
        self.call(self.a, "ask", self.b, "D", "k", "private text")
        for op, args in [("ack", [1]), ("reply", [1, "key", "x"]), ("receipt", [1])]:
            self.assertRaises(ValueError, self.call, self.c, op, *args)
        self.assertNotIn("private text", str(self.call(self.c, "status")))

    def test_restart(self):
        self.call(self.b, "state", "offline")
        self.call(self.a, "ask", self.b, "D", "k", "?")
        self.assertTrue(self.call(self.a, "receipt", 1)["unavailable"])
        db = connect(self.root)
        self.addCleanup(db.close)
        self.assertEqual(1, len(run(db, "demo", self.b, "inbox")))

    def test_idle(self):
        for t, expected in [(89, "available"), (90, "stale"), (3600, "stale")]:
            self.assertEqual({expected}, {s["state"] for s in self.call(
                self.a, "status", now=t)["sessions"]})

    def test_only_this_account_may_open_the_board(self):
        for mode, system, expected in [(0o700, "posix", True), (0o755, "posix", False), (0o777, "nt", True)]:
            info = SimpleNamespace(st_uid=os.getuid() if hasattr(os, "getuid") else 0, st_mode=mode)
            if hasattr(os, "getuid") or system == "nt":
                self.assertEqual(expected, private(info, system))
