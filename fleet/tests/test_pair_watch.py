"""Életjel modell nélkül: levélre, lezárásra és eltűnt munkamenetre megáll."""
import os
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from fleet.pair import connect, run, status
from fleet.pair_watch import ancestors, watch

SRC = str(Path(__file__).resolve().parents[1] / "src")


class Watch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        subprocess.run(["git", "init", "-q", tmp.name], check=True)
        self.db = connect(self.root / ".git")
        self.addCleanup(self.db.close)
        self.now = 0
        self.a, self.b, self.c = (self.call(None, "join", "demo", "h")["session"] for _ in "abc")

    def call(self, me, op, *args):
        return run(self.db, "g", me, op, *args, now=self.now, root=self.root, branch="b")

    def watch(self, me, after=None, **kw):
        def sleep(seconds):
            self.now += seconds
            if after:
                after()
        return watch(lambda: self.call(me, "beat"), chain=lambda: [1], sleep=sleep, **kw)

    def tick(self, seconds):
        self.now += seconds

    def state(self, me):
        return next(s["state"] for s in status(self.db, "g", self.now)["sessions"] if s["id"] == me)

    def test_an_idle_hour_keeps_only_the_watched_session_alive(self):
        self.watch(self.b, lambda: self.now >= 3600 and self.call(self.b, "state", "offline"))
        self.assertGreaterEqual(self.now, 3600)
        self.call(self.b, "state", "available")
        self.assertEqual("available", self.state(self.b))
        self.assertNotEqual("available", self.state(self.a))

    def test_only_the_addressee_wakes_until_it_acknowledges(self):
        seq = self.call(self.a, "ask", self.b, "D1", "q", "?")["seq"]
        self.assertEqual({"ended": "new mail", "unread": 1, "newest": seq}, self.watch(self.b))
        self.assertEqual({"ended": "new mail", "unread": 1, "newest": seq}, self.watch(self.b))
        third = self.watch(self.c, lambda: self.now > 300 and self.call(self.c, "state", "offline"))
        self.assertEqual("offline", third["ended"])
        self.call(self.b, "ack", seq)
        self.assertEqual("offline", self.watch(self.b, lambda: self.call(self.b, "state", "offline"))["ended"])

    def test_announced_mail_does_not_end_the_watch_again(self):
        seq = self.call(self.a, "ask", self.b, "D1", "q", "?")["seq"]
        later = lambda: self.now > 300 and self.call(self.a, "ask", self.b, "D1", "q2", "?")
        ended = watch(lambda: self.call(self.b, "beat"), after=seq, chain=lambda: [1], sleep=lambda s: (self.tick(s), later()))
        self.assertEqual({"ended": "new mail", "unread": 2, "newest": seq + 1}, ended)
        self.assertGreater(self.now, 300)

    def test_keep_does_not_end_on_mail(self):
        self.call(self.a, "ask", self.b, "D1", "q", "?")
        ended = self.watch(self.b, lambda: self.now > 300 and self.call(self.b, "state", "offline"), keep=True)
        self.assertEqual("offline", ended["ended"])

    def test_busy_board_is_retried_and_blind_process_list_refused(self):
        answers = [sqlite3.OperationalError("locked"), {"state": "offline", "unread": 0}]

        def beat():
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer
        self.assertEqual("offline", watch(beat, chain=lambda: [1], sleep=lambda _: None)["ended"])
        self.assertRaises(ValueError, watch, beat, chain=lambda: None)

    def test_handover_tells_the_receiver_once(self):
        self.call(self.a, "claim", "k", "D1", "r", "implement", "src")
        self.call(self.a, "checkpoint", "s", "D1", "r", "1", "0", "a" * 40, "note")
        for _ in range(2):
            self.call(self.a, "handover", "h", "D1", "r", "1", "1", self.b)
        self.assertEqual(["D1"], [m["task"] for m in self.call(self.b, "inbox")])

    def test_killed_session_leaves_no_living_watcher(self):
        """Valódi folyamat: a munkamenet meghal, a köztes shell életben marad."""
        code = ("import sys;from fleet import pair_watch as w;w.BEAT=.1;print('up',flush=True);"
                "w.watch(lambda:{'state':'working','unread':0});open(sys.argv[1],'w').close()")
        done = self.root / "done"
        session = subprocess.Popen(
            [sys.executable, "-c", "import subprocess,sys;subprocess.run(['sh','-c','\"$@\"; :','sh',*sys.argv[1:]])",
             sys.executable, "-c", code, str(done)],
            stdout=subprocess.PIPE, text=True, env={**os.environ, "PYTHONPATH": SRC})
        self.addCleanup(session.stdout.close)
        self.assertEqual("up\n", session.stdout.readline())
        time.sleep(.5)
        self.assertFalse(done.exists())
        session.send_signal(signal.SIGKILL)
        session.wait()
        for _ in range(100):
            if done.exists():
                return
            time.sleep(.1)
        self.fail("the watcher outlived its session")

    def test_chain_starts_here(self):
        self.assertEqual([os.getpid(), os.getppid()], ancestors()[:2])


if __name__ == "__main__":
    unittest.main()
