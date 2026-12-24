import calendar
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest import mock

from fleet import home_box, home_live as hl

START = "Tue Dec 22 10:45:48 2026"


class Sessions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.alive = {}

    def session(self, pid, cwd, status="busy", root=".claude", alive=START, **more):
        d = self.home / root / "sessions"
        d.mkdir(parents=True, exist_ok=True)
        row = {"pid": pid, "sessionId": "s%d" % pid, "cwd": str(cwd), "procStart": START, "status": status,
               "statusUpdatedAt": pid * 1000, "startedAt": 1000, "name": "Munka %d" % pid, "nameSource": "user", **more}
        (d / ("%d.json" % pid)).write_text(json.dumps(row))
        if alive:
            self.alive[pid] = alive

    def rows(self):
        return hl.local(self.home, lambda: self.alive, lambda: "")

    def test_states_and_titles(self):
        want = {"idle": "idle", "uj-szo": "unknown", "shell": "background", "busy": "working", "waiting": "needs_you"}
        for i, status in enumerate(want, 1):
            self.session(i, self.home / "a", status)
        self.session(9, self.home / "b", "busy", root=".claude-munka", name="b-c8", nameSource="derived")
        rows = {s.pid: s for s in self.rows()}
        self.assertEqual(list(want.values()), [rows[i].state for i in range(1, 6)])
        self.assertEqual(("s1", "claude", "Munka 1", 1.0), (rows[1].id, rows[1].harness, rows[1].title, rows[1].since))
        self.assertIsNone(rows[9].title)

    def test_a_program_calling_claude_is_not_an_opened_session(self):
        self.session(1, self.home / "a", entrypoint="cli")
        self.session(2, self.home / "a", entrypoint="sdk-cli")
        self.session(3, self.home / "a", entrypoint="sdk-py")
        self.assertEqual([1], [s.pid for s in self.rows()])

    def test_linux_counts_the_start_in_ticks(self):
        self.session(7, self.home / "a", procStart="13950175")
        for ok in (True, False):
            with mock.patch.object(hl, "ticking", lambda pid, start, ok=ok: ok and (pid, start) == (7, "13950175")):
                self.assertEqual(ok, bool(self.rows()))

    def test_model_of_a_helper_is_not_ours(self):
        self.session(1, self.home / "a")
        log = self.home / ".claude/projects/x/s1.jsonl"
        log.parent.mkdir(parents=True)
        call = {"type": "tool_use", "input": {"model": "haiku"}}
        log.write_text(json.dumps({"message": {"model": "claude-opus-5-6", "content": [call]}}, separators=(",", ":")) + "\n" + '{"toolUseResult":{"model":"haiku"}}\n')
        self.assertEqual("claude-opus-5-6", self.rows()[0].model)

    def test_repo_identity(self):
        def git(cwd, *a):
            subprocess.run(["git", "-c", "protocol.file.allow=always", "-c", "user.name=x", "-c", "user.email=x@example.com", "-C", str(cwd), *a], check=True, capture_output=True)
        for name in ("a", "b"):
            (self.home / name).mkdir()
            git(self.home / name, "init", "-q")
            git(self.home / name, "commit", "-q", "--allow-empty", "-m", "x")
        a, seen = self.home / "a", {}
        for url in ("git\x40github.com:ceg/bolt.git", "https://u:kulcs\x40github.com/ceg/bolt", "git\x40github-munka:ceg/bolt.git", "git\x40gitlab.com:ceg/bolt.git", "https://bitbucket.org/ceg/al/bolt/", "/srv/git/bolt.git", "../git/bolt"):
            git(a, "config", "remote.origin.url", url)
            r = home_box.repo(str(a))
            seen[url] = (r["slug"], r["id"], r["name"])
        self.assertEqual([("ceg/bolt", "ceg/bolt", "bolt")] * 3 + [(None, "gitlab.com/ceg/bolt", "bolt"), (None, "bitbucket.org/ceg/al/bolt", "bolt"), (None, None, "a"), (None, None, "a")], list(seen.values()))
        git(a, "submodule", "add", "-q", str(self.home / "b"), "s")
        (a / "s/mentat.json").write_text("{}")
        sub = home_box.repo(str(a / "s"))
        self.assertEqual((str(a / "s"), str(a / ".git/modules/s"), True), (sub["root"], sub["common"], sub["brain"]))
        git(a, "worktree", "add", "-q", str(self.home / "masik"))
        self.assertEqual((str(a), str(a / ".git")), tuple(home_box.repo(str(self.home / "masik"))[k] for k in ("root", "common")))

    def test_dead_and_reused_pids_are_gone(self):
        self.session(1, self.home / "a", alive=None)
        self.session(2, self.home / "a", alive="Wed Dec 23 09:00:00 2026")
        self.session(3, self.home / "a")
        self.assertEqual([3], [s.pid for s in self.rows()])

    def test_unreadable_process_list_is_said_not_shown_as_quiet(self):
        self.session(1, self.home / "a", alive=None)
        self.assertIsNone(self.rows())

    def test_model_comes_from_the_end_of_the_log(self):
        self.session(1, self.home / "a")
        log = self.home / ".claude/projects/x/s1.jsonl"
        log.parent.mkdir(parents=True)
        log.write_text('{"message":{"model":"claude-regi"}}\n{"message":{"model":"claude-opus-5-6","content":"titok"}}\n')
        self.assertEqual("claude-opus-5-6", self.rows()[0].model)
        with log.open("a") as f:
            f.write("x" * 600_000)  # egy nagy eszközkimenet után is megvan
        self.assertEqual("claude-opus-5-6", self.rows()[0].model)

    def test_broken_files_do_not_hide_the_rest(self):
        self.session(1, self.home / "a")
        for i, text in enumerate(("{", "[]", "{}", '{"pid": 1, "cwd": 5, "sessionId": "x", "procStart": "%s"}' % START), 50):
            (self.home / (".claude/sessions/%d.json" % i)).write_text(text)
        self.assertEqual(1, len(self.rows()))

    def test_real_process_list(self):
        """A Claude Code UTC-ben írja az indulási időt; helyi idővel egy élő munkamenet sem látszana."""
        with mock.patch.dict(os.environ, {"TZ": "Pacific/Kiritimati"}):
            child = subprocess.Popen(["sleep", "5"])
            self.addCleanup(child.wait)
            self.addCleanup(child.kill)
            got = time.strptime(hl.processes()[child.pid], "%a %b %d %H:%M:%S %Y")
        self.assertLess(abs(calendar.timegm(got) - time.time()), 60)


if __name__ == "__main__":
    unittest.main()
