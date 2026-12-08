"""mentat_contribute.py: off by default; only Mentat's own files; anything private in the diff or
the text is a stop; no write to GitHub without the exact code AND a plain yes; the commit carries no
local metadata; offline the draft stays here; a weakened redaction makes the leak test red."""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import json
import os
import re
import unittest

import _contribute_fixture as fx


class Contribute(unittest.TestCase):
    def setUp(self):
        self.i = fx.Install()

    def test_off_by_default_and_the_setting_switches_it(self):
        off = fx.Install(on=False)
        off.fix()
        r, d = off.draft()
        self.assertEqual(r.returncode, 8, r.stdout)
        self.assertIsNone(d)
        self.assertIn("off", off.run("setting").stdout)
        self.assertEqual(off.run("setting", "on").returncode, 0)
        m = json.loads((off.repo / "mentat.json").read_text())
        self.assertEqual(m["agent"], {"name": "zeta-agent", "upstream_contributions": True})
        self.assertEqual(off.draft()[0].returncode, 0)

    def test_the_draft_is_the_fix_and_nothing_else(self):
        self.i.fix()
        r, d = self.i.draft()
        self.assertEqual(r.returncode, 0, r.stdout)
        j = json.loads((d / "draft.json").read_text())
        self.assertEqual([f["public"] for f in j["files"]], ["reference/manifest/mentat_widget.py"])
        self.assertIn("+    return 'hello, ' + name", j["patch"])
        self.assertNotIn("private notes", r.stdout + (d / "draft.md").read_text())
        self.assertEqual(self.i.calls(), [], "a draft never talks to GitHub")
        self.assertTrue((d.parent / ".gitignore").is_file())

    def test_private_content_in_the_diff_stops(self):
        for name, leak in (("e-mail", "  # " + fx.MAIL), ("home path", "  # " + fx.HOME),
                           ("token", "  # " + fx.GH_TOKEN), ("private name", "  # thanks Kovacs Anna"),
                           ("host", "  # seen on zeta-host"), ("header-shaped line", "\n++ " + fx.MAIL)):
            with self.subTest(name):
                self.i.fix(leak)
                names = self.i.tmp / "names.txt"
                names.write_text("zeta-host\n")
                r, d = self.i.draft("--names-file", str(names))
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("the diff of reference/manifest/mentat_widget.py", r.stdout)
                self.assertIsNone(d)

    def test_private_text_is_redacted_from_title_and_body(self):
        self.i.fix()
        r, d = self.i.draft("--why", "fails for %s in %s" % (fx.MAIL, fx.HOME))
        self.assertEqual(r.returncode, 0, r.stdout)
        j = json.loads((d / "draft.json").read_text())
        for s in (fx.MAIL, "annak"):
            self.assertNotIn(s, j["body"] + j["message"])

    def test_a_non_mentat_file_stops(self):
        self.i.fix()
        (self.i.repo / "anytime_engine/mine.py").write_text("x = 1\n")
        os.symlink(self.i.repo / "notes.md", self.i.bin / "mentat_link.py")
        for f in ("notes.md", "brain/people/kovacs-anna.md", "mentat.json", "anytime_engine/mine.py",
                  ".mentat/bin/mentat_link.py", ".mentat/bin/mentat_bugreport.py"):
            with self.subTest(f):
                r, d = self.i.draft("--file", str(self.i.repo / f))
                self.assertEqual(r.returncode, 7, r.stdout)
                self.assertIsNone(d)
        r, d = self.i.draft()  # unpicked, a file the release does not have is simply not part of it
        self.assertEqual([f["public"] for f in json.loads((d / "draft.json").read_text())["files"]],
                         ["reference/manifest/mentat_widget.py"])

    def test_the_vendored_engine_is_owned_against_its_version(self):
        (self.i.repo / "anytime_engine/reducer.py").write_text(fx.REDUCER.replace("state\n", "dict(state)\n"))
        r, d = self.i.draft()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("engine/src/anytime_engine/reducer.py", (d / "fix.patch").read_text())
        (self.i.repo / "anytime_engine/VERSION").write_text("version=0.4.0\nsha256=x\n")
        r, d = self.i.draft()
        self.assertEqual(r.returncode, 7, r.stdout)  # another version's base would be a diff against a guess

    def test_no_write_to_github_without_the_code_and_a_plain_yes(self):
        self.i.fix()
        r, d = self.i.draft()
        code = self.i.code(d)
        for c, said in (("0" * 64, "igen"), (code, "no"), (code, "yes, but wait"), (code, ""), (code[:12], "yes")):
            p = self.i.run("post", str(d), "--approve", c, "--owner-said", said)
            self.assertEqual(p.returncode, 3, p.stdout)
        j = json.loads((d / "draft.json").read_text())
        j["files"][0]["new"] += "# " + fx.MAIL + "\n"
        (d / "draft.json").write_text(json.dumps(j))
        p = self.i.run("post", str(d), "--approve", code, "--owner-said", "yes")
        self.assertEqual(p.returncode, 3, p.stdout)
        self.assertEqual(self.i.writes(), [])

    def test_the_approved_pr_carries_only_the_approved_content_and_no_local_metadata(self):
        self.i.fix()
        r, d = self.i.draft()
        p = self.i.run("post", str(d), "--approve", self.i.code(d), "--owner-said", "igen, mehet")
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("pull/7", p.stdout)
        w = {c["args"][3].rsplit("/", 1)[-1]: c["input"] for c in self.i.writes()}
        commit = w["commits"]
        self.assertEqual(commit["author"], commit["committer"])
        self.assertEqual(commit["author"]["email"], "4242+octo" + "@" + "users.noreply.github.com")
        self.assertEqual(commit["author"]["name"], "octo")
        self.assertRegex(commit["author"]["date"], r"Z$")
        self.assertEqual(commit["parents"], ["c0"])
        self.assertNotRegex(commit["message"], r"(?i)signed-off|co-authored|/Users/|zeta")
        self.assertRegex(w["refs"]["ref"], r"^refs/heads/mentat-fix-[0-9a-f]{12}$")
        self.assertEqual(w["pulls"]["head"], "octo:" + w["refs"]["ref"].split("/")[-1])
        import base64
        self.assertEqual(base64.b64decode(w["blobs"]["content"]).decode(), (self.i.bin / "mentat_widget.py").read_text())
        self.assertFalse([p for p in (self.i.repo / ".mentat/contrib").rglob(".git")], "no local git commit")
        self.assertFalse(re.search(r"zeta|annak|corp-mail", json.dumps(w)))

    def test_offline_the_draft_stays_here(self):
        self.i.fix()
        r, d = self.i.draft("--offline", base=False)
        self.assertEqual(r.returncode, 4, r.stdout)
        self.assertEqual(self.i.calls(), [])
        r, d = self.i.draft()
        p = self.i.run("post", str(d), "--approve", self.i.code(d), "--owner-said", "yes", FAKE_GH_NOAUTH="1")
        self.assertEqual(p.returncode, 4, p.stdout)
        self.assertTrue((d / "draft.json").is_file() and (d / "fix.patch").is_file())
        self.assertEqual(self.i.writes(), [])

    def test_dry_run_limit_security_and_issue_fallback(self):
        self.i.fix()
        r, d = self.i.draft()
        p = self.i.run("post", str(d), "--approve", self.i.code(d), "--owner-said", "yes", "--dry-run")
        self.assertEqual((p.returncode, self.i.calls()), (0, []), p.stdout)
        p = self.i.run("post", str(d), "--approve", self.i.code(d), "--owner-said", "yes", "--as-issue")
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertEqual([c["args"][3] for c in self.i.writes()], ["repos/lipi4242/mentat/issues"])
        p = self.i.run("post", str(d), "--approve", self.i.code(d), "--owner-said", "yes")
        self.assertEqual(p.returncode, 0, p.stdout)
        p = self.i.run("post", str(d), "--approve", self.i.code(d), "--owner-said", "yes")
        self.assertEqual(p.returncode, 6, p.stdout)
        r, d = self.i.draft("--why", "the guard can be bypassed with a crafted name")
        self.assertEqual(r.returncode, 5, r.stdout)


if __name__ == "__main__":
    unittest.main()
