"""Titok-kapu, a leltár `nem_titok` jelölése (12-17): a PR-ral jelölt, név szerint gyanús, de nem titkos
fájl olvasható; minden más (csere, symlink, erős név, leltár-találat, jelölés nélkül) tiltva marad.
Futtatás: python3 -I -m unittest discover -s . -p 'test_titok_mentes.py' -q
"""
import json
import os
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_titok_kapu import Base  # noqa: E402
import titok_kapu as K  # noqa: E402
import titok_minta as M  # noqa: E402

JEL = ".config/vilma/token-frissites-jel"


class NemTitokJeloles(Base):
    def setUp(self):
        super().setUp()
        self.p = self.put(JEL, "2026-12-17\n")

    def lel(self, rel=JEL, files=()):
        st = os.stat(os.path.join(self.home, rel))
        return M.Leltar(files, [{"path": os.path.realpath(os.path.join(self.home, rel)), "dev": st.st_dev,
                                 "ino": st.st_ino, "size": st.st_size, "ctime_ns": st.st_ctime_ns}])

    def test_jelolt_fajl_olvashato(self):
        lel = self.lel()
        for cmd in ("cat ~/%s" % JEL, "head -1 ~/%s" % JEL, "grep -r 2026 ~/.config/vilma"):
            self.assertIsNone(self.bash(cmd, lel), cmd)
        self.assertIsNone(K.decide("Read", {"file_path": self.p}, self.cwd, lel))

    def test_jeloles_nelkul_tilt(self):
        self.assertTrue(self.bash("cat ~/%s" % JEL))
        self.assertTrue(K.decide("Read", {"file_path": self.p}, self.cwd, M.Leltar()))

    def test_csere_symlink_meret_tilt(self):
        lel = self.lel()
        os.rename(self.p, self.p + ".regi")
        self.put(JEL, "2026-12-18\n")  # új inode: a jelölés nem él
        self.assertTrue(self.bash("cat ~/%s" % JEL, lel))
        os.remove(self.p)
        os.symlink(os.path.join(self.home, ".config/szervezo/szervezo.env"), self.p)
        self.assertTrue(self.bash("cat ~/%s" % JEL, lel))
        os.remove(self.p)
        os.rename(self.p + ".regi", self.p)
        with open(self.p, "w") as f:  # ugyanaz az inode, más méret: helyben ráírt kulcs (Codex 12-17)
            f.write("HAMIS-KULCS-abc123def456\n")
        self.assertTrue(self.bash("cat ~/%s" % JEL, lel))
        with open(self.p, "w") as f:  # azonos méretű kulcs ugyanabba az inode-ba: a ctime elárulja
            f.write("aB3dE5gH7j\n")
        self.assertTrue(self.bash("cat ~/%s" % JEL, lel))
        self.assertIsNone(self.bash("cat ~/%s" % JEL, self.lel()))  # az új scan (új ctime) után ismét él

    def test_eros_nev_es_leltar_talalat_nem_szabadithato(self):
        self.assertTrue(self.bash("cat vilma/.env", self.lel("vilma/.env")))
        files = [{"path": os.path.realpath(self.p)}]
        self.assertTrue(self.bash("cat ~/%s" % JEL, self.lel(files=files)))

    def test_leltar_fajlbol_toltve(self):
        st = os.stat(self.p)
        d = os.path.join(self.home, ".mentat", "titkok")
        os.makedirs(d)
        with open(os.path.join(d, "leltar.json"), "w") as f:
            json.dump({"files": [], "nem_titok": [{"path": os.path.realpath(self.p), "dev": st.st_dev,
                                                   "ino": st.st_ino, "size": st.st_size, "ctime_ns": st.st_ctime_ns}]}, f)
        self.assertIsNone(K.decide("Bash", {"command": "cat ~/%s" % JEL}, self.cwd))


if __name__ == "__main__":
    unittest.main()
