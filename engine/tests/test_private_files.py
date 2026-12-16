#!/usr/bin/env python3
"""Runtime files holding personal context are 0600 even under umask 022."""
from __future__ import annotations

import contextlib
import io
import os
import stat
import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from _engine_isolation import IsolatedTestCase  # noqa: E402
from anytime_engine import config, lasttick, private_io, receipts, tick  # noqa: E402


def mode(p: Path) -> int:
    return stat.S_IMODE(p.stat().st_mode)


@unittest.skipIf(os.name == "nt", "POSIX modes")
class TestPrivateFiles(IsolatedTestCase):
    def setUp(self):
        super().setUp()
        self._umask = os.umask(0o022)
        self.addCleanup(os.umask, self._umask)

    def test_write_text_is_0600_and_fixes_an_old_0644_file(self):
        p = self.root / "d" / "x.json"
        p.parent.mkdir()
        p.write_text("old")
        os.chmod(p, 0o644)
        private_io.write_text(p, "new")
        self.assertEqual((p.read_text(), mode(p)), ("new", 0o600))
        self.assertEqual([f.name for f in p.parent.iterdir()], ["x.json"])

    def test_open_append_creates_0600_and_fixes_existing(self):
        p = self.root / "r.jsonl"
        p.write_text("a\n")
        os.chmod(p, 0o644)
        with private_io.open_append(p) as f:
            f.write("b\n")
        self.assertEqual((p.read_text(), mode(p)), ("a\nb\n", 0o600))

    def test_tick_and_mark_leave_only_private_files(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            tick.main(["hourly", "--no-discover"])
            tick.main(["--mark", "some_concern"])
        files = [config.plan_path(), config.last_tick_path(), lasttick.path(),
                 receipts.path()]
        for f in files:
            self.assertTrue(f.exists(), f)
            self.assertEqual(mode(f), 0o600, f)


if __name__ == "__main__":
    unittest.main()
