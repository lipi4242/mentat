"""Box-szintű login-jel: fiókonként egy ítélet, egy riasztás, gyógyulás-jelzés, és előrejelzés a
credential `refreshTokenExpiresAt` mezőjéből — bejövő üzenet nélkül is.

Előtte: a lejárat csak az első elbukott üzenet után látszott (tétlen ágensnél sosem), és egy box
közös fiókján minden ágens külön riasztott."""
from __future__ import annotations
import _hermetic  # noqa: F401  (első import: HOME → tmp)
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
os.environ.setdefault("FLEET_MAINTENANCE_DIR", tempfile.mkdtemp(prefix="fleet-test-locks-"))

from fleet import reconcile, registry  # noqa: E402

NOW = 1_800_000_000.0
DAY = 86400.0
SECRET = "fake-cred-value-never-printed"


def _e(name: str, account: str | None = None) -> dict:
    return registry.normalize({"agent": name, "rc_name": name, "workdir": f"/nonexistent/{name}",
                               "host": "box1", "unit": f"{name}.service", "claude_account": account,
                               "proactive": False})


def _m(name: str, auth_state: str = "unknown", since: float = 0.0) -> dict:
    return {"agent": name, "session_id": None, "transcript_age_s": None, "pollers": [],
            "signals": {"process": {"state": "up", "detail": "", "data": {"pid": 1, "rss_mb": 100, "started_s": NOW - 9000}},
                        "schedule": {"state": "armed", "detail": "", "data": {}},
                        "channel": {"state": "ok", "detail": "", "data": {}},
                        "rc": {"state": "connected", "detail": "", "data": {}},
                        "auth": {"state": auth_state, "detail": "Login expired", "data": {"since_s": since}}}}


def _cred(home: Path, refresh_exp_s: float | None, account: str = "shared", login: bool = True) -> None:
    d = home / (".claude" if account == "shared" else f".claude-{account}")
    d.mkdir(parents=True, exist_ok=True)
    oauth = {"accessToken": SECRET, "refreshToken": SECRET, "expiresAt": int((NOW + 3600) * 1000)}
    if refresh_exp_s is not None:
        oauth["refreshTokenExpiresAt"] = int(refresh_exp_s * 1000)
    (d / ".credentials.json").write_text(json.dumps({"claudeAiOauth": oauth} if login else {}))


