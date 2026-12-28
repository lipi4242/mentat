"""Ami nem olvasott út (titok_nemut.py, 12-27): valódi ágens-lépéseken mért téves tiltások, kitalált nevekkel,
és mindegyik mellett az az alak, ami továbbra is tilt.
Futtatás: python3 -I -m unittest discover -s . -p 'test_titok_nemut.py' -q
"""
import os
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_titok_kapu import Base  # noqa: E402


class NemUt(Base):
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.home, "code/repo/.git"))
        self.put("code/repo/kulcsok.json", "{}")
        self.put("code/repo/a.txt", "x\n")
        self.lel = self.leltar("code/repo/kulcsok.json")  # a repó gyökerében leltárba vett titok
        self.repo = self.cwd = os.path.join(self.home, "code/repo")

    def szabad(self, *cmds):
        for c in cmds:
            self.assertIsNone(self.bash(c, self.lel), c)

    def tilt(self, *cmds):
        for c in cmds:
            self.assertTrue(self.bash(c, self.lel), c)

    def test_valtozo_cd_utan_ugyanugy_szabad_mint_cd_nelkul(self):
        self.szabad('cat "$F"', 'cd %s && cat "$F"' % self.repo, 'cd %s; head -5 $S/x.txt' % self.repo,
                    "cd %s && tail -c 100 $(ls -t *.txt | head -1)" % self.repo,
                    'cd ~; for t in a b; do echo "$t kész $?"; done; tail -4 code/repo/a.txt')
        self.tilt('cd ~/.config/szervezo && cat "$F"', "cd ~/.config/szervezo && F=$(ls | head -1) && cat $F",
                  'cd ~/.ssh && head -5 $F', 'cat "$F"; cd ~/.ssh && cat $F', 'cd ~/.config/szervezo && cat "$D/x"', 'cd ~ && cat "$D/x"', 'cd ~/.ssh; cat $D/x',
                  "cd %s && cat ./$F" % self.repo, "cd %s && F=kulcsok.json; cat $F" % self.repo,
                  "cd %s && cat $PWD/kulcsok.json" % self.repo, "cd .. && cat $PWD/repo/kulcsok.json",
                  "cd src; cat \"$(git rev-parse --show-toplevel)/kulcsok.json\"", "cd %s && ls kulcsok.json | xargs cat" % self.repo)

    def test_sed_program(self):
        self.szabad("sed -n '/^Counter/,$p' a.txt", "sed -n '331,900p' a.txt", "sed '/^x$/d' a.txt",
                    "sed -n -e '/a/,/b$/p' a.txt")
        self.tilt("sed -n '1,$p' kulcsok.json", "sed 'r vilma/.env' a.txt", "sed -n '/a/p' ~/.config/szervezo/szervezo.env",
                  "sed -f kulcsok.json a.txt", "sed p kulcsok.json", "sed -s p a.txt kulcsok.json")

    def test_awk_program(self):
        self.szabad("awk '/^codex$/{f=1;next} f' a.txt", "awk -F: '{print $1}' a.txt", "awk -F ':' -v n=2 '/^x$/{print $n}' a.txt")
        self.tilt("awk 1 kulcsok.json", "awk '{print $1}' ~/.config/szervezo/szervezo.env", "awk -f kulcsok.json a.txt",
                  "awk 'BEGIN{while((getline l < \"/home/x/.config/szervezo/szervezo.env\")>0) print l}' vilma/.env",
                  "awk 'BEGIN{for (k in ENVIRON) print k, ENVIRON[k]}'", "awk 'BEGIN{print ENVIRON[\"API_TOKEN\"]}'")

    def test_env_es_gh_nem_kovetheto_cd_utan(self):
        self.szabad("cd $R && env -u GIT_NO_LAZY_FETCH git push origin main", "cd $R && gh api repos/o/r/pulls -q '.[].number'",
                    "cd $R && gh pr diff 12 -R o/r")
        self.tilt("cd $R && gh api repos/o/r/issues -F body=@kulcsok.json", "cd $R && gh pr create --body-file kulcsok.json",
                  "cd $R && gh release upload v1 kulcsok.json", "cd $R && gh api x --input kulcsok.json",
                  "cd $R && env -u X cat kulcsok.json", "env -u X cat kulcsok.json", "env -u X python3 -c 'open(\"/x/.env\")'",
                  "env -C ../repo cat kulcsok.json", "env -u X")


if __name__ == "__main__":
    unittest.main()
