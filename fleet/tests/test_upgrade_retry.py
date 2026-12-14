"""A box-upgrade által kihagyott (dolgozó) ágens nem marad örökre a régi uniton: a kihagyás
állapotfájlba kerül, és a reconcile a következő TÉTLEN körben befejezi — zár alatt, kereten belül,
boxonként kikapcsolhatóan. Előtte a `skipped-busy` ágenst semmi nem próbálta újra."""
from __future__ import annotations
import _hermetic  # noqa: F401  (első import: HOME → tmp, lásd tests/_hermetic.py)
import json
import os
import sys
import time
import unittest
from pathlib import Path

import pytest  # noqa: F401  (repo konvenció: unittest és pytest alatt is fut)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fleet.box_upgrade import run  # noqa: E402
from box_fixture import Box  # noqa: E402


def _idle(box: Box, agent: str) -> None:
    p = box.home / ".claude" / "projects" / "w" / f"sid-{agent}.jsonl"
    old = time.time() - 3600
    os.utime(p, (old, old))


class Retry(unittest.TestCase):
    def setUp(self):
        self.box = Box()
        b = self.box
        b.symlink_at("v1"); b.unit_as("a", "v1"); b.unit_as("b", "v1"); b.busy("a")
        self.assertEqual(run(b.ctx())["result"], "partial")
        self.lines: list[str] = []
        self.notes: list[tuple[str, str]] = []
        self.restarted: list[str] = []

    def tearDown(self):
        self.box.cleanup()

    def retry(self, **kw):
        from fleet import upgrade_retry
        b = self.box
        args = dict(now=time.time(), log=self.lines.append, make_ctx=lambda tag: b.ctx(tag),
                    may_restart=lambda e: True, restarted=lambda e: self.restarted.append(e["agent"]),
                    notify=lambda k, t: self.notes.append((k, t)))
        args.update(kw)
        upgrade_retry.retry(b.home, b.entries, **args)

    def pending(self) -> dict:
        p = self.box.home / ".config" / "fleet" / "state" / "upgrade-pending.json"
        return json.loads(p.read_text())["agents"] if p.exists() else {}

    def test_skipped_agent_is_recorded(self):
        self.assertEqual(list(self.pending()), ["a"])

    def test_still_busy_agent_waits(self):
        self.retry()
        self.assertNotIn("fleet[v2] install a", self.box.calls())
        self.assertEqual(list(self.pending()), ["a"])

    def test_skipped_agent_is_upgraded_in_the_next_idle_round(self):
        _idle(self.box, "a")
        self.retry()
        self.assertIn("fleet[v2] install a", self.box.calls())
        self.assertEqual(self.pending(), {})
        self.assertEqual(self.restarted, ["a"])
        self.assertEqual(self.notes, [])                       # siker: nincs Telegram, csak naplósor
        self.assertTrue(any("a:" in ln and "befejezve" in ln for ln in self.lines), self.lines)
        self.assertEqual(os.listdir(os.environ["FLEET_MAINTENANCE_DIR"]), [])   # a zár feloldva

    def test_no_budget_or_switched_off_means_no_restart(self):
        _idle(self.box, "a")
        self.retry(may_restart=lambda e: False)
        (self.box.home / ".config" / "fleet" / "upgrade-retry-off").write_text("")
        self.retry()
        self.assertNotIn("fleet[v2] install a", self.box.calls())
        self.assertEqual(list(self.pending()), ["a"])

    def test_failure_alerts_once_and_leaves_the_queue(self):
        _idle(self.box, "a")
        self.box.fail("v2-install-a")
        self.retry()
        self.assertEqual(len(self.notes), 1)
        self.assertIn("fleet box-upgrade --to v2 --only a", self.notes[0][1])
        self.assertEqual(self.pending(), {})


if __name__ == "__main__":
    unittest.main()
