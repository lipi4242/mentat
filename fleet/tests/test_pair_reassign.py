"""Takeover from a vanished owner: what the successor gets and the old owner loses."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import threading
import unittest

from fleet.pair import connect
from pair_vanished import HEAD, Vanished


class Reassign(Vanished):
    def test_successor_continues_and_the_dirty_worktree_is_only_reported(self):
        self.end()
        index = (self.root / ".git/worktrees/old/index")
        before = index.read_bytes(), index.stat().st_mtime_ns
        moved = self.move()
        self.assertEqual(moved, self.move())  # a safe retry
        tree, = moved["worktrees"]
        self.assertEqual((str(self.old), "work", self.git("rev-parse", "work").strip()),
                         (tree["path"], tree["branch"], tree["head"]))
        self.assertEqual([" M src", "?? new"], sorted(tree["dirty"]))
        self.assertEqual(("unsaved", "unsaved too"),
                         ((self.old / "src").read_text(), (self.old / "new").read_text()))
        self.assertEqual(before, (index.read_bytes(), index.stat().st_mtime_ns))
        mail, = self.call(self.b, "inbox")
        self.assertIn("2 unsaved changes", mail["body"])
        self.assertEqual("blocked", self.call(self.b, "status")["work"][0]["status"])
        saved = self.call(self.b, "recover", "T")
        self.assertEqual((2, 1, HEAD), (saved["generation"], saved["checkpoint"], saved["head"]))
        taken = self.call(self.b, "take", "t", "T", "r", "2", "1")
        self.assertEqual((self.b, "topic", None), (taken["owner"], taken["branch"], taken["successor"]))
        self.call(self.b, "checkpoint", "s", "T", "r", "3", "0", "b" * 40, "next")

    def test_the_approver_is_in_the_audit_row(self):
        self.end()
        self.move()
        event = json.loads(self.db.execute("SELECT snapshot FROM history WHERE generation=2").fetchone()[0])
        self.assertEqual(("reassign", "Demo Owner", self.a, self.b, self.c), tuple(
            event[k] for k in ("event", "approved_by", "previous_owner", "successor", "by")))

    def test_returning_owner_can_no_longer_write(self):
        self.end()
        self.move()
        for generation in ("1", "2"):
            for op in ("release", "withdraw", "take", "check"):
                self.assertRaises(ValueError, self.own, op, op + generation, "T", "r", generation, "1")
            self.assertRaises(ValueError, self.own, "checkpoint", "x" + generation, "T", "r",
                              generation, "1", HEAD, "late")
        self.assertRaises(ValueError, self.call, self.b, "withdraw", "w", "T", "r", "2", "1")

    def test_reviews_are_superseded_and_authorship_stays(self):
        seq = self.own("review", self.c, "T", "ask", "check", HEAD)["seq"]
        self.end()
        self.move()
        self.assertEqual(["superseded"], [m["kind"] for m in self.call(self.c, "inbox")])
        with self.assertRaisesRegex(ValueError, "stale review"):
            self.call(self.c, "verdict", str(seq), HEAD, "accepted")
        self.call(self.b, "take", "t", "T", "r", "2", "1")
        self.call(self.b, "checkpoint", "s", "T", "r", "3", "0", HEAD, "same")
        for reviewer in (self.a, self.twin):
            ask = self.call(self.b, "review", reviewer, "T", "r-" + reviewer, "check", HEAD)["seq"]
            with self.assertRaisesRegex(ValueError, "author principal"):
                self.call(reviewer, "verdict", str(ask), HEAD, "accepted")
        own = self.call(self.c, "review", self.b, "T", "own", "check", HEAD)["seq"]
        self.assertRaises(ValueError, self.call, self.b, "verdict", str(own), HEAD, "accepted")

    def test_parallel_takeovers_have_one_winner(self):
        self.end()
        barrier = threading.Barrier(8, timeout=10)

        def attempt(index):
            with closing(connect(self.root / ".git")) as db:
                barrier.wait()
                try:
                    return self.move(key="p%s" % index, to=(self.b, self.twin)[index % 2], db=db)["owner"]
                except ValueError as exc:
                    self.assertIn("stale", str(exc))
        with ThreadPoolExecutor(8) as pool:
            winners = [w for w in pool.map(attempt, range(8)) if w]
        self.assertEqual([self.call(self.c, "recover", "T")["owner"]], winners)

    def test_moved_branch_reports_both_worktrees_and_a_deleted_one(self):
        self.end()
        self.branch_moves()
        old, new = self.move()["worktrees"]
        self.assertEqual((str(self.old), "elsewhere", 2), (old["path"], old["branch"], len(old["dirty"])))
        self.assertEqual((str(self.new), "work", []), (new["path"], new["branch"], new["dirty"]))
        self.git("worktree", "remove", "--force", str(self.old))
        self.call(self.b, "state", "offline", now=1, process=self.process)
        gone, new = self.move(me=self.a, key="again", generation="2", to=self.c)["worktrees"]
        self.assertEqual((str(self.old), True), (gone["path"], gone["missing"]))
        self.assertEqual(str(self.new), new["path"])


if __name__ == "__main__":
    unittest.main()
