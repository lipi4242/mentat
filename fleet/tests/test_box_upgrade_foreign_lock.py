"""`fleet box-upgrade` nem írja felül és nem törli az idegen karbantartási zárat
(pl. kivezetett ágens), és nem indítja újra a zárolt ágenst.
"""
from __future__ import annotations
import _hermetic  # noqa: F401  (első import: HOME → tmp, lásd tests/_hermetic.py)
import os
import sys
import unittest
from pathlib import Path

import pytest  # noqa: F401  (repo konvenció: unittest és pytest alatt is fut)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fleet import maintenance  # noqa: E402
from fleet.box_upgrade import run  # noqa: E402
from box_fixture import Box  # noqa: E402


class TestForeignLock(unittest.TestCase):
    def setUp(self):
        self.box = Box()

    def tearDown(self):
        self.box.cleanup()

    def test_foreign_lock_survives_and_agent_is_not_restarted(self):
        b = self.box
        b.symlink_at("v1"); b.unit_as("a", "v1"); b.unit_as("b", "v1")
        maintenance.lock("a", 24 * 60)   # a másik folyamat (retire) zára
        before = maintenance.content("a")
        c = b.ctx()
        r = run(c)
        self.assertEqual(r["result"], "partial")   # a locked agent stayed on v1: not "ok" (exit 3)
        self.assertEqual({x["agent"]: x["result"] for x in c.agents}, {"a": "skipped-locked", "b": "ok"})
        self.assertNotIn("fleet[v2] install a", b.calls())
        self.assertEqual(maintenance.content("a"), before)

    def test_summary_names_the_skipped_agents_and_why(self):
        b = self.box
        b.symlink_at("v1"); b.unit_as("a", "v1"); b.unit_as("b", "v1")
        maintenance.lock("a", 24 * 60)
        b.busy("b")
        run(b.ctx())
        out = "\n".join(b.out)
        self.assertIn("box-upgrade → v2: RÉSZBEN KÉSZ (ágens kihagyva", out)
        self.assertIn("kihagyva: a — karbantartási zár", out)
        self.assertIn("fleet box-upgrade --to v2 --only a", out)
        self.assertIn("kihagyva: b — dolgozik", out)

    def test_own_lock_is_released_after_upgrade(self):
        b = self.box
        b.symlink_at("v1"); b.unit_as("a", "v1"); b.unit_as("b", "v1")
        run(b.ctx())
        self.assertEqual(os.listdir(os.environ["FLEET_MAINTENANCE_DIR"]), [])
