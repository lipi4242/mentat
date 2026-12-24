"""Crash the disposable writer, never an actual agent. Exercise SQLite recovery on disk."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

from fleet import pair


WRITER = """
import os
from pathlib import Path
import sys
from fleet import pair

root, sid, when = sys.argv[1:]
db = pair.connect(Path(root))
if when == 'before':
    os._exit(41)
if when == 'during':
    db.create_function('stop_writer', 0, lambda: os._exit(42))
    db.execute('''CREATE TEMP TRIGGER interrupt AFTER INSERT ON history
                  BEGIN SELECT stop_writer(); END''')
pair.run(db, 'trial', sid, 'checkpoint', 'second', 'T', 'r1', '1', '1',
         'b'*40, 'next step', root=Path(root), branch='topic')
os._exit(43)
"""


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.sid = self.call("join", "author", "cli")["session"]
        self.call("claim", "first", "T", "r1", "test", "src")
        self.call("checkpoint", "saved", "T", "r1", "1", "0", "a"*40, "first step")

    def call(self, op, *args):
        with closing(pair.connect(self.root)) as db:
            return pair.run(db, "trial", getattr(self, "sid", None), op, *args,
                            root=self.root, branch="topic")

    def crash(self, when, code):
        source = str(Path(pair.__file__).resolve().parents[1])
        result = subprocess.run([sys.executable, "-B", "-c", WRITER, str(self.root), self.sid, when],
                                cwd=self.root, timeout=15, capture_output=True,
                                env=dict(os.environ, HOME=str(self.root), PYTHONPATH=source))
        self.assertEqual(code, result.returncode, result.stderr)
        previous = self.call("recover", "T")
        if when == "after":
            self.assertEqual((2, "b"*40), (previous["checkpoint"], previous["head"]))
        else:
            self.assertEqual((1, "a"*40), (previous["checkpoint"], previous["head"]))
        replay = self.call("checkpoint", "second", "T", "r1", "1", "1", "b"*40, "next step")
        self.assertEqual(2, replay["checkpoint"])
        with closing(pair.connect(self.root)) as db:
            self.assertEqual(2, db.execute("SELECT count(*) FROM history").fetchone()[0])
            self.assertEqual("ok", db.execute("PRAGMA integrity_check").fetchone()[0])

    def test_before_save(self):
        self.crash("before", 41)

    def test_process_exit_inside_transaction(self):
        self.crash("during", 42)

    def test_response_lost_after_commit(self):
        self.crash("after", 43)

    def test_competing_saves_after_restart(self):
        barrier = threading.Barrier(16, timeout=10)

        def save(index):
            barrier.wait()
            try:
                return self.call("checkpoint", "save-%s" % index, "T", "r1", "1", "1",
                                 "%040x" % (index+1), "next")["head"]
            except ValueError as exc:
                self.assertIn("stale", str(exc))
                return None

        with ThreadPoolExecutor(16) as workers:
            winners = [head for head in workers.map(save, range(16)) if head]
        self.assertEqual([self.call("recover", "T")["head"]], winners)

    def test_collaboration_isolation_across_restart(self):
        with closing(pair.connect(self.root)) as db:
            other = pair.run(db, "other", None, "join", "author", "cli")["session"]
            self.assertEqual([], pair.run(db, "other", other, "status")["work"])
            self.assertRaises(ValueError, pair.run, db, "other", other, "recover", "T")
            with self.assertRaisesRegex(ValueError, "another collaboration"):
                pair.run(db, "other", other, "claim", "first", "X", "r1", "test", "src/file",
                         root=self.root, branch="other")
            self.assertEqual([], pair.run(db, "other", other, "inbox"))