class Round(unittest.TestCase):
    """A TERMELŐ reconcile-kör, ACT módban; a riasztás-küldés rögzítve, minden más valódi."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="fleet-boxauth-"))
        self.home = self.d / "home"
        self.home.mkdir()
        self.sent: list[tuple[str, str]] = []
        self.orig = (reconcile.STATE_DIR, reconcile.LOCK_PATH, reconcile.controller_is_us,
                     reconcile.local_host, reconcile.alerts.alert, reconcile.alerts.clear, os.environ.get("HOME"))
        reconcile.STATE_DIR = self.d / "state"; reconcile.LOCK_PATH = self.d / "lock"
        reconcile.controller_is_us = lambda: True
        reconcile.local_host = lambda: "box1"
        self.cleared: list[str] = []
        reconcile.alerts.alert = lambda key, text, **k: self.sent.append((key, text)) or "sent-agent"
        reconcile.alerts.clear = lambda prefix, **k: self.cleared.append(prefix)
        os.environ["HOME"] = str(self.home)

    def tearDown(self):
        (reconcile.STATE_DIR, reconcile.LOCK_PATH, reconcile.controller_is_us, reconcile.local_host,
         reconcile.alerts.alert, reconcile.alerts.clear, home) = self.orig
        os.environ["HOME"] = home
        import shutil
        shutil.rmtree(self.d)

    def run_round(self, agents, measures, now=NOW, observe=False):
        by = {m["agent"]: m for m in measures}
        return reconcile.reconcile(agents=agents, now=now, observe=observe, procs=None,
                                   measure=lambda e: json.loads(json.dumps(by[e["agent"]])),
                                   unit_active=lambda u: True, oom_sweep=lambda: {"protected": 0, "oom_failed": 0})

    def auth_alerts(self):
        return [(k, t) for k, t in self.sent if "auth" in k]

    def test_four_agents_on_one_account_get_a_single_alert(self):
        names = ["a1", "a2", "a3", "a4"]
        self.run_round([_e(n) for n in names], [_m(n, "expired", NOW - 600 - i) for i, n in enumerate(names)])
        got = self.auth_alerts()
        self.assertEqual(len(got), 1, got)
        key, text = got[0]
        self.assertIn("box1", text)
        self.assertIn("shared", text)
        self.assertIn("fleet login a1", text)
        for n in names:
            self.assertIn(n, text)
        self.run_round([_e(n) for n in names], [_m(n, "expired", NOW - 600) for n in names], now=NOW + 300)
        self.assertEqual(len({k for k, _ in self.auth_alerts()}), 1)   # a következő kör ugyanaz az epizód

    def test_expired_credential_with_empty_transcript_is_expired(self):
        _cred(self.home, NOW - 2 * 3600)
        r = self.run_round([_e("idle")], [_m("idle", "unknown")])
        got = self.auth_alerts()
        self.assertEqual(len(got), 1, r["lines"])
        self.assertIn("Lejárt a belépés", got[0][1])
        self.assertTrue(any("auth[shared]: expired" in ln for ln in r["lines"]), r["lines"])

    def test_logged_out_credential_is_expired(self):
        _cred(self.home, None, login=False)
        self.run_round([_e("idle")], [_m("idle", "unknown")])
        self.assertEqual(len(self.auth_alerts()), 1)

    def test_expiry_within_warn_days_warns_with_date_and_command(self):
        _cred(self.home, NOW + 2 * DAY)
        self.run_round([_e("b1"), _e("b2")], [_m("b1", "ok"), _m("b2", "ok")])
        got = self.auth_alerts()
        self.assertEqual(len(got), 1)
        self.assertIn("lejár", got[0][1])
        self.assertIn("fleet login b1", got[0][1])
        self.assertNotIn(SECRET, got[0][1])

    def test_far_expiry_is_quiet(self):
        _cred(self.home, NOW + 9 * DAY)
        r = self.run_round([_e("b1")], [_m("b1", "ok")])
        self.assertEqual(self.auth_alerts(), [])
        self.assertTrue(any("auth[shared]: ok" in ln for ln in r["lines"]), r["lines"])
        self.assertFalse(any(SECRET in ln for ln in r["lines"]))

    def test_healing_is_reported_once(self):
        self.run_round([_e("a1")], [_m("a1", "expired", NOW - 60)])
        self.run_round([_e("a1")], [_m("a1", "ok")], now=NOW + 300)
        healed = [t for k, t in self.auth_alerts() if ":healed:" in k]
        self.assertEqual(len(healed), 1)
        self.assertIn("Rendben a belépés", healed[0])
        self.run_round([_e("a1")], [_m("a1", "ok")], now=NOW + 600)
        self.assertEqual(len([k for k, _ in self.auth_alerts() if ":healed:" in k]), 1)

    def test_accounts_are_judged_separately(self):
        _cred(self.home, NOW + 30 * DAY, account="team")
        self.run_round([_e("a1"), _e("t1", "team")], [_m("a1", "expired", NOW - 60), _m("t1", "ok")])
        got = self.auth_alerts()
        self.assertEqual(len(got), 1)
        self.assertIn("shared", got[0][1])

    def test_dormant_agents_old_transcript_does_not_count(self):
        dormant = {**_e("old"), "status": "dormant"}
        self.run_round([dormant, _e("a1")], [_m("old", "expired", NOW - 9 * DAY), _m("a1", "ok")])
        self.assertEqual(self.auth_alerts(), [])

    def test_credential_rewritten_after_the_failure_supersedes_an_idle_agents_old_error(self):
        _cred(self.home, NOW + 20 * DAY)
        written = (self.home / ".claude" / ".credentials.json").stat().st_mtime
        self.run_round([_e("idle"), _e("a1")], [_m("idle", "expired", written - 3600), _m("a1", "ok")])
        self.assertEqual(self.auth_alerts(), [])
        self.run_round([_e("idle")], [_m("idle", "expired", written + 60)])   # a frissítés UTÁNI hiba számít
        self.assertEqual(len(self.auth_alerts()), 1)

    def test_pane_login_line_is_superseded_by_a_credential_written_after_it_was_first_seen(self):
        pane = _m("idle", "expired", 0)
        pane["signals"]["auth"]["data"] = {"source": "pane"}
        _cred(self.home, NOW + 20 * DAY)
        cred = self.home / ".claude" / ".credentials.json"
        os.utime(cred, (NOW - 60, NOW - 60))                    # a credential a sor ELŐTT íródott
        self.run_round([_e("idle")], [pane])
        self.assertEqual(len(self.auth_alerts()), 1)           # a pane-sor számít
        os.utime(cred, (NOW + 200, NOW + 200))                  # fleet login: a sor észlelése UTÁN
        self.run_round([_e("idle")], [pane], now=NOW + 300)
        self.assertEqual([k for k, _ in self.auth_alerts() if ":healed:" in k], [f"auth-box:box1:shared:healed:{int(NOW)}"])

    def test_observe_mode_does_not_alert(self):
        _cred(self.home, NOW - 60)
        self.run_round([_e("a1")], [_m("a1", "unknown")], observe=True)
        self.assertEqual(self.auth_alerts(), [])


if __name__ == "__main__":
    unittest.main()
