"""Titok-kapu pontosság (12-17): a mindig futó ágensek valódi téves tiltásai regressziós tesztként,
mellettük a valódi szivárgások, amiknek továbbra is tiltaniuk kell. Ideiglenes HOME, kitalált nevek.
Futtatás: python3 -I -m unittest test_titok_pontossag -q
"""
import os
import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_titok_kapu import Base  # noqa: E402
try:
    import titok_figy  # noqa: E402
except ImportError:  # a régi kódon (TDD-próba) a modul még nincs
    titok_figy = None
import titok_minta as M  # noqa: E402


class PsFormatum(Base):
    """a) a `-eo` nem a BSD `e` módosító."""

    def test_ps_eo_szabad(self):
        for cmd in ("ps -eo pid,etime,args | grep pytest", "ps -e -o pid,args", "ps -ef", "ps aux | grep x"):
            self.assertIsNone(self.bash(cmd), cmd)

    def test_ps_kornyezet_tovabbra_is_tilt(self):
        for cmd in ("ps e", "ps aux e", "ps auxe", "ps eww 1", "ps -E", "cat /proc/1/environ"):
            self.assertTrue(self.bash(cmd), cmd)


class KizartMappa(Base):
    """b) a leltárban MAPPAKÉNT álló titok-mappa, amit a parancs maga kizár."""

    def setUp(self):
        super().setUp()
        self.cwd = os.path.join(self.home, "code", "repo")
        os.makedirs(os.path.join(self.cwd, "munka", "al"))
        self.put("code/repo/munka/al/jegyzet.txt", "x\n")
        self.lel = M.Leltar([{"path": os.path.join(self.cwd, "munka")}])

    def test_exclude_dir_nem_nyitja(self):
        for cmd in ('grep -rIl -i "linear\\|ticktick" --exclude-dir=.git --exclude-dir=munka . | head',
                    "grep -r --exclude-dir munka minta .", "grep -r --exclude-dir=munka/ minta ."):
            self.assertIsNone(self.bash(cmd, self.lel), cmd)

    def test_kizaras_nelkul_tilt(self):
        for cmd in ("grep -r minta .", "grep -r --exclude-dir=.git minta .", "grep -r --exclude=munka minta .",
                    "cat munka/al/jegyzet.txt", "tar czf /tmp/x.tgz ."):
            self.assertTrue(self.bash(cmd, self.lel), cmd)


class SzovegliteralKodban(Base):
    """c) egy út NEVE a kódban: ha a fájl nincs meg és a kód nem nyit fájlt, figyelmeztetés, nem tiltás."""

    def setUp(self):
        super().setUp()
        self.cwd = os.path.join(self.home, "code", "repo")
        titok_figy and titok_figy.take()

    def test_nem_letezo_ut_figyelmeztet(self):
        for cmd in ("python3 -c \"print(classify('fleet/secrets.json'))\"",
                    "python3 -c \"import sys; print('auditsor: fleet/secrets.json ellenorizve')\""):
            self.assertIsNone(self.bash(cmd), cmd)
            self.assertIn("fleet/secrets.json", " ".join(titok_figy.take()), cmd)

    def test_letezo_vagy_nyitott_ut_tilt(self):
        os.makedirs(os.path.join(self.cwd, "fleet"))
        for cmd in ("python3 -c \"print(open('nincs/secrets.json').read())\"",
                    "python3 -c \"import shutil; shutil.copy('a', 'nincs/secrets.json')\"",
                    "python3 -c \"print(open('../../vilma/.env').read())\"",
                    "python3 -c \"import os,fileinput; os.chdir('sub'); print(''.join(fileinput.input('data/.env')))\"",
                    "python3 -c \"import os,fileinput; os.chdir('s'); print(fileinput.input('d/secrets.json'))\""):
            self.assertTrue(self.bash(cmd), cmd)
        self.put("code/repo/fleet/secrets.json", "{}\n")
        self.assertTrue(self.bash("python3 -c \"print(classify('fleet/secrets.json'))\""))
        self.assertTrue(self.bash("cd fleet && python3 -c \"print(classify('secrets.json'))\""))


