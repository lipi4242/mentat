"""PENDING telepítés: a mentett unit megmarad, és a bukó utó-postcheck előbb arra áll vissza.

Élesben: egy `fleet install` PENDING-gel zárult (fut, de a postcheck még nem dőlt el), a
tranzakció mentése elveszett. Amikor a reconcile később bukónak ítélte, csak karanténozni
tudott: a régi, működő unit nem jött vissza. Most a telepítés az ágens saját unitjának
(unit-fájl + drop-in) régi tartalmát a reconcile állapotkönyvtárába menti, és az első
bukott utó-postcheck EGYSZER visszaállítja és újraindítja, riasztással, mielőtt a
karantén-számláló lépne.
"""
from __future__ import annotations
import _hermetic  # noqa: F401  (első import: HOME → tmp, lásd tests/_hermetic.py)
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pytest  # noqa: F401  (repo konvenció: unittest és pytest alatt is fut)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fleet import alerts, reconcile  # noqa: E402
from test_install_txn import Base, pc, _entry  # noqa: E402

OLD = "[Unit]\nDescription=régi\n"
NEW = "[Unit]\nDescription=új\n"


class TestInstallKeepsTheBackup(Base):
    def test_pending_install_hands_the_old_unit_to_the_reconcile(self):
        (self.ud / "probe.service").write_text(OLD)
        with mock.patch.object(reconcile, "STATE_DIR", Path(self.tmp.name) / "state"):
            r = self.install(postcheck_fn=pc("pending", pending=["még nincs tick"]))
            p = Path(self.tmp.name) / "state" / "probe.install-backup.json"
            self.assertEqual(r["status"], "pending")
            files = json.loads(p.read_text())["files"]
        self.assertEqual(files.get(str(self.ud / "probe.service")), OLD)
        # csak az ágens saját unitja: a felügyeleti unitokat a reconcile nem írja vissza
        self.assertFalse([f for f in files if "fleet-reconcile" in f], files)


class TestReconcileRestoresBeforeQuarantine(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.d, ignore_errors=True))
        self.unit = self.d / "units" / "probe.service"
        self.unit.parent.mkdir()
        self.unit.write_text(NEW)
        self.calls, self.sent = [], []
        for p in (mock.patch.object(reconcile, "STATE_DIR", self.d / "state"),
                  mock.patch.object(alerts, "alert", lambda key, msg, **kw: self.sent.append(key) or "ok")):
            p.start()
            self.addCleanup(p.stop)
        st = reconcile.load_state("probe")
        st["pending_postcheck"] = {"restart_at": 1.0}
        reconcile.save_state("probe", st)
        from fleet import install_backup
        install_backup.save("probe", {str(self.unit): OLD}, reconcile.STATE_DIR, now=1.0)

    def fail(self):
        st = reconcile.load_state("probe")
        reconcile._record_postcheck(_entry(), st, {"status": reconcile.FAILED, "problems": ["x"]},
                                    log=lambda m: None, sysctl=lambda *a: self.calls.append(a) or 0)
        return reconcile.load_state("probe")

    def test_first_failed_postcheck_restores_the_saved_unit_and_alerts(self):
        st = self.fail()
        self.assertEqual(self.unit.read_text(), OLD)
        self.assertIn(("daemon-reload",), self.calls)
        self.assertIn(("restart", "probe.service"), self.calls)
        self.assertFalse(st["quarantined"])
        self.assertEqual(st["failed_postchecks"], 0)
        self.assertTrue(st["pending_postcheck"], "a visszaállított unit postcheckje is lefut")
        self.assertTrue(any(k.startswith("install-rollback:probe") for k in self.sent), self.sent)

    def test_restore_happens_once_then_the_usual_quarantine(self):
        self.fail()
        self.unit.write_text(NEW)   # ha még egyszer visszaállna, ez eltűnne
        for _ in range(reconcile.QUARANTINE_AFTER):
            st = self.fail()
        self.assertTrue(st["quarantined"])
        self.assertEqual(self.unit.read_text(), NEW)

    def test_ok_postcheck_drops_the_backup(self):
        st = reconcile.load_state("probe")
        with mock.patch.object(alerts, "clear", lambda *a: None):
            reconcile._record_postcheck(_entry(), st, {"status": reconcile.OK}, log=lambda m: None)
        self.fail()
        self.assertEqual(self.unit.read_text(), NEW)


if __name__ == "__main__":
    unittest.main()
