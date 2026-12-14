"""A gépek közti út, valódi csővel: `<kiadó> | fleet secrets put …` külön folyamatban, ahogy az ssh is
hívja. Pozitív kontroll: az érték a cél env-fájlban van (tehát a keresés megtalálná). Negatív
kontroll: a kimenetben, a hibakimenetben, a nyugtában, a jóváhagyás-fájlokban és a folyamat
argv/env-jében nincs; a cél 0600, és ideiglenes fájl nem marad a célmappában."""
import _hermetic  # noqa: F401  (első import: HOME → tmp, lásd tests/_hermetic.py)
import os
import subprocess
import sys
from pathlib import Path

from test_titok_mozgat import Base

VALUE = "CSO-HAMIS-ERTEK-5519"
SRC = str(Path(__file__).resolve().parents[1] / "src")


class PutCso(Base):
    def pipe(self, value: bytes, aid: str):
        env = {k: v for k, v in os.environ.items() if VALUE not in v}
        env.update(HOME=str(self.home), PYTHONPATH=SRC)
        argv = [sys.executable, "-m", "fleet.cli", "secrets", "put", "--name", "UJ_TOKEN", "--to", "vilma",
                "--approval", aid]
        self.assertFalse(any(VALUE in a for a in argv) or any(VALUE in v for v in env.values()))
        return subprocess.run(argv, input=value, capture_output=True, env=env, timeout=60)

    def every_written_text(self):
        root = self.home / ".mentat"
        return "".join(p.read_text(errors="replace") for p in root.rglob("*") if p.is_file())

    def test_csobol_ir_es_az_ertek_csak_a_celban_van(self):
        aid = self.approve("put:UJ_TOKEN:stdin:vilma:a fogadó küld")
        r = self.pipe((VALUE + "\n").encode(), aid)
        self.assertEqual(r.returncode, 0, r.stderr)
        dest = self.home / ".config/vilma/vilma.env"
        self.assertIn(f"UJ_TOKEN={VALUE}\n", dest.read_text())  # pozitív kontroll
        self.assertEqual(dest.stat().st_mode & 0o777, 0o600)
        self.assertEqual([p.name for p in dest.parent.iterdir() if p.name.startswith(".vilma.env.")], [])  # tmp+rename
        for text in (r.stdout.decode(), r.stderr.decode(), self.every_written_text()):
            self.assertNotIn(VALUE, text)

    def test_elutasitott_csobol_sem_szivarog(self):
        aid = self.approve("put:UJ_TOKEN:stdin:vilma:a fogadó küld")
        for bad in (VALUE + " szóköz", VALUE + "\n" + VALUE, VALUE + "'"):
            r = self.pipe(bad.encode(), aid)
            self.assertEqual(r.returncode, 2, r.stderr)
            for text in (r.stdout.decode(), r.stderr.decode(), self.every_written_text()):
                self.assertNotIn(VALUE, text)
        self.assertFalse((self.home / ".config/vilma/vilma.env").exists()
                         and VALUE in (self.home / ".config/vilma/vilma.env").read_text())
