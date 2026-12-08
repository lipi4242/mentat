#!/usr/bin/env python3
"""filelock: one exclusive file lock for POSIX and Windows.

The engine must load where `fcntl` does not exist (Windows). The lock stays
exclusive on one file and closing the file releases it.

Compatible with both pytest and direct execution (stdlib unittest).
"""
from __future__ import annotations

import importlib
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

try:
    import pytest  # noqa: F401
except Exception:  # pragma: no cover
    pytest = None

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import anytime_engine  # noqa: E402

SRC = Path(anytime_engine.__file__).resolve().parent.parent   # src/ here, the vendor dir when vendored

DESKTOP = ["anytime_engine/mentat_manifest.py", "anytime_engine/ticklock.py",
           "anytime_todo/feed.py"]
FAKE = ["anytime_engine.filelock", "anytime_engine.mentat_manifest", "anytime_engine.ticklock"]
if (SRC / "anytime_todo" / "feed.py").exists():
    FAKE.append("anytime_todo.feed")


class FakeMsvcrt:
    LK_LOCK, LK_NBLCK, LK_UNLCK = 1, 2, 3

    def __init__(self):
        self.calls, self.busy = [], False

    def locking(self, fd, mode, nbytes):
        self.calls.append((mode, nbytes))
        if self.busy and mode in (self.LK_LOCK, self.LK_NBLCK):
            raise OSError(13, "locked")


class TestNoTopLevelFcntl(unittest.TestCase):
    def test_desktop_modules_have_no_top_level_fcntl_import(self):
        for rel in DESKTOP:
            if not (SRC / rel).exists():     # the todo pack is optional in a vendored copy
                continue
            text = (SRC / rel).read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"^import fcntl", text, re.M), rel)
            self.assertIsNone(re.search(r"^from fcntl", text, re.M), rel)


class TestLoadsWithoutFcntl(unittest.TestCase):
    def setUp(self):
        for n in FAKE:                      # make sure the real ones exist, then set them aside
            importlib.import_module(n)
        self.saved = {n: sys.modules.pop(n) for n in FAKE}
        for n in FAKE:
            delattr(sys.modules[n.rpartition(".")[0]], n.rpartition(".")[2])

    def tearDown(self):
        for n, m in self.saved.items():     # put back the modules AND the package attributes
            sys.modules.pop(n, None)
            pkg, _, leaf = n.rpartition(".")
            if m is not None:
                sys.modules[n] = m
                setattr(sys.modules[pkg], leaf, m)
            elif hasattr(sys.modules[pkg], leaf):
                delattr(sys.modules[pkg], leaf)

    def test_modules_import_and_lock_through_msvcrt(self):
        fake = FakeMsvcrt()
        with mock.patch.dict(sys.modules, {"fcntl": None, "msvcrt": fake}):
            filelock = importlib.import_module(FAKE[0])
            for name in FAKE[1:]:
                importlib.import_module(name)
            with tempfile.TemporaryDirectory() as d:
                with open(Path(d) / "x.lock", "a") as fh:
                    self.assertTrue(filelock.lock(fh))
                    filelock.unlock(fh)
                fake.busy = True
                with open(Path(d) / "x.lock", "a") as fh:
                    self.assertFalse(filelock.lock(fh, wait=False))
        self.assertIn((FakeMsvcrt.LK_NBLCK, 1), fake.calls)
        self.assertIn((FakeMsvcrt.LK_UNLCK, 1), fake.calls)


class TestExclusive(unittest.TestCase):
    HOLD = ("import sys,time\nsys.path.insert(0,sys.argv[1])\n"
            "from anytime_engine import filelock\n"
            "fh=open(sys.argv[2],'a'); filelock.lock(fh); print('held',flush=True)\n"
            "time.sleep(float(sys.argv[3]))\n")

    def test_second_holder_is_refused_then_waits_for_release(self):
        from anytime_engine import filelock
        with tempfile.TemporaryDirectory() as d:
            lk = str(Path(d) / "x.lock")
            p = subprocess.Popen([sys.executable, "-c", self.HOLD, str(SRC), lk, "1.5"],
                                 stdout=subprocess.PIPE, text=True)
            try:
                self.assertEqual(p.stdout.readline().strip(), "held")
                with open(lk, "a") as fh:
                    self.assertFalse(filelock.lock(fh, wait=False))
                with open(lk, "a") as fh:
                    t = time.time()
                    self.assertTrue(filelock.lock(fh))   # waits for the holder to exit
                    self.assertGreater(time.time() - t, 0.3)
                    filelock.unlock(fh)
            finally:
                p.wait()


if __name__ == "__main__":
    unittest.main()
