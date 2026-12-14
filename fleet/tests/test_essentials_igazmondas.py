"""Az essentials-próba igazmondása: azt méri, amit az ágens tényleg csinál.

- az agyfájlban leírt küldési receptet viszi át a titok-kapun (nem egy kitalált csupasz hívást);
- ismert boxon az üres/olvashatatlan registry piros (fail-closed), nem csendes zöld;
- az effektív ExecStart-ot olvassa: egy drop-in, ami a shellben tölti be a tokent, nem hamis piros;
- az utolsó sikertelen Telegram-küldés (a send.mjs nem-0 kilépése) piros."""
import _hermetic  # noqa: F401  (első import: HOME → tmp)
import json
import os
import time
import unittest
from unittest import mock

from _essentials_box import entry, leltar, make_box
from fleet import essentials as E, essentials_env as EE, essentials_recipe as R, titok_telepit as T, unit_exec as X

RECIPE = """# Agy
Küldés:
```bash
set -a; . ~/.config/vilma/telegram.env; set +a
node ~/.config/vilma/sub-etha/send.mjs --chat <chat_id> [--reply-to <msg_id>] -- "szöveg"
```
"""
DROPIN = ("[Service]\nExecStart=\nExecStart=/usr/bin/tmux new-session -d -s szervezo /bin/sh -c 'set -a; "
          "if [ -r %h/.config/szervezo/agent.env ]; then . %h/.config/szervezo/agent.env; fi; "
          "if [ -r %h/.config/szervezo/telegram.env ]; then . %h/.config/szervezo/telegram.env; fi; set +a; exec claude'\n")


class Recipe(unittest.TestCase):
    def setUp(self):
        self.home = make_box(self)
        self.vilma = entry("vilma")
        T.install(self.home, agents=[])

    def test_a_kapu_altal_tiltott_recept_piros(self):
        (self.home / "vilma/CLAUDE.md").write_text("@AGENTS.md\n")
        (self.home / "vilma/AGENTS.md").write_text(RECIPE)
        leltar(self.home, self.home / ".config/vilma/telegram.env")
        red = E.probe([self.vilma], self.home)["vilma"]["red"]
        self.assertTrue(any(r.startswith("küldési recept (AGENTS.md) TILTVA") for r in red), red)

    def test_a_recept_helyorzoi_kitoltve_a_kapu_elott(self):
        (self.home / "vilma/CLAUDE.md").write_text(RECIPE)
        (label, cmd), = R.recipes(self.vilma, self.home)
        self.assertEqual(label, "küldési recept (CLAUDE.md)")
        self.assertIn("--chat 1  -- \"szöveg\"", cmd)
        self.assertNotIn("<", cmd)

    def test_tokent_nem_betolto_recept_zold(self):
        (self.home / "vilma/CLAUDE.md").write_text(RECIPE.replace("set -a; . ~/.config/vilma/telegram.env; set +a\n", ""))
        leltar(self.home, self.home / ".config/vilma/telegram.env")
        self.assertEqual(E.probe([self.vilma], self.home)["vilma"]["red"], [])


class Registry(unittest.TestCase):
    def setUp(self):
        self.home = make_box(self)

    def test_ismert_hoston_ures_registry_piros_es_blokkol(self):
        with mock.patch.dict(os.environ, {"FLEET_HOST": "box"}):
            res = E.probe([], self.home)
        self.assertTrue(E.blocking(res), res)
        self.assertIn("fail-closed", " ".join(res[E.REGISTRY]["red"]))

    def test_ismert_hoston_olvashatatlan_registry_piros(self):
        with mock.patch.dict(os.environ, {"FLEET_HOST": "box"}), \
                mock.patch("fleet.registry.agents_for_host", side_effect=ValueError("sérült")):
            res = E.probe([], self.home)
        self.assertIn("olvashatatlan (ValueError)", res[E.REGISTRY]["red"][0])

    def test_nem_ismert_gepen_az_ures_lista_nem_piros(self):
        env = {k: v for k, v in os.environ.items() if k != "FLEET_HOST"}
        with mock.patch.dict(os.environ, env, clear=True), mock.patch("fleet.registry.load_boxes", return_value=[]):
            self.assertEqual(E.probe([], self.home), {})


class EffectiveExecStart(unittest.TestCase):
    def setUp(self):
        self.home = make_box(self)
        self.szervezo = entry("szervezo", env_file="agent.env")
        self.dropin = self.home / ".config/systemd/user/szervezo.service.d/20-telegram-env.conf"
        self.dropin.parent.mkdir()

    def test_shellben_tokent_betolto_drop_in_mellett_force_nelkul_zold(self):
        self.dropin.write_text(DROPIN)
        self.assertEqual(EE.token_problem(self.szervezo, self.home), (None, None))
        self.assertEqual(E.probe([self.szervezo], self.home, gate=False)["szervezo"]["red"], [])

    def test_csak_az_effektiv_execstart_szamit(self):
        unit = self.home / ".config/systemd/user/szervezo.service"
        unit.write_text(unit.read_text() + "ExecStart=/bin/sh -c '. %h/.config/szervezo/telegram.env; exec claude'\n")
        self.dropin.write_text("[Service]\nExecStart=\nExecStart=/bin/sh -c 'exec claude'\n")
        self.assertIsNotNone(EE.token_problem(self.szervezo, self.home)[0])
        self.assertEqual(X.effective_exec_start([unit, self.dropin]), "/bin/sh -c 'exec claude'")


class SendFailures(unittest.TestCase):
    def setUp(self):
        self.home, self.now = make_box(self), time.time()
        self.vilma = entry("vilma")
        self.log = self.home / ".config/vilma/telegram-inbox" / f"delivery-{time.strftime('%Y-%m-%d', time.gmtime(self.now))}.jsonl"
        self.log.parent.mkdir(parents=True)

    def rows(self, *statuses):
        self.log.write_text("".join(json.dumps({"type": "outcome", "send_id": str(i), "status": s,
                                                "ts": int((self.now - 60 + i) * 1000)}) + "\n"
                                    for i, s in enumerate(statuses)))

    def test_utolso_kuldes_sikertelen_piros(self):
        self.rows("confirmed", "failed")
        self.assertIn("NEM ment ki", EE.send_failures(self.vilma, self.home, now=self.now) or "")

    def test_utana_sikeres_kuldes_lezarja(self):
        self.rows("failed", "confirmed")
        self.assertIsNone(EE.send_failures(self.vilma, self.home, now=self.now))


if __name__ == "__main__":
    unittest.main()
