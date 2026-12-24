import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fleet.pair import run, connect
from fleet.pair_roles import resolve


class Negotiation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = connect(self.root)
        self.addCleanup(self.db.close)
        self.a, self.b, self.c = [self.call(None, "join", "demo", "same")["session"]
                                  for _ in range(3)]
        self.policy = self.root / "mentat-pair-v1/policy.json"
        grant = {"roles": ["test", "design"], "paths": ["src"]}
        self.policy.write_text(json.dumps({"g": {self.b: grant, self.c: grant}}))
        self.policy.chmod(0o600)
        self.args = (self.b, "key", "D", "r", "test", "goal", "negative test", "src")

    def call(self, sid, op, *args, now=0):
        return run(self.db, "g", sid, op, *args, root=self.root, branch="b", now=now)

    def test_missing_policy(self):
        self.policy.write_text("{}")
        self.call(self.a, "offer", *self.args)
        self.assertRaises(ValueError, self.call, self.b, "accept", "1", "1")
        self.assertEqual([], self.call(self.a, "status")["work"])

    def test_expiry(self):
        self.call(self.a, "offer", *self.args)
        self.assertRaises(ValueError, self.call, self.b, "accept", "1", "1", now=60)
        self.assertEqual([], self.call(self.a, "status")["work"])

    def test_counter(self):
        self.call(self.a, "offer", *self.args)
        self.call(self.b, "counter", "1", "1", "two tests")
        self.call(self.a, "revise", "1", "1", "two tests")
        self.assertRaises(ValueError, self.call, self.b, "accept", "1", "1")
        self.assertEqual("declined", self.call(self.b, "counter", "1", "2", "three")["stage"])
        self.assertRaises(ValueError, self.call, self.a, "revise", "1", "2", "three")
        self.assertEqual([], self.call(self.c, "offers"))

    def test_atomic_accept(self):
        self.assertEqual(self.call(self.a, "offer", *self.args), self.call(self.a, "offer", *self.args))
        for sid in (self.a, self.c):
            self.assertRaises(ValueError, self.call, sid, "accept", "1", "1")
        result = self.call(self.b, "accept", "1", "1")
        self.assertEqual(result, self.call(self.b, "accept", "1", "1", now=70))
        self.assertEqual(self.b, result["owner"])
        self.assertEqual("test", result["role"])

    def test_conflict(self):
        self.call(self.a, "offer", *self.args)
        self.call(self.c, "claim", "k", "H", "1", "design", "src/sub")
        self.assertRaises(ValueError, self.call, self.b, "accept", "1", "1")
        self.assertEqual("pending", self.call(self.b, "offers")[0]["stage"])

    def test_manifest(self):
        manifest = self.root / "mentat.json"
        manifest.write_text(json.dumps({"roles": {"default": "asszisztens",
                            "installed": ["asszisztens", "fejleszto"]}}))
        before = manifest.read_bytes()
        roles = self.root / "szerepek"
        roles.mkdir()
        (roles / "fejleszto.md").write_text("secondary")
        with patch.dict(os.environ, MENTAT_ROLE="asszisztens"):
            self.assertEqual("secondary", resolve(self.root, "fejleszto")["description"])
            self.assertRaises(ValueError, resolve, self.root, "missing")
            self.assertRaises(ValueError, resolve, self.root)
            self.assertEqual("asszisztens", os.environ["MENTAT_ROLE"])
        self.assertEqual(before, manifest.read_bytes())

    def test_trusted_local_without_policy(self):
        self.policy.unlink()
        self.call(self.a, "offer", *self.args)
        result = self.call(self.b, "accept", "1", "1")
        self.assertEqual(self.b, result["owner"])
