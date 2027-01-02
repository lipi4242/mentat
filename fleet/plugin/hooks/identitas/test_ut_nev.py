"""Letter case: on the macOS disk ~/.MENTAT is ~/.mentat, so another spelling must not get round the gates.
Run: python3 -I -m unittest discover -s security/eszkozok/identitas -p 'test_ut_nev.py' -q
"""
import os
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import titok_kapu as K  # noqa: E402
import ut_nev  # noqa: E402
import vedett_ut  # noqa: E402
from test_titok_kapu import Base  # noqa: E402


class OtherSpelling(Base):
    def setUp(self):
        super().setUp()
        if not os.path.isdir(os.path.join(self.home, ".CONFIG")):
            self.skipTest("case-sensitive disk: another spelling is another file")
        os.makedirs(os.path.join(self.home, ".mentat/titkok"))
        self.repo = os.path.join(self.home, "code/repo")

    def test_the_secret_gate(self):
        for tool, inp in (("Read", {"file_path": "~/.CLAUDE-szervezo/Projects/x/ABC.jsonl"}),
                          ("Read", {"file_path": "~/.claude/PROJECTS/y/other.jsonl"}),
                          ("Grep", {"pattern": "x", "path": "~/.CONFIG"}),
                          ("Write", {"file_path": "~/.MENTAT/titkok/leltar.json", "content": "{}"}),
                          ("Bash", {"command": "cat ~/.Claude-Szervezo/projects/x/abc.jsonl"})):
            self.assertTrue(K.decide(tool, inp, self.repo), (tool, inp))
        self.assertIsNone(K.decide("Read", {"file_path": "SRC/App.py"}, self.repo))

    def test_the_protected_files(self):
        for p in ("~/.MENTAT/elsofel.txt", "~/.mentat/ELSOFEL.txt", "~/.Mentat/BIN/x.py", "~/.mentat/titkok/Uj.json"):
            self.assertTrue(vedett_ut._hit(p, self.repo), p)
        self.assertTrue(str(vedett_ut._hit("~/.Claude/Settings.json", self.repo)).startswith("beallitas:"))
        self.assertIsNone(vedett_ut._hit("~/.mentatx/elsofel.txt", self.repo))

    def test_the_disks_own_spelling(self):
        self.assertEqual(ut_nev.true_case(self.home + "/CODE/Repo/SRC/uj/Fajl.txt"), self.repo + "/src/uj/Fajl.txt")
        link = os.path.join(self.home, "masik-nev.txt")
        os.link(os.path.join(self.repo, "src/app.py"), link)
        self.assertEqual(ut_nev.true_case(link), link)   # a hard link keeps its own name


if __name__ == "__main__":
    unittest.main()
