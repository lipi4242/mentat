"""Titok-kapu üzenetei (12-17): minden tiltás megnevezi a szabályt és a találatot, és megadja a kiutat;
a „ne kerüld meg" és a „szűkebb parancs szabad" külön mondat. A figyelmeztetés nem engedély.
Futtatás: python3 -I -m unittest discover -s . -p 'test_titok_uzenet.py' -q
"""
import os
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_titok_kapu import Base  # noqa: E402
import titok_kapu as K  # noqa: E402


class TiltasUzenet(Base):
    def reason(self, cmd, tool="Bash", inp=None):
        out = K.hook({"tool_name": tool, "cwd": self.cwd, "tool_input": inp or {"command": cmd}})
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny", cmd)
        return out["hookSpecificOutput"]["permissionDecisionReason"]

    def test_szabaly_es_talalat_megnevezve(self):
        for cmd, hit in (("cat vilma/.env", ".env"), ("env", "env"), ("ps e", "ps e"),
                         ("cat ~/.config/szervezo/*", ".json]"),
                         ("python3 -c 'import os; print(os.environ)'", "os.environ"),
                         ("python3 -c \"open('vilma/.env').read()\"", "vilma/.env"),
                         ("T=$(get-token x); echo $T", "$T"),
                         ("cat ~/.claude-szervezo/projects/x/abc.jsonl", "abc.jsonl")):
            r = self.reason(cmd)
            self.assertIn("Szabály és találat:", r, cmd)
            self.assertIn(hit, r, cmd)

    def test_kerulout_es_szukebb_parancs_kulon(self):
        r = self.reason("cat vilma/.env")
        self.assertNotIn("Ne keress kerülőutat", r)
        self.assertIn("más úton elérni TILOS", r)
        self.assertIn("SZŰKEBB parancs", r)
        self.assertIn("nem kerülőút", r)

    def test_valtozo_kiutja(self):
        self.assertIn("parancsnak átadni szabad", self.reason("T=$(get-token x); echo $T"))

    def test_esemenynaplo_a_szurt_olvasora_mutat(self):
        d = os.path.join(self.home, ".config", "vilma", "telegram-inbox")
        os.makedirs(d)
        self.put(".config/vilma/telegram-inbox/events-2026-12-16.jsonl", "{}\n")
        lel = self.leltar(".config/vilma/telegram-inbox/events-2026-12-16.jsonl")
        with mock.patch.object(K.M.Leltar, "load", return_value=lel):
            r = self.reason("grep 594 ~/.config/vilma/telegram-inbox/events-2026-12-16.jsonl")
        self.assertIn("delivery.mjs --events", r)


class Figyelmeztetes(Base):
    def test_figyelmeztetes_nem_engedely(self):
        self.cwd = os.path.join(self.home, "code", "repo")
        out = K.hook({"tool_name": "Bash", "cwd": self.cwd,
                      "tool_input": {"command": "python3 -c \"print(classify('fleet/secrets.json'))\""}})
        d = out["hookSpecificOutput"]
        self.assertNotIn("permissionDecision", d)
        self.assertIn("fleet/secrets.json", d["additionalContext"])

    def test_tiszta_hivas_csendes(self):
        self.assertIsNone(K.hook({"tool_name": "Bash", "cwd": self.cwd, "tool_input": {"command": "ls"}}))


if __name__ == "__main__":
    unittest.main()
