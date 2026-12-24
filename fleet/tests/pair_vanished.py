"""A vanished owner for the takeover tests: a real process, a real worktree, fictional work."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from fleet import pair_process
from fleet.pair import connect, run

HEAD, LATER = "a" * 40, 1000


class Vanished(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root, self.old = (Path(tmp.name).resolve() / n for n in ("main", "old"))
        self.root.mkdir()
        self.git("init", "-qb", "topic")
        (self.root / "src").write_text("base")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.git("worktree", "add", "-qb", "work", str(self.old))
        self.db = connect(self.root / ".git")
        self.addCleanup(self.db.close)
        self.life = self.spawn(self.root)
        self.process = dict(pid=self.life.pid, started=pair_process.table()[self.life.pid][1],
                            name="demo-agent", root=str(self.old))
        self.a, self.b, self.c, self.twin = (
            self.call(None, "join", agent, "h")["session"] for agent in ("author", "next", "third", "author"))
        self.own("claim", "k", "T", "r", "implement", "src")
        self.own("checkpoint", "s", "T", "r", "1", "0", HEAD, "note")
        (self.old / "src").write_text("unsaved")
        (self.old / "new").write_text("unsaved too")

    def spawn(self, folder):
        process = subprocess.Popen(["sleep", "300"], cwd=folder)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        return process

    def branch_moves(self):
        """The old folder goes on with another branch, a new one takes over the task's branch."""
        self.new = self.root.parent / "new"
        self.git("-C", str(self.old), "switch", "-qc", "elsewhere")
        self.git("worktree", "add", "-q", str(self.new), "work")

    def end(self):
        self.life.kill()
        self.life.wait()

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=Demo", "-c", "user.email=demo@example.org", *args],
                              cwd=self.root, check=True, capture_output=True, text=True,
                              env={**os.environ, "HOME": str(self.root.parent)}).stdout

    def call(self, me, op, *args, now=0, branch="topic", process=None, db=None):
        return run(db or self.db, "g", me, op, *args, now=now, root=self.root, branch=branch, process=process)

    def own(self, op, *args, now=0):
        return self.call(self.a, op, *args, now=now, branch="work", process=self.process)

    def move(self, me=None, key="m", generation="1", checkpoint="1", revision="r", to=None,
             approver=("Demo Owner",), now=LATER, db=None):
        return self.call(me or self.c, "reassign", key, "T", revision, generation, checkpoint,
                         to or self.b, *approver, now=now, db=db)

    def refused(self, text, **kw):
        before = dict(self.call(self.c, "recover", "T"))
        with self.assertRaisesRegex(ValueError, text):
            self.move(**kw)
        self.assertEqual(before, self.call(self.c, "recover", "T"))
        self.assertEqual([], self.call(self.b, "inbox"))
