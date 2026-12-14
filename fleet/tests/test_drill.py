"""`fleet drill`: szándékos, visszaállítható elrontás az élő flotta-check próbájához — CSAK a
DRILL-jelölővel ellátott, eldobható próbaágensen (soha nem éles ágensen, soha nem menedzseren),
alapból dry-run, nyugtával és visszaállítással."""
from __future__ import annotations
import _hermetic  # noqa: F401
import json
import os
import shutil
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pytest  # noqa: F401


class Base(unittest.TestCase):
    def setUp(self):
        from fleet import drill
        self.drill = drill
        self.home = Path(tempfile.mkdtemp(prefix="fleet-drill-"))
        self.sub = self.home / ".config" / "probe-drill" / "sub-etha"
        self.sub.mkdir(parents=True)
        (self.sub / "send.mjs").write_text("// send\n")
        self.repair = self.home / ".config" / "fleet" / "state" / "repair"
        self.repair.mkdir(parents=True)
        p = mock.patch.object(drill, "managed_agents", lambda: {"thufir"})
        p.start(); self.addCleanup(p.stop)

    def tearDown(self):
        os.chmod(self.repair, 0o755)
        shutil.rmtree(self.home)

    def mark(self, agent="probe-drill"):
        (self.home / ".config" / agent / "DRILL").write_text("eldobható próbaágens\n")


class Guards(Base):
    def test_unmarked_agent_is_refused(self):
        with self.assertRaises(self.drill.DrillRefused):
            self.drill.brk("send", "probe-drill", home=self.home, apply=True)
        self.assertTrue((self.sub / "send.mjs").exists())

    def test_a_manager_is_refused_even_when_marked(self):
        (self.home / ".config" / "thufir").mkdir(parents=True)
        self.mark("thufir")
        with self.assertRaises(self.drill.DrillRefused):
            self.drill.brk("send", "thufir", home=self.home, apply=True)

    def test_break_is_a_dry_run_by_default(self):
        self.mark()
        out = self.drill.brk("send", "probe-drill", home=self.home)
        self.assertFalse(out["applied"])
        self.assertTrue((self.sub / "send.mjs").exists())


class SendScenario(Base):
    def test_break_hides_send_and_restore_brings_it_back(self):
        self.mark()
        out = self.drill.brk("send", "probe-drill", home=self.home, apply=True)
        self.assertFalse((self.sub / "send.mjs").exists())
        self.assertTrue(Path(out["receipt"]).exists())
        self.assertEqual([d["id"] for d in self.drill.active(self.home)], [out["id"]])
        r = self.drill.restore(out["id"], home=self.home)
        self.assertEqual(r["result"], "restored")
        self.assertEqual((self.sub / "send.mjs").read_text(), "// send\n")
        self.assertEqual(self.drill.active(self.home), [])

    def test_restore_after_the_manager_repaired_it_only_cleans_up(self):
        self.mark()
        out = self.drill.brk("send", "probe-drill", home=self.home, apply=True)
        (self.sub / "send.mjs").write_text("// fresh from bridge install\n")   # a menedzser javított
        r = self.drill.restore(out["id"], home=self.home)
        self.assertEqual(r["result"], "already-repaired")
        self.assertEqual((self.sub / "send.mjs").read_text(), "// fresh from bridge install\n")
        self.assertEqual(list(self.sub.glob("send.mjs.drill-*")), [])

    def test_the_capability_probe_turns_red(self):
        from fleet import kepesseg
        self.mark()
        self.drill.brk("send", "probe-drill", home=self.home, apply=True)
        out = {"red": [], "unknown": [], "ok": []}
        kepesseg._send({"agent": "probe-drill"}, self.home, [], None, self.home, out)
        self.assertTrue(any(x.startswith("küldés: nincs telepítve") for x in out["red"]), out)


class RepairScenario(Base):
    def test_box_repair_probe_goes_red_and_restore_puts_the_mode_back(self):
        before = stat.S_IMODE(self.repair.stat().st_mode)
        out = self.drill.brk("repair", None, home=self.home, apply=True, box_ok=True)
        self.assertFalse(os.access(self.repair, os.W_OK) and os.geteuid() != 0)
        self.drill.restore(out["id"], home=self.home)
        self.assertEqual(stat.S_IMODE(self.repair.stat().st_mode), before)

    def test_break_only_takes_write_away_never_widens_access(self):
        os.chmod(self.repair, 0o700)
        out = self.drill.brk("repair", None, home=self.home, apply=True, box_ok=True)
        self.assertEqual(stat.S_IMODE(self.repair.stat().st_mode), 0o500)
        self.drill.restore(out["id"], home=self.home)

    def test_box_scenario_needs_the_explicit_box_flag(self):
        with self.assertRaises(self.drill.DrillRefused):
            self.drill.brk("repair", None, home=self.home, apply=True)


class Receipt(Base):
    def test_receipt_names_scenario_target_and_undo(self):
        self.mark()
        out = self.drill.brk("send", "probe-drill", home=self.home, apply=True)
        rec = json.loads(Path(out["receipt"]).read_text())
        self.assertEqual((rec["scenario"], rec["target"]), ("send", "probe-drill"))
        self.assertIn("fleet drill restore", rec["restore_cmd"])


class Cli(unittest.TestCase):
    def test_break_through_the_real_cli_is_a_dry_run_and_refuses_unmarked(self):
        import subprocess, sys
        home = Path(tempfile.mkdtemp(prefix="fleet-drill-cli-"))
        try:
            env = {**os.environ, "HOME": str(home), "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}
            r = subprocess.run([sys.executable, "-m", "fleet.cli", "drill", "break", "send", "live-agent", "--apply"],
                               capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn("DRILL", r.stdout)
            r = subprocess.run([sys.executable, "-m", "fleet.cli", "drill", "status"], capture_output=True, text=True, env=env)
            self.assertIn("nincs aktív próba", r.stdout)
        finally:
            shutil.rmtree(home)


if __name__ == "__main__":
    unittest.main()
