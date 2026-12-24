"""No task may get stuck, and no living session may be taken for a dead one. Found by an independent review."""
import json
from unittest import mock

from fleet import pair_process
from pair_vanished import HEAD, Vanished


class WaysOut(Vanished):
    def pools(self, **names):
        path = self.root / ".git/mentat-pair-v1/policy.json"
        path.write_text(json.dumps({"g": {getattr(self, who): {
            "pool": name, "paths": ["src"], "roles": ["implement"]} for who, name in names.items()}}))
        path.chmod(0o600)

    def test_a_real_clock_keeps_the_process_record(self):
        """Older SQLite versions cut a time like this one when they write it as JSON themselves."""
        for now in (1798042499.279577, 1798042299.0909087, 0.1 + 0.2):
            with self.db:
                self.db.execute("UPDATE peer SET seen=0 WHERE id=?", (self.a,))
            self.own("state", "working", now=now)
            text = self.db.execute("SELECT response FROM result WHERE actor=? AND key=?",
                                   (self.a, pair_process.KEY)).fetchone()[0]
            self.assertEqual(now, json.loads(text)["at"])
            self.assertEqual(self.process, pair_process.recorded(self.db, self.a))

    def test_the_old_session_reopened_in_the_callers_terminal_is_seen(self):
        self.end()
        self.spawn(self.old)  # a sibling of this command, as another tab of one terminal would be
        rows = pair_process.table()
        parent = rows[pair_process.os.getpid()][0]
        with mock.patch.object(pair_process, "session", return_value={"pid": parent}):
            self.refused("still running in the owner's worktree")

    def test_a_pool_named_after_the_pause_still_allows_the_handover(self):
        self.own("quota", "p", "T", "r", "1", "1")
        self.pools(a="first", b="second")
        self.assertRaises(ValueError, self.own, "handover", "h", "T", "r", "1", "1", self.b)
        self.own("quota", "p2", "T", "r", "1", "1")
        self.assertRaises(ValueError, self.own, "quota", "p3", "T", "r", "1", "1")
        self.own("handover", "h2", "T", "r", "1", "1", self.b)
        self.assertEqual(self.b, self.call(self.b, "take", "t", "T", "r", "1", "1")["owner"])

    def test_a_paused_task_can_be_let_go_and_claimed_by_another(self):
        self.pools(a="first", b="second")
        self.own("quota", "p", "T", "r", "1", "1")
        self.own("release", "r", "T", "r", "1", "1")
        self.assertRaisesRegex(ValueError, "exhausted", self.own, "claim", "k2", "T", "r", "implement", "src")
        claimed = self.call(self.b, "claim", "k", "T", "r", "implement", "src")
        self.assertEqual((self.b, 2, False), (claimed["owner"], claimed["generation"], claimed["paused"]))

    def test_a_successor_who_cannot_take_it_can_let_it_go(self):
        self.end()
        self.move()
        for who in (self.a, self.c):
            self.assertRaises(ValueError, self.call, who, "release", "x", "T", "r", "2", "1")
        self.call(self.b, "release", "x", "T", "r", "2", "1")
        self.assertEqual(self.c, self.call(self.c, "claim", "k", "T", "r", "implement", "src")["owner"])

    def test_the_saved_commit_can_be_passed_on_right_after_taking_over(self):
        self.own("handover", "h", "T", "r", "1", "1", self.b)
        self.call(self.b, "take", "t", "T", "r", "1", "1")
        self.call(self.b, "handover", "h", "T", "r", "2", "0", self.c)
        taken = self.call(self.c, "take", "t", "T", "r", "2", "0")
        self.assertEqual((self.c, HEAD), (taken["owner"], taken["head"]))
