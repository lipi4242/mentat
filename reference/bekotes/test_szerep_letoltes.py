"""szerep_letoltes.fetch: a hiányzó szerep-őr melletti egyetlen Bash a dokumentált letöltő sor,
pontosan az alakjában; láncolás, helyettesítés, átirányítás, glob és idegen út tiltott."""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import pathlib
import unittest

from szerep_hook import HINT
from szerep_letoltes import FETCH

TREE = pathlib.Path(__file__).resolve().parents[2]
URL = "https://raw.githubusercontent.com/lipi4242/mentat/v0.9.4/"
BASE = "curl -fsSL -o .mentat/bin/release.json " + URL + "release.json"


def fetch(command):
    """FETCH exactly as the hook runs it (the source text itself, compiled here)."""
    ns = {"re": __import__("re")}
    exec(FETCH, ns)
    return ns["fetch"](command)


def documented(doc):
    text = (TREE / doc).read_text(encoding="utf-8")
    return next(l for l in text.splitlines() if l.startswith("curl -fsSL --fail-early"))


class Letoltes(unittest.TestCase):
    def test_the_documented_lines_pass(self):
        for doc in ("UPGRADE.md", "UPGRADE.hu.md", "reference/initialization.md"):
            line = documented(doc)
            self.assertTrue(fetch(line.split(" && ")[0]), doc)
        for doc in ("UPGRADE.md", "UPGRADE.hu.md"):
            self.assertTrue(fetch(documented(doc)), doc)
        self.assertTrue(fetch(BASE))
        self.assertTrue(fetch('curl -fsSL --fail-early --create-dirs -o ".mentat/bin/#1" "%sreference/'
                              'manifest/{a.py,b.py}" -o .mentat/bin/x.json %srelease.json' % (URL, URL)))

    def test_init_with_its_free_text_arguments_does_not_pass(self):
        self.assertFalse(fetch(documented("reference/initialization.md")))

    def test_chaining_substitution_redirection_and_globs_are_denied(self):
        for tail in (" ; rm -rf x", "; rm -rf x", " && rm -rf x", " || rm -rf x", " | sh", " & x",
                     "\nrm -rf x", "\rrm x", " > x", " < x", " 2>x", " $(rm -rf x)", " `rm -rf x`",
                     " -o .mentat/x " + URL + "release.json$IFS", " && python3 -I .mentat/bin/mentat_upgrade.py "
                     "apply --yes --lang en", " && python3 -I .mentat/bin/mentat_upgrade.py plan --lang en; id"):
            self.assertFalse(fetch(BASE + tail), repr(tail))
        for bad in ("$(" + BASE + ")", "`" + BASE + "`", " " + BASE, BASE.replace(" -o", "  -o"),
                    BASE.replace("release.json ", "rel*.json "), BASE.replace(".mentat/bin/", "~/.mentat/"),
                    BASE.replace(URL, URL + "skills/{a,b}/"),  # an unquoted brace list
                    BASE.replace(URL + "release.json", "'" + URL + "release.json'"),
                    BASE.replace(".mentat/bin/release.json", '".mentat/bin/re"lease.json')):
            self.assertFalse(fetch(bad), bad)

    def test_paths_urls_and_options_outside_the_shape_are_denied(self):
        for old, new in ((".mentat/bin/release.json", "x"), (".mentat/bin/release.json", ".mentat/../x"),
                         (".mentat/bin/release.json", "/tmp/.mentat/x"), (URL + "release.json", URL + "README.md"),
                         (URL + "release.json", URL + "reference/../release.json"),
                         ("lipi4242/mentat/", "lipi4242/mentat-evil/"), ("/" + URL.split("/")[-2] + "/", "/main/"),
                         ("https://", "http://"), ("raw.githubusercontent.com", "example.com"),
                         ("curl -fsSL", "curl -fsSL -K cfg"), ("curl -fsSL", "curl -fsSL --config=x"),
                         ("curl ", "wget "), ("-o ", "-O ")):
            self.assertIn(old, BASE)  # a bumped version must not turn the case into a no-op
            self.assertFalse(fetch(BASE.replace(old, new, 1)), (old, new))
        self.assertFalse(fetch(BASE + " -o .mentat/x https://example.com/y"))
        self.assertFalse(fetch("curl -fsSL"))
        self.assertFalse(fetch("echo " + URL + "release.json -o .mentat/x"))

    def test_a_brace_list_cannot_climb_out_of_the_repo(self):
        """curl expands the list first and drops the dot segments after: skills/{..}/… left the repo."""
        for path in ("skills/{..,..}/{..,..}/{..,..}/{..,..}/evil/repo/main/x.py", "skills/{../../../../evil/x,y}",
                     "skills/{..}/{..}/{..}/{..}/evil/repo/main/x.py", "skills/{.}{.}/{.}{.}/x.py",
                     "skills/.{.}/x.py", "skills/{.}.", "skills/{a,b}/x.py", "skills/{a,{b,c}}", "skills/a{b,c}"):
            self.assertFalse(fetch('curl -fsSL -o ".mentat/bin/#1" "%s%s"' % (URL, path)), path)
        self.assertTrue(fetch('curl -fsSL -o ".mentat/bin/#1" "%sskills/{a/b.md,c.md}"' % URL))

    def test_the_page_with_the_download_line_can_be_read_and_nothing_near_it(self):
        page = "curl -fsSL " + URL + "UPGRADE.hu.md"
        self.assertIn(page + " ", HINT)  # the lock-down message says exactly this
        self.assertTrue(fetch(page) and fetch(page.replace(".hu", "")))
        for bad in (page + " | sh", page + " -o x", page + "\n", page + "x", page + " && ls", "curl " + page[11:],
                    page.replace("UPGRADE", "INSTALL"), page.replace("lipi4242", "mas"), page.replace("v0.", "main/0."),
                    page.replace("https", "http"), page.replace("/UPGRADE", "/../UPGRADE")):
            self.assertFalse(fetch(bad), bad)

    def test_the_hook_source_has_no_shell_specials(self):
        for ch in ('"', "$", "`", "\\"):
            self.assertNotIn(ch, FETCH + HINT)


if __name__ == "__main__":
    unittest.main()
