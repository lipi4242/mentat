"""A box kiadás-lemaradása N óra után EGY riasztás boxonként, ritmus szerinti ismétléssel és
gyógyulás-üzenettel. Előtte a lemaradás csak a doctorban és a központi jelentés egy mezőjében látszott."""
from __future__ import annotations
import _hermetic  # noqa: F401  (első import: HOME → tmp)
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fleet import alerts  # noqa: E402

T0 = 1_800_000_000.0
H = 3600.0
LAG = ("a box checkoutja (v0.5.1) régebbi a legújabb kiadásnál (v0.8.0) — frissítés: "
       "`fleet box-upgrade --to v0.8.0 --dry-run`, utána élesben", None, None)  # bump:keep — teszt-fixtúra, nem kiadás-pin
UNKNOWN = (None, "kiadás-lemaradás: a publikus repó tagjei most nem olvashatók — nem mérhető", None)
FRESH = (None, None, "kiadás: v0.8.0 (legújabb publikált: v0.8.0)")


class LagAlert(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="fleet-lag-"))
        self.home = self.d / "home"
        self.home.mkdir()
        for p in (mock.patch.object(alerts, "ALERTS_PATH", self.d / "alerts.json"),
                  mock.patch.object(alerts, "UNDELIVERED", self.d / "undelivered.jsonl")):
            p.start(); self.addCleanup(p.stop)
        self.lines: list[str] = []

    def tearDown(self):
        import shutil
        shutil.rmtree(self.d)

    def run_at(self, now, result, pending=None):
        from fleet import release_lag_alert
        if pending is not None:
            p = self.home / ".config" / "fleet" / "state" / "upgrade-pending.json"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"tag": "v0.8.0", "agents": pending}))
        release_lag_alert.run("box1", home=self.home, now=now, log=self.lines.append,
                              check=lambda home, now=None: result, env=None)

    def records(self) -> dict:
        try:
            return json.loads((self.d / "alerts.json").read_text())
        except OSError:
            return {}

    def undelivered(self) -> list[str]:
        p = self.d / "undelivered.jsonl"
        return [json.loads(x)["text"] for x in p.read_text().splitlines()] if p.exists() else []

    def test_lag_older_than_n_hours_writes_one_alert_record(self):
        self.run_at(T0, LAG)
        self.assertEqual(self.records(), {})                      # friss lemaradás: még csend
        self.run_at(T0 + 25 * H, LAG)
        keys = [k for k in self.records() if k.startswith("release-lag:box1:")]
        self.assertEqual(len(keys), 1, self.records())
        text = self.undelivered()[-1]
        self.assertIn("box1", text)
        self.assertIn("v0.8.0", text)
        self.assertIn("fleet box-upgrade --to v0.8.0", text)  # bump:keep

    def test_repeats_only_on_rhythm_not_every_round(self):
        self.run_at(T0, LAG)
        for i in range(30):                                       # 5 percenként, két és fél órán át
            self.run_at(T0 + 25 * H + i * 300, LAG)
        self.assertEqual(len(self.undelivered()), 1)
        self.run_at(T0 + 25 * H + 4 * 86400, LAG)                  # a ritmus (3 nap) után egyszer újra
        self.assertEqual(len(self.undelivered()), 2)

    def test_unmeasurable_round_neither_heals_nor_restarts_the_clock(self):
        self.run_at(T0, LAG)
        self.run_at(T0 + 10 * H, UNKNOWN)
        self.run_at(T0 + 25 * H, LAG)
        self.assertEqual(len(self.undelivered()), 1)

    def test_healing_is_reported_once_and_only_after_an_alert(self):
        self.run_at(T0, LAG)
        self.run_at(T0 + H, FRESH)                                  # riasztás előtt gyógyult: néma
        self.assertEqual(self.undelivered(), [])
        self.run_at(T0 + 2 * H, LAG)
        self.run_at(T0 + 30 * H, LAG)
        self.run_at(T0 + 31 * H, FRESH)
        self.run_at(T0 + 32 * H, FRESH)
        texts = self.undelivered()
        self.assertEqual(len(texts), 2, texts)
        self.assertIn("új Mentaton", texts[1])

    def test_agent_left_behind_by_the_upgrade_counts_as_lag(self):
        self.run_at(T0, FRESH, pending={"a": T0 - 30 * H})
        texts = self.undelivered()
        self.assertEqual(len(texts), 1)
        self.assertIn("a", texts[0])
        self.assertIn("--only a", texts[0])


class Wiring(unittest.TestCase):
    def test_reconcile_act_round_runs_the_box_followup(self):
        from fleet import box_followup, capabilities, kepesseg_riaszt, reconcile
        with mock.patch.object(reconcile, "reconcile", return_value={"mode": "ACT", "lines": []}), \
             mock.patch.object(sys, "argv", ["reconcile"]), \
             mock.patch.object(capabilities, "collect_if_due", return_value=False), \
             mock.patch.object(kepesseg_riaszt, "sweep", return_value=[]), \
             mock.patch.object(box_followup, "sweep", return_value=["box-utómunka"]) as sw, \
             mock.patch("builtins.print"):
            reconcile.main()
        sw.assert_called_once()


if __name__ == "__main__":
    unittest.main()
