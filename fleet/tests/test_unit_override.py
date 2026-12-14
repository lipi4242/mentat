"""Egy kézi drop-in, ami felülírja a unit ExecStart-ját, csendben semlegesíti a fleet által renderelt
launchert: a box-upgrade „unit változik → install + újraindítás”-t ír, újraindít — és a régi parancs fut
tovább. 2026-12-09: az onokert-release-agent `20-telegram-env.conf`-ja ilyen. A box-upgrade terve és a
doctor ezt mostantól kimondja."""
from __future__ import annotations
import _hermetic  # noqa: F401  (első import: HOME → tmp)
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import pytest  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

OVERRIDE = "[Service]\nExecStart=\nExecStart=/usr/bin/tmux new-session -d -s x /bin/sh -c 'régi parancs'\n"


class Detect(unittest.TestCase):
    def setUp(self):
        self.units = Path(tempfile.mkdtemp(prefix="fleet-units-"))
        (self.units / "x.service.d").mkdir()
        (self.units / "x.service.d" / "10-session-gate.conf").write_text("[Service]\nExecStartPre=-/gate x\n")

    def tearDown(self):
        shutil.rmtree(self.units)

    def test_execstart_override_is_named(self):
        from fleet import unit_override
        (self.units / "x.service.d" / "20-telegram-env.conf").write_text(OVERRIDE)
        self.assertEqual(unit_override.exec_overrides("x.service", self.units), ["20-telegram-env.conf"])
        w = unit_override.warnings_for({"agent": "x", "unit": "x.service"}, unit_dir=self.units)
        self.assertEqual(len(w), 1)
        self.assertIn("20-telegram-env.conf", w[0])
        self.assertIn("ExecStart", w[0])

    def test_other_dropins_and_the_session_gate_are_fine(self):
        from fleet import unit_override
        (self.units / "x.service.d" / "20-transcript-kuszob.conf").write_text("[Service]\nEnvironment=FOO=1\n")
        (self.units / "x.service.d" / "30-pre.conf").write_text("[Service]\nExecStartPre=/bin/true\n")
        self.assertEqual(unit_override.exec_overrides("x.service", self.units), [])
        self.assertEqual(unit_override.warnings_for({"agent": "x", "unit": "x.service"}, unit_dir=self.units), [])


class BoxUpgradePlan(unittest.TestCase):
    def setUp(self):
        from box_fixture import Box
        self.box = Box()

    def tearDown(self):
        self.box.cleanup()

    def test_the_plan_says_the_new_unit_will_not_take_effect(self):
        from fleet.box_upgrade import run
        b = self.box
        b.symlink_at("v1"); b.unit_as("a", "v1"); b.unit_as("b", "v1")
        d = b.units / "a.service.d"
        d.mkdir(parents=True, exist_ok=True)
        (d / "20-telegram-env.conf").write_text(OVERRIDE)
        run(b.ctx())
        hits = [ln for ln in b.out if "20-telegram-env.conf" in ln]
        self.assertTrue(hits, b.out)
        self.assertIn("nem hat", hits[0])


if __name__ == "__main__":
    unittest.main()
