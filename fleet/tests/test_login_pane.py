"""Lejárt login a pane-ben = PIROS auth-jel, okkal, és riasztás a reconcile-ból (restart nélkül).
Mérve 2026-11-19: a pane-ben „Login reached its time limit · Please run /login” állt, a transzkript-
alapú jel viszont csak a session.id-hez kötött transzkriptet nézi; ha az nincs, idegen, vagy a vizsgált
szeletben nincs assistant-rekord, a telepítéskori `claude auth status` bizonyíték 24 óráig „ok”-ot mond.
Production code: login_pane, authsig, signals, reconcile."""
from __future__ import annotations
import _hermetic  # noqa: F401  (első import: HOME → tmp)
import time
import unittest
from pathlib import Path
from unittest import mock

from fleet import authsig, login_pane, reconcile, signals
from fleet.claude_auth import proof_path

TIME_LIMIT = "\n".join([
    "⏺ Megnézem a jegyeket.",
    "> [Telegram inbound | Owner id=1 | chat=2 | msg=3]: szia",
    "  ⎿  Login reached its time limit · Please run /login",
    "",
    "────────────────────",
    "> ",
    "────────────────────",
    "  ⏵⏵ bypass permissions on"])
EXPIRED_OLD = "⏺ Login expired · Please run /login\n\n> \n"
HEALED = TIME_LIMIT + "\n⏺ Rendben, megvan.\n> \n"
QUOTED = "> miért írta, hogy Please run /login?\n"
OK = '{"type":"assistant","timestamp":"2026-11-19T17:35:29Z","message":{"model":"claude-opus-5","content":[]}}'
FAIL = ('{"type":"assistant","timestamp":"2026-11-19T18:35:30Z","error":"authentication_failed",'
        '"isApiErrorMessage":true,"message":{"model":"<synthetic>"}}')
ENTRY = {"agent": "probe-agent", "session": "probe-agent", "supervision": "systemd"}


class Read(unittest.TestCase):
    def test_both_wordings_are_read(self):
        self.assertEqual(login_pane.read(TIME_LIMIT), "Login reached its time limit · Please run /login")
        self.assertEqual(login_pane.read(EXPIRED_OLD), "Login expired · Please run /login")

    def test_later_assistant_output_means_healed(self):
        self.assertIsNone(login_pane.read(HEALED))

    def test_not_a_login_message(self):
        for t in (None, "", QUOTED, "⏺ kész\n> "):
            self.assertIsNone(login_pane.read(t))

    def test_only_the_bottom_counts(self):
        self.assertIsNone(login_pane.read(EXPIRED_OLD + "sor\n" * (login_pane.TAIL_LINES + 5)))


def _transcript(lines: list[str], sid: str = "s1") -> str:
    d = signals.claude_home(ENTRY) / "projects" / "-x"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{sid}.jsonl").write_text("\n".join(lines) + "\n")
    return sid


def _fresh_proof() -> None:
    p = proof_path(ENTRY, Path.home())
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(str(time.time()))


class Signal(unittest.TestCase):
    def auth(self, sid, pane_text):
        with mock.patch("fleet.pane.capture", return_value=pane_text):
            return signals._auth(ENTRY, sid)

    def test_pane_beats_the_install_proof_when_there_is_no_transcript(self):
        _fresh_proof()
        a = self.auth(None, TIME_LIMIT)
        self.assertEqual(a["state"], "expired")
        self.assertIn("Login reached its time limit", a["detail"])
        self.assertIn("fleet login probe-agent", a["detail"])

    def test_pane_beats_an_old_ok_in_the_transcript(self):
        a = self.auth(_transcript([OK], "s-old-ok"), TIME_LIMIT)
        self.assertEqual(a["state"], "expired")

    def test_healed_pane_leaves_the_transcript_verdict(self):
        self.assertEqual(self.auth(_transcript([OK], "s-ok"), HEALED)["state"], "ok")

    def test_transcript_expiry_names_fleet_login(self):
        a = self.auth(_transcript([OK, FAIL], "s-fail"), None)
        self.assertEqual(a["state"], "expired")
        self.assertIn("lejárt a Claude-login, futtasd: fleet login probe-agent", a["detail"])

    def test_unsupervised_agent_pane_is_not_read(self):
        with mock.patch("fleet.pane.capture", side_effect=AssertionError("nem olvashat")):
            signals._auth({**ENTRY, "supervision": "none"}, None)


class Decide(unittest.TestCase):
    def test_pane_expiry_is_named_with_reason_and_never_restarts(self):
        with mock.patch("fleet.pane.capture", return_value=TIME_LIMIT):
            auth = signals._auth(ENTRY, None)
        m = {"agent": "probe-agent", "session_id": None, "transcript_age_s": None, "pollers": [],
             "signals": {"process": {"state": "up", "detail": "", "data": {"pid": 1, "rss_mb": 300}},
                         "schedule": {"state": "armed", "detail": "", "data": {}},
                         "channel": {"state": "ok", "detail": "", "data": {}},
                         "rc": {"state": "connected", "detail": "", "data": {}}, "auth": auth}}
        acts = reconcile.decide({**ENTRY, "status": "active", "unit": "p.service"}, m, {"restarts": []},
                                unit_active=True, locked=False, now=1_700_000_000)
        self.assertEqual([a for a, _ in acts], ["noop"])          # a riasztás box-szintű (test_box_auth)
        self.assertIn("lejárt a Claude-login, futtasd: fleet login probe-agent", acts[0][1])


if __name__ == "__main__":
    unittest.main()
