import sqlite3
import unittest

from fleet import pair_quota as quota


class Quota(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(quota.SCHEMA)
        self.row = dict(grp="g", task="D", owner="writer", generation=3, checkpoint=4)
        self.policy = {"writer": {"pool": "shared"}, "same": {"pool": "shared"},
                       "other": {"pool": "independent"}}

    def test_explicit_transition(self):
        quota.stop(self.db, self.row, self.policy, 1)
        self.assertTrue(quota.exhausted(self.db, "g", self.policy, "same"))
        self.assertFalse(quota.exhausted(self.db, "other", self.policy, "same"))
        for sid in ("same", "unknown", "writer"):
            self.assertRaises(ValueError, quota.check_target, self.db, self.row, self.policy, sid)
        quota.check_target(self.db, self.row, self.policy, "other")
        self.assertTrue(quota.paused(self.db, self.row))
        self.assertRaises(ValueError, quota.resume, self.db, self.row, self.policy, "automatic")
        quota.resume(self.db, self.row, self.policy, "budget-checked")
        self.assertFalse(quota.paused(self.db, self.row))

    def test_unknown_pool_does_not_switch(self):
        quota.stop(self.db, self.row, None, 1)
        self.assertRaises(ValueError, quota.check_target, self.db, self.row, self.policy, "other")
        quota.resume(self.db, self.row, self.policy, "budget-checked")  # nothing contradicts it
        self.assertFalse(quota.paused(self.db, self.row))

    def test_stale(self):
        quota.stop(self.db, self.row, self.policy, 1)
        for field in ("generation", "checkpoint"):
            stale = dict(self.row)
            stale[field] -= 1
            self.assertRaises(ValueError, quota.resume, self.db, stale, self.policy, "budget-checked")
        self.assertTrue(quota.paused(self.db, self.row))

    def test_rollback(self):
        with self.assertRaises(RuntimeError), self.db:
            quota.stop(self.db, self.row, self.policy, 1)
            raise RuntimeError("interrupted")
        self.assertFalse(quota.paused(self.db, self.row))
        self.assertFalse(quota.exhausted(self.db, "g", self.policy, "writer"))


class BoardQuota(unittest.TestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path
        from fleet import pair
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.db = pair.connect(self.root)
        self.addCleanup(self.db.close)
        self.a, self.b, self.c = [self.call(None, "join", name, "same")["session"]
                                  for name in ("author", "peer", "twin")]
        self.call(self.a, "claim", "k", "T", "r", "test", "src")

    def call(self, sid, op, *args):
        from fleet import pair
        return pair.run(self.db, "g", sid, op, *args, root=self.root, branch="topic")

    def policy(self):
        import json
        path = self.root / "mentat-pair-v1/policy.json"
        path.write_text(json.dumps({"g": {sid: {"pool": name, "paths": ["src"], "roles": ["test"]}
                                          for sid, name in [(self.a, "budget1"), (self.b, "budget2"),
                                                            (self.c, "budget1")]}}))
        path.chmod(0o600)

    def test_before_first_save(self):
        first = self.call(self.a, "quota", "pause", "T", "r", "1", "0")
        self.assertTrue(first["paused"])
        self.assertEqual(first, self.call(self.a, "quota", "pause", "T", "r", "1", "0"))
        self.call(self.a, "state", "working")
        work, = self.call(self.b, "status")["work"]
        self.assertEqual(("blocked", "Keretre vár"), (work["status"], work["needs"]))
        self.assertRaises(ValueError, self.call, self.a, "check", "z", "T", "r", "1", "0")
        self.assertRaises(ValueError, self.call, self.b, "resume", "q", "T", "r", "1", "0", "budget-checked")
        resumed = self.call(self.a, "resume", "q", "T", "r", "1", "0", "budget-checked")
        self.assertEqual((self.a, 2, False), (resumed["owner"], resumed["generation"], resumed["paused"]))
        self.assertRaises(ValueError, self.call, self.a, "release", "late", "T", "r", "1", "0")

    def test_explicit_handover(self):
        self.policy()
        self.call(self.a, "checkpoint", "c", "T", "r", "1", "0", "a"*40, "saved")
        self.call(self.a, "quota", "p", "T", "r", "1", "1")
        self.assertRaises(ValueError, self.call, self.a, "handover", "x", "T", "r", "1", "1", self.c)
        self.call(self.a, "handover", "x", "T", "r", "1", "1", self.b)
        self.assertRaises(ValueError, self.call, self.a, "resume", "z", "T", "r", "1", "1", "budget-checked")
        taken = self.call(self.b, "take", "y", "T", "r", "1", "1")
        self.assertEqual((self.b, False, "saved"), (taken["owner"], taken["paused"], taken["note"]))
        self.assertRaises(ValueError, self.call, self.a, "resume", "z", "T", "r", "1", "1", "budget-checked")
        self.assertRaisesRegex(ValueError, "exhausted", self.call, self.c, "claim", "x", "Y",
                               "1", "test", "src/other")
        self.call(self.a, "budget", "restored", "budget-checked")
        self.assertEqual(self.b, self.call(self.a, "recover", "T")["owner"])
        self.assertFalse(quota.exhausted(self.db, "g", {self.c: {"pool": "budget1"}}, self.c))

    def test_withdraw_still_paused(self):
        self.policy()
        self.call(self.a, "checkpoint", "c", "T", "r", "1", "0", "a"*40, "saved")
        self.call(self.a, "quota", "p", "T", "r", "1", "1")
        self.call(self.a, "handover", "x", "T", "r", "1", "1", self.b)
        result = self.call(self.a, "withdraw", "w", "T", "r", "1", "1")
        self.assertTrue(result["paused"])
        self.assertRaises(ValueError, self.call, self.b, "take", "y", "T", "r", "1", "1")

    def test_lost_pause(self):
        self.policy()
        self.db.execute("""CREATE TEMP TRIGGER fail BEFORE INSERT ON result
                           BEGIN SELECT RAISE(ABORT,'simulate power loss'); END""")
        self.assertRaises(sqlite3.IntegrityError, self.call, self.a, "quota", "p", "T", "r", "1", "0")
        self.assertFalse(self.call(self.a, "recover", "T")["paused"])
        self.assertEqual(0, self.db.execute("SELECT count(*) FROM exhausted_pool").fetchone()[0])

    def test_migrate_v2(self):
        from contextlib import closing
        from fleet import pair
        self.db.executescript("DROP TABLE pause; DROP TABLE exhausted_pool; PRAGMA user_version=2;")
        with closing(pair.connect(self.root)) as db:
            self.assertEqual(3, db.execute("PRAGMA user_version").fetchone()[0])
            self.assertFalse(pair.run(db, "g", self.a, "recover", "T")["paused"])

    def test_budget_retry_never_unpauses(self):
        self.policy()
        self.call(self.a, "quota", "p", "T", "r", "1", "0")
        self.call(self.a, "budget", "restored", "budget-checked")
        self.assertTrue(self.call(self.a, "recover", "T")["paused"])
        self.call(self.a, "resume", "r", "T", "r", "1", "0", "budget-checked")
        self.call(self.a, "quota", "next", "T", "r", "2", "0")
        self.call(self.a, "budget", "restored", "budget-checked")
        self.assertEqual(1, self.db.execute("SELECT count(*) FROM exhausted_pool").fetchone()[0])
