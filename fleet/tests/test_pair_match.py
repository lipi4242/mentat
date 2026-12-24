import json
from pathlib import Path
import tempfile
import unittest

from fleet.pair import run, connect


class Match(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = connect(self.root)
        self.addCleanup(self.db.close)
        self.a, self.b = [self.call(None, "join", h, "same")["session"] for h in ("a", "b")]
        self.file = self.root / "mentat-pair-v1/policy.json"
        self.grant = {"roles": ["test", "review"], "paths": ["src"]}
        self.card(self.a, "python")
        self.card(self.b, "browser")

    def allow(self, *sessions):
        self.file.write_text(json.dumps({"group": {s: self.grant for s in sessions}}))
        self.file.chmod(0o600)

    def call(self, sid, op, *args, now=0):
        return run(self.db, "group", sid, op, *args, root=self.root, branch="topic", now=now)

    def card(self, sid, tools, quota="unknown"):
        self.call(sid, "card", tools, "D1", "test", "1", quota)

    def suggest(self, role="test", now=0):
        return self.call(self.a, "suggest", "D1", role, "python", "D1", "src/a", now=now)

    def test_swapped(self):
        self.assertEqual([self.a], self.suggest())
        self.allow(self.a, self.b)
        self.assertEqual([self.a], self.suggest())
        self.card(self.a, "browser")
        self.card(self.b, "python")
        self.assertEqual([self.b], self.suggest())
        self.card(self.a, "python")
        self.assertEqual(sorted([self.a, self.b]), self.suggest())

    def test_quota(self):
        self.allow(self.a)
        self.assertEqual([], self.suggest(now=90))
        self.card(self.a, "python", "exhausted")
        self.assertEqual([], self.suggest())

    def test_no_self_grant(self):
        self.allow(self.b)
        self.assertEqual([], self.suggest())
        self.assertRaises(ValueError, self.call, self.a, "claim", "k", "D1", "1", "test", "src")
        self.assertRaises(ValueError, self.call, self.b, "claim", "k", "D1", "1", "test", "src2")
        self.assertEqual([], self.call(self.a, "status")["work"])

    def test_assignment(self):
        self.allow(self.a, self.b)
        self.card(self.b, "python")
        self.call(self.a, "claim", "k", "D1", "1", "test", "src")
        self.assertEqual([], self.suggest())
        self.assertEqual([self.b], self.suggest("review"))

    def test_revocation(self):
        self.allow(self.a)
        self.call(self.a, "claim", "k", "D1", "1", "test", "src")
        self.allow(self.b)
        self.assertRaises(ValueError, self.call, self.a, "checkpoint",
                          "next", "D1", "1", "1", "0", "a"*40, "done")
        self.assertEqual(0, self.call(self.b, "recover", "D1")["checkpoint"])

    def test_private(self):
        self.allow(self.a)
        self.file.chmod(0o644)
        self.assertRaises(ValueError, self.suggest)
