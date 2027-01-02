"""Titok-kapu, fájlszűrők: a `*.env`-féle szűrő a repó .env-jét is beolvassa, mert a ripgrepben a szűrő
erősebb a .gitignore-nál. A szűrőt a mappa valódi kulcsfájljaira illesztjük; a hétköznapi szűrő szabad.
Futtatás: python3 -I -m unittest discover -s security/eszkozok/identitas -p 'test_titok_szuro.py' -q
"""
import os
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import titok_kapu as K  # noqa: E402
import titok_minta as M  # noqa: E402
from test_titok_kapu import Base  # noqa: E402

OPEN = ("*.env", ".env*", "**/.en[v]", "**/.env*", "*", "**/*", "*.{env,pem}", "{.e,x}nv", "*.py,*.env", "*.py .env*",
        "src/**/*.pem", "/.env*", "*.{py,{env,ts}}")
FREE = ("*.py", "**/*.{ts,tsx}", "*.json", "src/**/*.md", "!*.env", "!.env*", "*.example", "docs/**", "*.env.example")


class Szuro(Base):
    def setUp(self):
        super().setUp()
        self.repo = os.path.join(self.home, "code/repo")
        self.put("code/repo/.env", "X=1\n")
        self.put("code/repo/.env.example", "X=\n")
        self.put("code/repo/package.json", "{}\n")
        self.put("code/repo/src/tls.pem", "x\n")

    def grep(self, flt, **kw):
        return K.decide("Grep", {"pattern": "X", "glob": flt, **kw}, self.repo)

    def rg(self, cmd):
        return K.decide("Bash", {"command": cmd}, self.repo)

    def test_a_kulcsfajlt_beengedo_szuro_tilt(self):
        for g in OPEN:
            self.assertTrue(self.grep(g), g)
            if g not in ("*.py,*.env", "*.py .env*"):   # több minta egy szóban: csak az eszköznél
                self.assertTrue(self.rg("rg -g '%s' X" % g), g)

    def test_a_hetkoznapi_szuro_szabad(self):
        for g in FREE:
            self.assertIsNone(self.grep(g), g)
            self.assertIsNone(self.rg("rg -g '%s' X" % g), g)

    def test_kulcsfajl_nelkuli_mappaban_barmi_szabad(self):
        os.makedirs(os.path.join(self.home, "code/masik"))
        self.put("code/masik/a.py", "x\n")
        for g in set(OPEN) - {"{.e,x}nv"}:   # az szó szerint .env: a nevére tilt
            self.assertIsNone(self.grep(g, path=os.path.join(self.home, "code/masik")), g)

    def test_rg_alakok(self):
        for c in ("rg --glob='.env*' X", "rg --iglob '*.ENV' X -g '.env*'", "rg -g'.env*' X", "rg -uu X", "rg -uuu X",
                  "rg -u -u X", "rg --hidden --no-ignore X", "rg -.uu X", "rg -uu -g '!*.pem' X", "rg -uu X src", "cd src && rg -g '*.pem' X", "rg -g '*.pem' X src"):
            self.assertTrue(self.rg(c), c)
        for c in ("rg X", "rg -n X src/app.py", "rg -u X", "rg -i 'x|y' -t py", "rg --hidden -g '*.py' X", "rg -uu -g '!{.env*,*.pem}' X", "rg --hidden X", "rg -uu X src/app.py", "rg --glob='!*.env' X", "rg -- -uu"):
            self.assertIsNone(self.rg(c), c)

    def test_tul_nagy_fanal_a_szokasos_nevek_dontenek(self):
        with mock.patch.object(M, "WALK_BUDGET", 1):
            self.assertTrue(self.grep(".env*"))
            self.assertIsNone(self.grep("*.yaml"))


if __name__ == "__main__":
    unittest.main()
