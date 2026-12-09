"""mentat_contribute.py, the edges: the leak test goes red with a weakened redaction (so it really
depends on it); a server checkout contributes tracked files only; ordinary name parts are not a stop
(garden-agent's "agent", an e-mail's "com"), the name itself still is."""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import json
import os
import subprocess
import unittest

import _contribute_fixture as fx
import mentat_bugreport_draft as shape
import mentat_bugreport_redact as red
import mentat_contribute_text as words

AT = "@"  # built at run time: no literal address ships in this file
GIT = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


class Edges(unittest.TestCase):
    def setUp(self):
        self.i = fx.Install()

    def test_a_weakened_redaction_turns_the_leak_test_red(self):
        mail = "desk.ops" + "@" + "example-shop.org"  # no private name in it: only the e-mail rule can stop it
        self.i.fix("  # " + mail)
        r, d = self.i.draft()
        self.assertEqual(r.returncode, 2, r.stdout)  # the real check stops it
        self.assertIn("e-mail", r.stdout)
        weak = self.i.bin / "mentat_bugreport_redact.py"
        weak.write_text(weak.read_text() + '\nRULES = [r for r in RULES if r[0] != "e-mail"]\n')
        r, d = self.i.draft()
        self.assertNotEqual(r.returncode, 2, "without the e-mail rule the leak must go through: "
                                             "the stop above comes from the redaction, not from luck")
        self.assertIn(mail, (d / "fix.patch").read_text())

    def test_a_server_checkout_contributes_tracked_files_only(self):
        co = self.i.tmp / "checkout"
        (co / "fleet").mkdir(parents=True)
        (co / "release.json").write_text(json.dumps({"version": "0.5.1"}))
        (co / "fleet/doctor.py").write_text("def check():\n    return 1\n")
        git = ["git", "-C", str(co), "-c", "user.name=t", "-c", "user.email=t" + AT + "example.invalid"]
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "r"], ["tag", "v0.5.1"]):
            subprocess.run(git + args, check=True, env=GIT)
        (co / "fleet/doctor.py").write_text("def check():\n    return 0\n")
        (co / "fleet/local_only.py").write_text("SECRET_PLACE = 1\n")
        r = self.i.run("draft", "--title", "doctor exits 1", "--why", "check() returned 1.", "--checkout", str(co))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("fleet/doctor.py", r.stdout)
        self.assertNotIn("local_only", r.stdout)
        subprocess.run(git + ["add", "fleet/local_only.py"], check=True, env=GIT)
        r = self.i.run("draft", "--title", "x", "--why", "y", "--checkout", str(co),
                       "--file", str(co / "fleet/local_only.py"))
        self.assertEqual(r.returncode, 7, r.stdout)

    def test_binary_and_oversized_changes_stop(self):
        (self.i.bin / "mentat_widget.py").write_bytes(b"\0\1binary")
        self.assertEqual(self.i.draft()[0].returncode, 7)
        self.i.fix("\n" + "\n".join("x%d = %d" % (n, n) for n in range(450)))
        r, d = self.i.draft()
        self.assertEqual(r.returncode, 7, r.stdout)
        self.assertIn("bug-report", r.stdout)

    def test_codex_review_findings_stay_fixed(self):
        """Codex review 11-08: each was a way out. A poisoned original, a foreign fork, a listed
        ../ path, an invisible character, GH_HOST: nothing is uploaded."""
        self.i.fix()
        r, d = self.i.draft()
        go = ("post", str(d), "--approve", self.i.code(d), "--owner-said", "yes")
        poisoned = json.dumps({"reference/manifest/mentat_widget.py": fx.blob(fx.WIDGET + "# private\n")})
        self.assertEqual(self.i.run(*go, FAKE_BLOBS=poisoned).returncode, 4)
        self.assertEqual(self.i.run(*go, FAKE_FORK_OWNER="someone-else").returncode, 4)
        self.assertEqual(self.i.writes()[1:], [], "only the fork request, no blob, tree, commit, ref or PR")
        p = self.i.run(*go, GH_HOST="git.example.org")
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertTrue(all(c["host"] is None and c["args"][1:3] == ["--hostname", "github.com"]
                            for c in self.i.calls() if c["args"][:1] == ["api"]))
        rel = json.loads((self.i.bin / "release.json").read_text())
        rel["files"]["../../notes.md"] = fx.sha("public notes\n")  # a listed ../ escaping .mentat/bin/
        (self.i.bin / "release.json").write_text(json.dumps(rel))
        (self.i.base / "reference/manifest/notes.md").write_text("public notes\n")
        with (self.i.base / "reference/initialization.md").open("a") as fh:
            fh.write('-o ".mentat/bin/../../notes.md" "https://raw.githubusercontent.com/lipi4242/mentat/v0.8.1/'
                     'reference/manifest/notes.md"\n')
        r, d = self.i.draft("--file", str(self.i.repo / "notes.md"))
        self.assertEqual(r.returncode, 7, r.stdout)
        self.i.fix("  # \u200bhidden")
        r, d = self.i.draft()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("invisible character", r.stdout)

    def test_a_name_part_equal_to_our_own_footer_word_is_not_a_stop(self):
        names = ["Kata Owner", "Ada Approved"]  # "owner", "approved" are words of our fixed footer
        d = dict(words.build("widget greets badly", "greet() drops the comma.", "ran it", names), files=[])
        self.assertEqual(words.leaks(d, names), [])
        d = dict(words.build("widget", "reported by Owner", "ran it", names), files=[])
        d["body"] = d["body"].replace("<name>", "Owner")  # as if redaction had missed it
        self.assertTrue(words.leaks(d, names))

    def test_ordinary_name_parts_are_not_a_stop(self):
        self.assertEqual(red.residue(shape.FOOTER, ["garden-agent"]), [])
        self.assertEqual(red.residue("see github.com/lipi4242/mentat", ["someone" + AT + "example-family.com"]), [])
        self.assertIn("private name", red.residue("by garden-agent", ["garden-agent"]))
        self.assertIn("private name", red.residue("the example-family domain", ["someone" + AT + "example-family.com"]))
        self.assertIn("private name", red.residue("hi someone", ["someone" + AT + "gmail.com"]))


if __name__ == "__main__":
    unittest.main()
