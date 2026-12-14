"""A ~/.claude.json olvasás-módosítás-írása nem nyelheti el egy közbenső írását.

A fájlt a box minden futó claude-ja és minden `fleet install` írja. A régi kód
beolvasta, kiegészítette, és a teljes fájlt visszaírta: ami a kettő között került
bele (egy másik claude OAuth-adata, egy másik ágens trust-kulcsa), az elveszett.
"""
from __future__ import annotations
import _hermetic  # noqa: F401  (első import: HOME → tmp, lásd tests/_hermetic.py)
import errno
import fcntl
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pytest  # noqa: F401  (repo konvenció: unittest és pytest alatt is fut)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fleet import claude_firstrun  # noqa: E402

HOOK = "/x/bin/capture-session-id.sh"


def _entry():
    return {"agent": "probe", "workdir": "/home/x/probe"}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.g = self.home / ".claude.json"
        (self.home / ".claude").mkdir()
        # a settings.json már kész: a teszt csak a .claude.json-t nézi
        (self.home / ".claude/settings.json").write_text(json.dumps(
            {"skipDangerousModePermissionPrompt": True,
             "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": HOOK}]}]}}))
        self.g.write_text(json.dumps({"theme": "light"}))

    def tearDown(self):
        self.tmp.cleanup()

    def apply(self):
        return claude_firstrun.apply(_entry(), home=self.home, hook_cmd=HOOK)

    def seed_with(self, between, times=1):
        """A seed_global UTÁN (olvasás és írás között) fut a `between` — mint egy másik író."""
        real, left = claude_firstrun.seed_global, [times]

        def seed(doc, wd):
            ch = real(doc, wd)
            if left[0] > 0:
                left[0] -= 1
                between()
            return ch
        return mock.patch.object(claude_firstrun, "seed_global", seed)


class TestConcurrentWriter(Base):
    def other_claude_writes(self):
        d = json.loads(self.g.read_text())
        d["oauthAccount"] = {"email": "masik"}
        self.g.write_text(json.dumps(d))

    def test_write_between_read_and_write_is_kept(self):
        with self.seed_with(self.other_claude_writes):
            r = self.apply()
        self.assertEqual(r["problems"], [])
        g = json.loads(self.g.read_text())
        self.assertEqual(g.get("oauthAccount"), {"email": "masik"})
        self.assertTrue(g["hasCompletedOnboarding"])
        self.assertEqual(g["theme"], "light")

    def test_a_file_that_keeps_changing_is_left_alone_with_a_problem(self):
        n = [0]

        def churn():
            n[0] += 1
            self.g.write_text(json.dumps({"theme": "light", "n": n[0]}))
        with self.seed_with(churn, times=99):
            r = self.apply()
        self.assertTrue(any("közben" in p for p in r["problems"]), r)
        self.assertNotIn("hasCompletedOnboarding", json.loads(self.g.read_text()))


class TestFleetWritersAreSerialised(Base):
    def test_the_directory_lock_is_held_while_writing(self):
        held = []

        def probe():
            fd = os.open(self.home, os.O_RDONLY)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                held.append(False)
            except OSError as e:
                held.append(e.errno in (errno.EWOULDBLOCK, errno.EAGAIN))
            finally:
                os.close(fd)
        with self.seed_with(probe):
            self.apply()
        self.assertEqual(held, [True])


if __name__ == "__main__":
    unittest.main()
