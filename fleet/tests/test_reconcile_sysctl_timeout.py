"""A reconcile systemctl-hívásai időkorláttal futnak.

Egy beragadó `systemctl --user` (lógó D-Bus, haldokló user-manager) eddig az egész
reconcile-kört megakasztotta: a timer következő futása a zár miatt kimaradt, és egyik
ágensre sem jutott ellenőrzés. Most a beragadó hívás időtúllépéssel ugyanúgy végződik,
mint egy bukott hívás: a `_sysctl` nem-nulla kódot ad, az `_unit_active` „nem mérhető”-t.
"""
from __future__ import annotations
import _hermetic  # noqa: F401  (első import: HOME → tmp, lásd tests/_hermetic.py)
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import pytest  # noqa: F401  (repo konvenció: unittest és pytest alatt is fut)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fleet import reconcile  # noqa: E402


class HangingSystemctl(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        fake = Path(self.d.name) / "systemctl"
        fake.write_text("#!/bin/sh\nsleep 5\necho active\nexit 0\n")
        fake.chmod(0o755)
        p = mock.patch.dict(os.environ, {"PATH": f"{self.d.name}:{os.environ.get('PATH', '')}"})
        p.start()
        self.addCleanup(p.stop)
        from fleet import reconcile_sys
        for name in ("ACTION_TIMEOUT_S", "QUERY_TIMEOUT_S"):
            p = mock.patch.object(reconcile_sys, name, 0.3)
            p.start()
            self.addCleanup(p.stop)

    def test_a_hanging_action_is_a_failed_call(self):
        t0 = time.monotonic()
        rc = reconcile._sysctl("restart", "probe.service")
        self.assertLess(time.monotonic() - t0, 3)
        self.assertNotEqual(rc, 0)

    def test_a_hanging_is_active_is_unmeasurable(self):
        t0 = time.monotonic()
        got = reconcile._unit_active("probe.service")
        self.assertLess(time.monotonic() - t0, 3)
        self.assertIsNone(got)



class Defaults(unittest.TestCase):
    def test_the_defaults_are_bounded(self):
        from fleet import reconcile_sys
        self.assertTrue(0 < reconcile_sys.QUERY_TIMEOUT_S <= reconcile_sys.ACTION_TIMEOUT_S <= 300)


if __name__ == "__main__":
    unittest.main()
