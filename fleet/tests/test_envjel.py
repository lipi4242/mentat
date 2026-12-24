"""nemakad-jel a doctorban (CISO 10-24): ha a futó claude környezetéből hiányzik a
FLEET_AGENT/THUFIR_AGENT/MENTAT_HEADLESS, az probléma; olvashatatlan environ = nem mérhető;
az értékek (tokenek) soha nem kerülnek a jelentésbe. Production code: envjel, doctor.
"""
from __future__ import annotations
import _hermetic  # noqa: F401  (első import: HOME → tmp)
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
os.environ.setdefault("FLEET_MAINTENANCE_DIR", tempfile.mkdtemp(prefix="fleet-test-locks-"))

from fleet import doctor, envjel  # noqa: E402
from test_truthful_health import _entry, _m  # noqa: E402
from test_hook_fail_open_n123 import KW  # noqa: E402

TOKEN = "sk-ant-oat01-TITKOS"


def fake_proc(pid, raw):
    d = Path(tempfile.mkdtemp())
    (d / str(pid)).mkdir()
    (d / str(pid) / "environ").write_bytes(raw)
    return d


class EnvJel(unittest.TestCase):
    def test_nevek_ertek_nelkul(self):
        raw = b"PATH=/bin\0CLAUDE_CODE_OAUTH_TOKEN=" + TOKEN.encode() + b"\0FLEET_AGENT=rili\0URES=\0\xff\xfe=x\0"
        names = envjel.env_names(raw)
        self.assertIn("FLEET_AGENT", names)
        self.assertNotIn("URES", names)  # üres érték nem jel
        self.assertFalse(any(TOKEN in n for n in names))

    def test_itelet(self):
        for jel in envjel.JELEK:
            self.assertEqual(envjel.verdict({"PATH", jel}), (None, None), jel)
        prob, unk = envjel.verdict({"PATH", "CLAUDE_CODE_OAUTH_TOKEN"})
        self.assertIn("MENTAT_HEADLESS=1", prob)
        self.assertIsNone(unk)
        self.assertEqual(envjel.verdict(None)[0], None)
        self.assertIn("nem olvasható", envjel.verdict(None)[1])

    def test_proc_olvasas(self):
        p = fake_proc(4242, b"THUFIR_AGENT=kata\0")
        self.assertEqual(envjel.check(4242, p), (None, None))
        p = fake_proc(4243, b"PATH=/bin\0SECRET=" + TOKEN.encode() + b"\0")
        prob, _ = envjel.check(4243, p)
        self.assertTrue(prob)
        self.assertNotIn(TOKEN, prob)
        self.assertIsNotNone(envjel.check(9999, p)[1])  # nincs ilyen pid: nem mérhető
        self.assertIsNotNone(envjel.check(None, p)[1])

    def test_doctor_jelzi(self):
        ok = doctor.assess(_entry(), _m(), {}, env_check=(None, None), **KW)
        self.assertTrue(ok["ok"], ok)
        bad = doctor.assess(_entry(), _m(), {}, env_check=envjel.verdict({"PATH"}), **KW)
        self.assertFalse(bad["ok"])
        self.assertTrue(any("FLEET_AGENT" in p for p in bad["problems"]), bad)
        unk = doctor.assess(_entry(), _m(), {}, env_check=envjel.verdict(None), **KW)
        self.assertFalse(unk["ok"])
        self.assertTrue(any("environ" in u for u in unk["unknown"]), unk)

    def test_alapertelmezes_nem_valtoztat(self):
        """A régi hívók (env_check nélkül) ugyanazt kapják."""
        self.assertTrue(doctor.assess(_entry(), _m(), {}, **KW)["ok"])


class IdegenTitok(unittest.TestCase):
    """603: más ágens titkának NEVE a futó környezetben piros — az érték sosem kerül a sorba."""

    def _box(self, own_env: str):
        home = Path(tempfile.mkdtemp())
        ud = home / ".config" / "systemd" / "user"
        ud.mkdir(parents=True)
        (ud / "a.service").write_text(f"[Service]\nEnvironmentFile=-%h/.config/a/agent.env\nExecStart=/bin/true\n")
        (home / ".config" / "a").mkdir()
        (home / ".config" / "a" / "agent.env").write_text(own_env)
        return home

    def test_pure_foreign(self):
        self.assertEqual(envjel.foreign({"PATH", "KATA_TELEGRAM_BOT_TOKEN", "MY_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN",
                                         "SHELL", "MENTAT_API_KEY"}, {"MY_TOKEN"}), ["KATA_TELEGRAM_BOT_TOKEN"])

    def test_red_line_names_only(self):
        home = self._box("MY_TOKEN=x\n")
        proc = fake_proc(77, b"PATH=/bin\0MY_TOKEN=a\0KATA_TELEGRAM_BOT_TOKEN=" + TOKEN.encode() + b"\0")
        line = envjel.foreign_line({"agent": "a", "unit": "a.service"}, home, 77, proc)
        self.assertIn("KATA_TELEGRAM_BOT_TOKEN", line)
        self.assertNotIn("MY_TOKEN", line)
        self.assertNotIn(TOKEN, line)

    def test_doctor_essentials_carries_the_line(self):
        with mock.patch("fleet.essentials.probe", return_value={}), \
             mock.patch("fleet.essentials_env.send_failures", return_value=None), \
             mock.patch("fleet.kepesseg.check", return_value={"red": [], "unknown": [], "ok": []}), \
             mock.patch("fleet.pane_engedely.red_line", return_value=None), \
             mock.patch("fleet.envjel.foreign_line", return_value="idegen titok: X_TOKEN"), \
             mock.patch("fleet.signals._proc_records", return_value=[]):  # a /proc-olvasás gépfüggő
            r = doctor.essentials_for({"agent": "a", "session": "a"})
        self.assertIn("idegen titok: X_TOKEN", r["red"])

    def test_clean_or_unmeasurable_is_none(self):
        home = self._box("MY_TOKEN=x\n")
        e = {"agent": "a", "unit": "a.service"}
        self.assertIsNone(envjel.foreign_line(e, home, 78, fake_proc(78, b"PATH=/bin\0MY_TOKEN=a\0")))
        self.assertIsNone(envjel.foreign_line(e, home, 999, fake_proc(78, b"")))
        self.assertIsNone(envjel.foreign_line({"agent": "a", "unit": "nincs.service"}, home, 78,
                                              fake_proc(78, b"X_TOKEN=a\0")))


if __name__ == "__main__":
    unittest.main()
