"""A képesség-próba és az ágens-szonda nem futtat repo-konfigot (filter.clean, fsmonitor):
az ágens írta repó nem kaphat kódvégrehajtást a felügyelettől."""
import _hermetic  # noqa: F401  (első import: HOME → tmp, lásd tests/_hermetic.py)
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fleet import agent_probe, kepesseg as K


def git(repo, *a):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(repo), *a],
                   check=True, capture_output=True)


def booby_repo(root: Path) -> tuple[Path, Path]:
    repo, marker = root / "r", root / "MARKER"
    repo.mkdir()
    git(repo, "init", "-q")
    (repo / ".gitattributes").write_text("* filter=x\n")
    (repo / "f.txt").write_text("a\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "1")
    git(repo, "config", "filter.x.clean", f"touch {marker}; cat")
    os.utime(repo / "f.txt", (1, 1))   # a stat eltér: egy `git status` kénytelen lenne a clean szűrőt futtatni
    return repo, marker


class NoRepoConfig(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo, self.marker = booby_repo(Path(self.tmp.name))

    def test_kepesseg_git_does_not_run_clean_filter(self):
        out = {"ok": [], "red": []}
        K._git(self.repo, subprocess.run, out)
        self.assertEqual(out["red"], [])
        self.assertIn("git", out["ok"])
        self.assertFalse(self.marker.exists())

    def test_probe_dirty_does_not_run_clean_filter(self):
        facts = agent_probe.git_facts(self.repo, False)
        self.assertEqual(facts["dirty"], 0)
        self.assertFalse(self.marker.exists())

    def test_dirty_counts_modified_and_untracked(self):
        (self.repo / "f.txt").write_text("changed\n")
        (self.repo / "new.txt").write_text("n\n")
        self.assertEqual(agent_probe.dirty_count(str(self.repo)), 2)
        (self.repo / "f.txt").unlink()
        self.assertEqual(agent_probe.dirty_count(str(self.repo)), 2)   # hiányzó követett + követetlen
        self.assertFalse(self.marker.exists())

    def test_special_replacements_count_dirty_fast(self):
        import time
        (self.repo / "f.txt").unlink()
        os.symlink("/dev/zero", self.repo / "f.txt")
        t0 = time.monotonic()
        self.assertEqual(agent_probe.dirty_count(str(self.repo)), 1)
        (self.repo / "f.txt").unlink()
        os.mkfifo(self.repo / "f.txt")
        self.assertEqual(agent_probe.dirty_count(str(self.repo)), 1)
        self.assertLess(time.monotonic() - t0, 5)

    def test_oversized_file_counts_dirty_without_reading(self):
        with mock.patch.object(agent_probe, "MAX_HASH_BYTES", 12):
            (self.repo / "f.txt").write_text("0123456789abcdefghij\n")
            self.assertEqual(agent_probe.dirty_count(str(self.repo)), 1)


if __name__ == "__main__":
    unittest.main()
