from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import subprocess
import tempfile
import unittest

from fleet.pair import connect, run


class Work(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = connect(self.root)
        self.addCleanup(self.db.close)
        self.a, self.b, self.c = (self.join() for _ in range(3))

    def join(self):
        return run(self.db, "g", None, "join", "a", "any")["session"]

    def call(self, who, op, *args):
        return run(self.db, "g", who, op, *args, root=self.root, branch="feature")

    def claim(self):
        return self.call(self.a, "claim", "k", "D1", "r", "implement", "Src/Á")

    def test_conflicts(self):
        self.claim()
        for name in ("src", "SRC/a\u0301", "src/á/new"):
            self.assertRaises(ValueError, self.call, self.b, "claim", "b", "D2", "1", "test", name)
        self.assertRaises(ValueError, self.call, self.b, "claim", "b", "D1", "2", "test", "else")
        self.call(self.b, "claim", "b", "D2", "1", "test", "src/áb")

    def test_paths(self):
        (self.root / "link").symlink_to(self.root.parent)
        for bad in ("link/file", "/tmp", "../out", ".", ".GIT/config", "a//b", ""):
            self.assertRaises(ValueError, self.call, self.a, "claim", "a", "D", "1", "test", bad)

    def test_race(self):
        def attempt(sid):
            with closing(connect(self.root)) as db:
                try:
                    run(db, "g", sid, "claim", "k", sid, "r", "test", "file",
                        root=self.root, branch="b")
                except ValueError as exc:
                    self.assertIn("reserved", str(exc))
                    return 0
                return 1
        with ThreadPoolExecutor(20) as pool:
            self.assertEqual(1, sum(pool.map(attempt, [self.join() for _ in range(20)])))
        self.assertEqual(1, len(self.call(self.c, "status")["work"]))

    def test_transfer(self):
        self.assertEqual(self.claim(), self.claim())
        args = ("save", "D1", "r", "1", "0", "a"*40, "test ok, next review")
        saved = self.call(self.a, "checkpoint", *args)
        self.assertEqual(saved, self.call(self.a, "checkpoint", *args))
        self.assertRaises(ValueError, self.call, self.a, "checkpoint", "late", *args[1:])
        self.call(self.a, "handover", "offer", "D1", "r", "1", "1", self.b)
        self.assertRaises(ValueError, self.call, self.a, "release", "end", "D1", "r", "1", "1")
        self.assertRaises(ValueError, self.call, self.c, "take", "t", "D1", "r", "1", "1")
        taken = self.call(self.b, "take", "t", "D1", "r", "1", "1")
        self.assertEqual(2, taken["generation"])
        self.assertEqual(saved["note"], taken["note"])
        self.assertRaises(ValueError, self.call, self.a, "release", "end", "D1", "r", "1", "1")
        self.call(self.b, "release", "end", "D1", "r", "2", "0")
        self.assertEqual(3, self.call(self.c, "claim", "n", "D1", "v2", "test", "new")["generation"])

    def test_rollback(self):
        self.db.execute("CREATE TRIGGER stop BEFORE INSERT ON result BEGIN SELECT RAISE(ABORT,'stop'); END")
        import sqlite3
        self.assertRaises(sqlite3.IntegrityError, self.claim)
        self.assertEqual([], self.call(self.a, "status")["work"])

    def test_rename(self):
        self.root = self.root / "repo"
        self.root.mkdir()
        def git(*args):
            subprocess.check_call(["git", *args], cwd=self.root)
        git("init", "-q")
        (self.root / "old").touch()
        git("add", "old")
        git("-c", "user.name=Demo", "-c", "user.email=demo@example.org", "commit", "-qm", "base")
        git("mv", "old", "new")
        self.call(self.a, "claim", "k", "D", "r", "test", "new")
        self.assertRaises(ValueError, self.call, self.a, "check", "x", "D", "r", "1", "0")
        self.call(self.a, "release", "e", "D", "r", "1", "0")
        self.call(self.a, "claim", "k2", "D", "r", "test", "old", "new")
        self.call(self.a, "check", "x", "D", "r", "2", "0")
        (self.root / "extra").touch()
        self.assertRaises(ValueError, self.call, self.a, "check", "x", "D", "r", "2", "0")
