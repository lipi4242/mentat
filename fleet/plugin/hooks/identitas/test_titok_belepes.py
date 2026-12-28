"""Más programok belépési fájljai (titok_belepes.py) és a kaput betöltő beállításaik (vedett_ut._harness).
Kitalált értékek, ideiglenes HOME."""
import os
import pathlib
import sys
import tmpclean
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import titok_kapu as K  # noqa: E402
import vedett  # noqa: E402

VARS = ("CLAUDE_CONFIG_DIR", "CLAUDE_PROJECT_DIR", "PI_CODING_AGENT_DIR", "XDG_DATA_HOME", "CODEX_HOME", "OPENCODE_DB",
        "MENTAT_HARNESS", "XDG_CONFIG_HOME", "OPENCODE_CONFIG", "OPENCODE_CONFIG_DIR",
        "GH_CONFIG_DIR", "DOCKER_CONFIG", "NETRC", "NPM_CONFIG_USERCONFIG", "RCLONE_CONFIG")
KEYS = (".pi/agent/auth.json", ".codex/auth.json", ".local/share/opencode/auth.json",
        ".local/share/opencode/opencode.db", ".local/share/opencode/opencode.db-wal",
        ".config/gh/hosts.yml", ".docker/config.json", ".netrc", ".npmrc", ".pypirc", ".config/rclone/rclone.conf",
        ".config/.wrangler/config/default.toml", ".wrangler/config/default.toml")


class Base(unittest.TestCase):
    def setUp(self):
        self.home = os.path.realpath(tmpclean.mkdtemp(self))
        clean = {k: v for k, v in os.environ.items() if k not in VARS}
        p = mock.patch.dict(os.environ, dict(clean, HOME=self.home), clear=True)
        p.start()
        self.addCleanup(p.stop)
        for f in KEYS + ("code/auth.json", "code/a.txt", ".codex/config.toml", ".pi/agent/settings.json"):
            self.put(f)
        self.repo = os.path.join(self.home, "code")

    def put(self, rel):
        f = os.path.join(self.home, rel)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "w") as fh:
            fh.write("KITALALT\n")
        return f

    def ask(self, tool, **inp):
        return K.decide(tool, inp, self.repo)


class Belepes(Base):
    def test_a_belepesi_fajl_zart(self):
        for k in KEYS:
            with self.subTest(k):
                self.assertIn("belépési fájlja", self.ask("Read", file_path="~/" + k) or "")
                for cmd in ("cat ~/%s", "cp ~/%s /tmp/x", "python3 -c \"print(open('%s').read())\"" % (
                        os.path.join(self.home, k).replace("%", "%%"))):
                    self.assertTrue(self.ask("Bash", command=cmd % k if "%s" in cmd else cmd), cmd)

    def test_mappa_glob_es_hardlink(self):
        os.link(os.path.join(self.home, KEYS[1]), os.path.join(self.repo, "masolat.json"))
        for cmd in ("cat ~/.codex/*.json", "grep -r x ~/.codex", "tar cf /tmp/x.tar ~/.pi", "cat masolat.json",
                    "sqlite3 ~/.local/share/opencode/opencode.db 'select 1'"):
            self.assertTrue(self.ask("Bash", command=cmd), cmd)
        for d in ("~/.codex", "~/.pi", "~/.local/share"):
            self.assertTrue(self.ask("Grep", pattern="x", path=d), d)

    def test_a_projekt_sajat_beallitasa_szabad(self):
        for rel in ("code/.npmrc", "code/hosts.yml", "code/config.json", ".config/gh/config.yml"):
            self.put(rel)
            self.assertIsNone(self.ask("Read", file_path="~/" + rel), rel)
        for cmd in ("gh auth status", "npm config get registry", "ls -la ~/.config/gh ~/.docker"):
            self.assertIsNone(self.ask("Bash", command=cmd), cmd)
        self.assertTrue(self.ask("Grep", pattern="oauth", path="~/.config/gh"))

    def test_a_hetkoznapi_munka_szabad(self):
        self.assertIsNone(self.ask("Read", file_path="auth.json"))
        self.assertIsNone(self.ask("Read", file_path="~/.codex/config.toml"))
        self.assertIsNone(self.ask("Grep", pattern="x", path="."))
        for cmd in ("cat auth.json", "grep -r x .", "ls -la ~/.codex ~/.pi/agent", "codex exec 'nézd meg az auth.json-t'",
                    "cat ~/.pi/agent/settings.json", "grep -r --exclude=auth.json x ~/.codex"):
            self.assertIsNone(self.ask("Bash", command=cmd), cmd)

    def test_a_program_valtozoja_is_szamit_es_az_alaphely_is_marad(self):
        for var, rel in (("PI_CODING_AGENT_DIR", "auth.json"), ("CODEX_HOME", "auth.json"),
                         ("GH_CONFIG_DIR", "hosts.yml"), ("DOCKER_CONFIG", "config.json"),
                         ("XDG_DATA_HOME", "opencode/auth.json"), ("XDG_DATA_HOME", "opencode/opencode-dev.db")):
            f = self.put("mashol/%s/%s" % (var, rel))
            self.assertIsNone(self.ask("Read", file_path=f), "a változó nélkül nem tud róla")
            with mock.patch.dict(os.environ, {var: os.path.join(self.home, "mashol", var)}):
                self.assertTrue(self.ask("Read", file_path=f), var)
                self.assertTrue(self.ask("Read", file_path="~/" + KEYS[0]))
        f = self.put("mashol/sajat.sqlite")
        with mock.patch.dict(os.environ, {"OPENCODE_DB": f}):
            self.assertTrue(self.ask("Read", file_path=f))


class Beallitas(Base):
    LOADS = ("~/.pi/agent/settings.json", "~/.pi/agent/extensions/x/index.js", "~/.config/opencode/opencode.json",
             "~/.config/opencode/opencode.jsonc", "~/.config/opencode/plugins/x/index.js")

    def write(self, f):
        return vedett.protected_write("Write", {"file_path": f}, self.repo)

    def test_claude_code_ban_szabad(self):
        for f in self.LOADS:
            self.assertIsNone(self.write(f), f)

    def test_a_sajat_sessionjeben_zart(self):
        with mock.patch.dict(os.environ, {"MENTAT_HARNESS": "1", "XDG_CONFIG_HOME": self.home + "/xdg"}):
            for f in self.LOADS + ("~/xdg/opencode/opencode.json",):
                self.assertTrue(self.write(f), f)
            for cmd in ("echo {} > ~/.pi/agent/settings.json", "rm -rf ~/.pi", "rm -r ~/.config/opencode/plugins/mentat"):
                self.assertTrue(vedett.protected_write("Bash", {"command": cmd}, self.repo), cmd)
            for f in ("~/.pi/agent/notes.md", "opencode.json", "settings.json"):
                self.assertIsNone(self.write(f), f)
            self.assertIsNone(vedett.protected_write("Bash", {"command": "cat ~/.pi/agent/settings.json"}, self.repo))


if __name__ == "__main__":
    unittest.main()
