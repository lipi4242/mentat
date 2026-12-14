"""Az install-tranzakció MINDEN kivételnél visszaáll, és a parancsoknak
időkorlátjuk van.

Élesben: egy hiányos registry-bejegyzés KeyError-ja a tranzakción kívül
szállt el — a félig írt unit-fájlok maradtak, a visszaállítás nem futott. Egy
beragadó systemctl pedig az egész telepítést (és a box-upgrade-et) megakasztotta.
"""
from __future__ import annotations
import _hermetic  # noqa: F401  (első import: HOME → tmp, lásd tests/_hermetic.py)
import sys
import unittest
from pathlib import Path
from unittest import mock

import pytest  # noqa: F401  (repo konvenció: unittest és pytest alatt is fut)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fleet import install_flow  # noqa: E402
from fleet.txn import StepFailed  # noqa: E402
from test_install_txn import Base  # noqa: E402

OLD = "[Unit]\nDescription=régi\n"


class TestAnyExceptionRollsBack(Base):
    def _boom(self, exc):
        def raiser(t, **kw):
            t.write(self.ud / "fleet-reconcile.timer", "[Timer]\nfélig\n")
            raise exc
        return mock.patch.object(install_flow, "ensure_supervision", raiser)

    def test_keyerror_in_supervision_restores_unit_and_leaves_agent_alone(self):
        (self.ud / "probe.service").write_text(OLD)
        self.fb.set_active("probe.service")
        with self._boom(KeyError("tick_period_s")):
            r = self.install()
        self.assertEqual(r["status"], "failed")
        self.assertEqual((self.ud / "probe.service").read_text(), OLD)
        self.assertFalse((self.ud / "fleet-reconcile.timer").exists())
        self.assertNotIn("systemctl --user restart probe.service", self.fb.calls())
        self.assertNotIn("systemctl --user stop probe.service", self.fb.calls())
        self.assertTrue(any("KeyError" in p for p in r["problems"]), r["problems"])

    def test_keyboard_interrupt_rolls_back_then_propagates(self):
        (self.ud / "probe.service").write_text(OLD)
        self.fb.set_active("probe.service")
        with self._boom(KeyboardInterrupt()), self.assertRaises(KeyboardInterrupt):
            self.install()
        self.assertEqual((self.ud / "probe.service").read_text(), OLD)
        self.assertFalse((self.ud / "fleet-reconcile.timer").exists())

    def test_timeout_expired_rolls_back(self):
        import subprocess
        (self.ud / "probe.service").write_text(OLD)
        with self._boom(subprocess.TimeoutExpired(["systemctl"], 1)):
            r = self.install()
        self.assertEqual(r["status"], "failed")
        self.assertEqual((self.ud / "probe.service").read_text(), OLD)

    def test_failing_diagnostics_do_not_skip_rollback(self):
        (self.ud / "probe.service").write_text(OLD)
        with self._boom(StepFailed("x")), \
                mock.patch.object(install_flow, "journal_tail", side_effect=RuntimeError("journal")):
            r = self.install()
        self.assertEqual(r["status"], "failed")
        self.assertEqual((self.ud / "probe.service").read_text(), OLD)


if __name__ == "__main__":
    unittest.main()
