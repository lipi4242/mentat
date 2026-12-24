"""D2: egy leírás minden harnessnek. A próba a leírás parancsait futtatja, külön folyamatokkal."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fleet import pair_protocol
from fleet.pair_cli import COMMANDS

SRC = str(Path(__file__).resolve().parents[1] / "src")


class Protocol(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "a b"
        self.root.mkdir()
        self.env = {**os.environ, "HOME": tmp.name, "PYTHONPATH": SRC}
        self.env.pop("MENTAT_SESSION", None)
        self.git("init", "-qb", "one")
        (self.root / "AGENTS.md").write_text("# Mine\r\nkeep", newline="")
        self.git("add", ".")
        self.git("commit", "-qm", "x")

    def git(self, *args, cwd=None):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                              cwd=cwd or self.root, env=self.env, check=True, text=True,
                              capture_output=True).stdout.strip()

    def cli(self, *args, cwd=None, ok=True):
        r = subprocess.run([sys.executable, "-m", "fleet.pair", *args], cwd=cwd or self.root,
                           env=self.env, text=True, capture_output=True)
        self.assertEqual(ok, r.returncode == 0, r.stderr)
        return json.loads(r.stdout) if ok else r.stderr

    def test_setup_keeps_owner_text_and_commits_no_local_path(self):
        self.assertEqual("updated", self.cli("setup")["agents_md"])
        first = (self.root / "AGENTS.md").read_bytes()
        self.assertTrue(first.startswith(b"# Mine\r\nkeep\n"))
        self.assertNotIn(str(self.root).encode(), first)
        self.assertNotIn(SRC.encode(), first)
        self.assertEqual("unchanged", self.cli("setup")["agents_md"])
        self.assertEqual(first, (self.root / "AGENTS.md").read_bytes())
        self.assertEqual("M AGENTS.md", self.git("status", "--porcelain"))

    def test_old_block_is_replaced_and_damaged_one_refused(self):
        old = "top\n" + pair_protocol.START + "\nold\n" + pair_protocol.END + "\nbottom\n"
        self.assertEqual("top\n" + pair_protocol.BLOCK + "bottom\n", pair_protocol.placed(old))
        self.assertRaises(ValueError, pair_protocol.placed, pair_protocol.START + "\nx")

    def test_missing_or_linked_agents_file_is_refused(self):
        (self.root / "AGENTS.md").rename(self.root / "real.md")
        self.assertIn("install Mentat", self.cli("setup", ok=False))
        (self.root / "AGENTS.md").symlink_to("real.md")
        self.assertIn("install Mentat", self.cli("setup", ok=False))

    def test_claude_side_is_reported(self):
        self.assertIn("does not include", self.cli("setup")["claude_md"])
        (self.root / "CLAUDE.md").write_text("\n".join(("x", "@AGENTS.md", "")))
        self.assertEqual("reads AGENTS.md", self.cli("setup")["claude_md"])

    def test_group_is_still_required_for_work(self):
        self.assertIn("--group is required", self.cli("status", ok=False))

    def test_every_documented_command_exists_with_the_same_fields(self):
        known = {c.split()[0]: c.split()[1:] for c in COMMANDS}
        used = re.findall(r"PAIR ([a-z]+)((?: [A-Z.]+)*)", pair_protocol.SOURCE.read_text())
        self.assertGreater(len(used), 15)
        for name, fields in used:
            self.assertIn(name, known)
            if fields:
                self.assertEqual([f.rstrip(".").lower() for f in fields.split()], known[name], name)

    def test_the_printed_command_runs_the_whole_story_from_two_worktrees(self):
        self.cli("setup")
        two = self.root.parent / "two"
        self.git("worktree", "add", "-qb", "two", str(two))
        common = self.git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=two)
        text = (Path(common) / "mentat-pair-v1/PROTOCOL.md").read_text()
        command = re.search(r"^    (PYTHONPATH=.*) --group WORK", text, re.M).group(1)
        del self.env["PYTHONPATH"]

        def pair(where, me, line):
            r = subprocess.run("%s --group g %s %s" % (command, "--me " + me if me else "", line),
                               shell=True, cwd=where, env=self.env, text=True, capture_output=True)
            self.assertEqual(0, r.returncode, r.stderr)
            return json.loads(r.stdout)

        a = pair(self.root, None, "join Mentat codex")["session"]
        b = pair(two, None, "join Reviewer claude-code")["session"]
        self.git("commit", "-qam", "block")
        sha = self.git("rev-parse", "HEAD")
        pair(self.root, a, 'claim k1 T1 r1 implement src --title "Short name"')
        pair(self.root, a, "check k2 T1 r1 1 0")
        pair(self.root, a, "checkpoint k3 T1 r1 1 0 %s note" % sha)
        pair(self.root, a, "review %s T1 k4 text %s" % (b, sha))
        seq = pair(two, b, "inbox")[0]["seq"]
        pair(two, b, "verdict %s %s accepted" % (seq, sha))
        self.assertEqual("accepted", pair(two, b, "status")["work"][0]["status"])
        pair(self.root, a, "handover k5 T1 r1 1 1 " + b)
        saved = pair(two, b, "recover T1")
        taken = pair(two, b, "take k2 T1 r1 %(generation)s %(checkpoint)s" % saved)
        self.assertEqual((b, 2, 0), (taken["owner"], taken["generation"], taken["checkpoint"]))
        pair(two, b, "release k3 T1 r1 2 0")
        pair(two, b, "state offline")


if __name__ == "__main__":
    unittest.main()
