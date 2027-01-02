"""Egy unitnév vagy környezeti érték nem csempészhet sort vagy útvonalat a systemd unitba."""
from __future__ import annotations
import _hermetic  # noqa: F401  (első import: HOME → tmp, lásd tests/_hermetic.py)
import sys
import tempfile
import unittest
from pathlib import Path

import pytest  # noqa: F401  (repo konvenció: unittest és pytest alatt is fut)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fleet import bridge, names, tick_schedule  # noqa: E402

EVIL = "a.service\nExecStartPre=/bin/x"


class TestUnitInjection(unittest.TestCase):
    def test_names_reject_newline_and_path_in_both_units(self):
        self.assertTrue(names.name_findings({"agent": "a", "unit": EVIL}))
        self.assertTrue(names.name_findings({"agent": "a", "unit": "a.service", "bridge": {"unit": "../../x.service"}}))
        self.assertEqual(names.name_findings({"agent": "a", "unit": "a.service",
                                              "bridge": {"unit": "a-telegram-bridge.service"}}), [])

    def test_render_unit_rejects_newline(self):
        with self.assertRaises(ValueError):
            bridge.render_unit({"agent": "a", "unit": EVIL}, env_file="e", state_dir="s",
                               template="After=@@UNIT_AFTER@@ @@AGENT@@ @@ENV_FILE@@ @@STATE_DIR@@")

    def test_install_bridge_rejects_path_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            units, dest = Path(d) / "units", Path(d) / "cfg"
            with self.assertRaises(ValueError):
                bridge.install_bridge({"agent": "a", "unit": "a.service", "bridge": {"unit": "../../../x.service"}},
                                      dest_root=dest, unit_dir=units, run=lambda *a, **k: None)
            self.assertFalse(units.exists())
            self.assertFalse(dest.exists())
            self.assertFalse((Path(d) / "x.service").exists())

    def test_install_bridge_rejects_a_newline_in_the_env_file(self):
        with tempfile.TemporaryDirectory() as d:
            e = {"agent": "a", "session": "a", "rc_name": "a", "workdir": "/home/u/a", "unit": "a.service", "env_file": "a.env",
                 "bridge": {"env_file": "x.env\nExecStartPre=/bin/x"}}
            with self.assertRaisesRegex(ValueError, "env_file"):
                bridge.install_bridge(e, dest_root=Path(d) / "cfg", unit_dir=Path(d) / "units", run=lambda *a, **k: None)
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_tick_value_with_newline_is_rejected(self):
        with self.assertRaises(ValueError):
            tick_schedule._from_engine({"plugins": ["a\nExecStartPre=x"]}, Path(tempfile.gettempdir()))
        self.assertIn('Environment="ANYTIME_PLUGINS=a,b"',
                      tick_schedule._from_engine({"plugins": ["a", "b"]}, Path(tempfile.gettempdir())))


if __name__ == "__main__":
    unittest.main()
