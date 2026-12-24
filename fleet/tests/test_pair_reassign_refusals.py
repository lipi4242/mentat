"""Takeover is refused unless a human approved it and the owner is provably gone."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

from fleet import pair_process
from pair_vanished import LATER, Vanished

SRC = str(Path(__file__).resolve().parents[1] / "src")


class Refusals(Vanished):
    def test_refused_without_a_named_approver(self):
        self.end()
        for approver in ((), (" ",), ("x\ny",)):
            self.refused("approved", approver=approver)

    def test_refused_while_the_heartbeat_is_fresh(self):
        self.end()
        self.refused("sign of life", now=89)

    def test_refused_while_the_process_lives(self):
        self.refused("still runs: demo-agent")

    def test_refused_when_the_process_is_unknown(self):
        self.end()
        with mock.patch.object(pair_process, "table", return_value=None):
            self.refused("cannot determine")
        with mock.patch.object(pair_process, "folders", return_value=None):
            self.refused("cannot determine who")
        # An older client gives a sign of life without renewing the process record.
        with self.db:
            self.db.execute("UPDATE peer SET seen=1 WHERE id=?", (self.a,))
        self.refused("cannot determine")
        self.call(self.a, "state", "working", now=2)
        self.refused("cannot determine")

    def test_refused_while_something_runs_in_the_old_worktree(self):
        self.end()
        self.spawn(self.old)
        with mock.patch.object(pair_process, "session", return_value=None):
            self.refused("still running in the owner's worktree: sleep")

    def test_refused_while_either_worktree_is_in_use(self):
        self.end()
        self.branch_moves()
        for folder in (self.old, self.new):
            guest = self.spawn(folder)
            with mock.patch.object(pair_process, "session", return_value=None):
                self.refused("still running in the owner's worktree: sleep, pid %s" % guest.pid)
            guest.kill()
            guest.wait()

    def test_a_nested_worktree_is_not_the_outer_one(self):
        guest, rows = self.spawn(self.old), pair_process.table()
        with mock.patch.object(pair_process, "session", return_value=None):
            pids = [[p["pid"] for p in pair_process.working_in(rows, self.root.parent, others)]
                    for others in ((), (self.old,))]
        self.assertIn(guest.pid, pids[0])
        self.assertNotIn(guest.pid, pids[1])

    def test_refused_when_the_caller_is_a_party(self):
        self.end()
        second = self.call(None, "join", "next", "h")["session"]
        for caller in (self.b, second, self.twin):
            self.refused("cannot call this", me=caller)

    def test_refused_when_the_approver_is_a_participant(self):
        self.end()
        for name in ("next", "author", "third", " Next ", self.a, self.b, self.c):
            self.refused("must be the human owner", approver=(name,))

    def test_a_session_from_a_restricted_shell_stays_put_and_the_owner_has_a_way_out(self):
        """In a sandbox `ps` fails, so the session's own commands record no process."""
        self.end()
        with mock.patch.object(pair_process.subprocess, "run", side_effect=PermissionError):
            hidden = pair_process.session(str(self.old))
        self.assertIsNone(hidden)
        self.call(self.a, "state", "working", now=1, process=hidden)
        self.refused("outside a restricted shell.*run handover or release themselves")
        with mock.patch.object(pair_process.subprocess, "run", side_effect=PermissionError):
            self.refused("normal local terminal")
        self.own("handover", "h", "T", "r", "1", "1", self.b, now=LATER)
        self.assertEqual(self.b, self.call(self.b, "take", "t", "T", "r", "1", "1")["owner"])

    def test_refused_on_any_other_revision_generation_or_checkpoint(self):
        self.end()
        for wrong in ({"revision": "x"}, {"generation": "2"}, {"checkpoint": "0"}):
            self.refused("stale task", **wrong)

    def test_refused_for_the_owner_and_an_impossible_successor(self):
        self.end()
        self.refused("your own task", me=self.a)
        self.refused("another participant", to=self.a)
        self.refused("another participant", to="nobody")

    def test_refused_without_a_grant_for_the_successor(self):
        self.end()
        policy = self.root / ".git/mentat-pair-v1/policy.json"
        policy.write_text(json.dumps({"g": {self.c: {"roles": ["implement"], "paths": ["src"]}}}))
        policy.chmod(0o600)
        self.refused("no local grant")

    def test_released_task_is_claimed_instead(self):
        self.own("release", "e", "T", "r", "1", "1")
        self.end()
        self.refused("claim it")

    def test_command_line_demands_the_approval(self):
        """A real command: no takeover without the flag, and the help says whose decision it is."""
        self.end()
        with self.db:
            self.db.execute("UPDATE peer SET seen=1 WHERE id=?", (self.a,))
        self.call(self.a, "state", "working", now=2, process=self.process)
        env = {**os.environ, "HOME": str(self.root.parent), "PYTHONPATH": SRC}

        def cli(*args):
            return subprocess.run([sys.executable, "-m", "fleet.pair", "--group", "g", "--me", self.c, *args],
                                  cwd=self.root, env=env, text=True, capture_output=True)
        fields = ("reassign", "m", "T", "r", "1", "1", self.b)
        self.assertIn("--owner-approved-by", cli(*fields).stderr)
        self.assertEqual(self.a, self.call(self.c, "recover", "T")["owner"])
        self.assertIn("an agent must never supply this", " ".join(cli("reassign", "-h").stdout.split()))
        done = cli(*fields, "--owner-approved-by", "Demo Owner")
        self.assertEqual(0, done.returncode, done.stderr)
        self.assertEqual("Demo Owner", json.loads(done.stdout)["approved_by"])

    def test_the_session_is_the_nearest_parent_that_is_a_known_program(self):
        me = os.getpid()
        rows = {me: (3, 0, "python3"), 3: (4, 0, "zsh"), 4: (8, 0, "gtimeout"), 5: (6, 7, "claude"),
                8: (5, 0, "some-new-helper"), 6: (1, 0, "terminal"), 1: (0, 0, "init")}
        with mock.patch.object(pair_process, "table", return_value=rows):
            self.assertEqual((5, 7), tuple(pair_process.session()[k] for k in ("pid", "started")))
        for blind in (None, {me: (3, 0, "python3"), 3: (1, 0, "zsh"), 1: (0, 0, "claude")}, {me: (3, 0, "python3"), 3: (6, 0, "gtimeout"), 6: (1, 0, "terminal"), 1: (0, 0, "init")}):
            with mock.patch.object(pair_process, "table", return_value=blind):
                self.assertIsNone(pair_process.session())

    def test_a_reused_process_number_is_not_the_old_session(self):
        rows = {5: (1, 5000, "other")}
        self.assertFalse(pair_process.alive(rows, {"pid": 5, "started": 1000}))
        self.assertTrue(pair_process.alive(rows, {"pid": 5, "started": 4999}))


if __name__ == "__main__":
    unittest.main()