class SajatScratchpadGlob(Base):
    """d) `cd /abs && …`: ha a cd nem sikerül, a lánc nem fut; a `*` a cwd leltáras .env-jét nem érinti."""

    def setUp(self):
        super().setUp()
        self.cwd = os.path.join(self.home, "vilma")
        self.lel = self.leltar("vilma/.env")
        self.sp = os.path.join(self.home, "tmp", "claude-501", "s", "1", "scratchpad", "rv")
        os.makedirs(self.sp)
        self.put("tmp/claude-501/s/1/scratchpad/rv/a.txt", "x\n")

    def test_scratchpad_glob_szabad(self):
        for cmd in ("cd %s && for f in *; do cat $f; done" % self.sp, "cd %s && cat *" % self.sp,
                    "cd %s && ls | head && cat a.txt" % self.sp):
            self.assertIsNone(self.bash(cmd, self.lel), cmd)

    def test_pontos_glob_es_dotglob_tilt(self):
        for cmd in ("cat *", "cat .*", "cd %s; cat *" % self.sp, "cd %s || cat *" % self.sp,
                    "cd %s && true; cat *" % self.sp, "(cd %s) && cat *" % self.sp, "cd /nincs/ilyen && cat *",
                    "cd %s && cd - && cat *" % self.sp, "cd %s && popd && cat *" % self.sp,
                    "for f in ~/.config/szervezo/*; do cat \"$f\"; done"):
            self.assertTrue(self.bash(cmd, self.lel), cmd)
        self.put("vilma/kulcsok.json", "{}\n")
        lel = self.leltar("vilma/kulcsok.json")
        for cmd in ("cat *", "cd %s && builtin cd ~/vilma && cat kulcsok.json" % self.sp,
                    "cd %s && { cd ~/vilma && cat kulcsok.json; }" % self.sp,
                    "cd %s && command cd ~/vilma && cat kulcsok.json" % self.sp, "grep --include kulcsok.json x",
                    "cd %s | cat kulcsok.json" % self.sp, "true || cd %s && cat kulcsok.json" % self.sp,
                    "true | cd %s && cat kulcsok.json" % self.sp, "cat -- --exclude-dir kulcsok.json",
                    "cat --exclude-dir kulcsok.json", "grep -e x -- --exclude-dir kulcsok.json",
                    "cd() { :; }; cd %s && cat kulcsok.json" % self.sp, "function cd { :; }; cd %s && cat kulcsok.json" % self.sp):
            self.assertTrue(self.bash(cmd, lel), cmd)


class MappaKiut(Base):
    """e) `ls` szabad; a rekurzív grep tiltásának üzenete a PONTOS engedett alakot adja, és az átmegy."""

    def setUp(self):
        super().setUp()
        self.cwd = os.path.join(self.home, "code", "repo")
        os.makedirs(os.path.join(self.cwd, "munka"))
        self.put("code/repo/.env", "A=1\n")
        self.put("code/repo/munka/titok.json", "{}\n")
        self.lel = self.leltar("code/repo/munka/titok.json")

    def test_ls_szabad(self):
        for cmd in ("ls", "ls -la .", "ls -la", "ls munka"):
            self.assertIsNone(self.bash(cmd, self.lel), cmd)

    def test_grep_engedett_alak_atmegy(self):
        for cmd in ("grep -r minta .", "grep -rn 'a b' .", "grep -rIl -i x --exclude-dir=.git ."):
            why = self.bash(cmd, self.lel)
            self.assertTrue(why, cmd)
            m = re.search(r"Engedett alak: `([^`]+)`", why)
            self.assertTrue(m, why)
            self.assertIn("--exclude=.env", m.group(1))
            self.assertIn("--exclude-dir=munka", m.group(1))
            self.assertIsNone(self.bash(m.group(1), self.lel), m.group(1))
        why = self.bash("grep -r '${NINCS:?$API_TOKEN}' .", self.lel)  # kifejtést a javaslat nem hoz be
        self.assertTrue(why and "Engedett alak" not in why, why)


if __name__ == "__main__":
    unittest.main()
