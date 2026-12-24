"""Csak-olvasó mód: egy feloldhatatlan szerep (hiányzó szerepfájl, rossz pin) nem némítja el
az ágenst. A repón belüli Read/Grep/Glob és a SendMessage megy, a legszigorúbb olvasási
tiltásokkal; minden más tiltott, és az ok megnevezi az egylépéses helyreállítást."""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import json
import unittest

from test_guard import GuardBase

RECOVERY = "python3 -I .mentat/bin/mentat_cli.py role-files"


class CsakOlvas(GuardBase):
    def setUp(self):
        super().setUp()
        (self.root / "agy" / "szerepek" / "asszisztens.md").unlink()  # a frissítés nem hozta létre
        (self.root / "agy" / "jegyzet.md").write_text("jegyzet\n", encoding="utf-8")

    def reason(self, tool, inp):
        r = self.run_guard({"tool_name": tool, "tool_input": inp})
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "deny")
        return out["permissionDecisionReason"]

    def test_reads_inside_the_repo_and_sendmessage_go_through(self):
        self.assertEqual(self.decide("Read", {"file_path": str(self.root / "agy/jegyzet.md")}), "allow")
        self.assertEqual(self.decide("Grep", {"pattern": "x", "path": str(self.root / "agy")}), "allow")
        self.assertEqual(self.decide("Glob", {"pattern": "**/*.md"}), "allow")
        self.assertEqual(self.decide("SendMessage", {"to": "main", "message": "szerep-őr: csak-olvasó"}),
                         "allow")

    def test_writes_bash_and_other_tools_are_denied_with_the_recovery(self):
        for tool, inp in (("Write", {"file_path": str(self.root / "agy/uj.md"), "content": "x"}),
                          ("Edit", {"file_path": str(self.root / "agy/jegyzet.md")}),
                          ("Bash", {"command": "ls"}),
                          ("Bash", {"command": "cat agy/jegyzet.md"}),
                          ("WebFetch", {"url": "https://example.com"}),
                          ("mcp__gmail__send_message", {})):
            why = self.reason(tool, inp)
            self.assertIn("csak-olvasó", why, tool)
            self.assertIn(RECOVERY, why, tool)

    def test_strictest_reads_still_apply(self):
        (self.root / "munka" / "bank").mkdir(parents=True)
        (self.root / "munka" / "bank" / "x.csv").write_text("1\n", encoding="utf-8")
        (self.root / ".env").write_text("A=1\n", encoding="utf-8")
        for path in ("munka/bank/x.csv", ".env", "mentat.json/../.env"):
            self.assertEqual(self.decide("Read", {"file_path": str(self.root / path)}), "deny", path)

    def test_paths_outside_the_repo_are_denied(self):
        self.assertEqual(self.decide("Read", {"file_path": "/etc/hosts"}), "deny")
        self.assertEqual(self.decide("Read", {"file_path": str(self.root / ".." / "x.md")}), "deny")
        self.assertEqual(self.decide("Grep", {"pattern": "x", "path": "/"}), "deny")
        self.assertEqual(self.decide("Glob", {"pattern": "/etc/*"}), "deny")
        self.assertEqual(self.decide("Glob", {"pattern": "../**"}), "deny")

    def test_a_role_with_no_file_and_no_template_denies_everything(self):
        """Its read limits are unknown: no read-only mode then, everything stays denied."""
        m = json.loads((self.root / "mentat.json").read_text(encoding="utf-8"))
        m["roles"] = {"default": "penzugy", "installed": ["penzugy", "fejleszto"]}
        (self.root / "mentat.json").write_text(json.dumps(m), encoding="utf-8")
        why = self.reason("Read", {"file_path": str(self.root / "agy/jegyzet.md")})
        self.assertIn("penzugy", why)
        self.assertIn(RECOVERY, why)

    def test_session_start_names_the_missing_role_file_and_the_recovery(self):
        r = self.run_guard({}, args=("--session-start",))
        ctx = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("asszisztens.md", ctx)
        self.assertIn("csak-olvasó", ctx)
        self.assertIn(RECOVERY, ctx)

    def test_a_present_role_file_is_untouched_by_this_mode(self):
        self.assertEqual(self.decide("Bash", {"command": "ls"}, "fejleszto"), "allow")


if __name__ == "__main__":
    unittest.main()
