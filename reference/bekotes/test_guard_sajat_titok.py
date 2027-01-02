"""The product's own sign-ins are secrets, and a place that runs by itself later needs the USER
(failure classes: .secrets/google/token.json was readable; a written git hook or .mcp.json stayed)."""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import unittest

from test_guard_kint import KintBase


class OwnSecrets(KintBase):
    roles = False

    def test_sign_ins_are_not_read(self):
        for p in (".secrets/google/token.json", ".secrets/google/client.json", ".claude/settings.local.json"):
            f = str(self.root / p)
            self.assertEqual(self.d("Read", {"file_path": f}, mode="bypassPermissions"), "deny", p)
            self.assertEqual(self.d("Read", {"file_path": f}), "ask", p)
            self.assertEqual(self.bash("cat " + p, mode="bypassPermissions"), "deny", p)
        self.assertEqual(self.d("Grep", {"pattern": "x", "path": str(self.root / ".secrets/google")}, mode="bypassPermissions"), "deny")

    def test_the_products_own_commands_stay_open(self):
        for cmd in ("python3 .mentat/bin/mentat_google.py calendar list", "ls -la .secrets/google", "cat .claude/settings.json",
                    "python3 .mentat/bin/mentat_model.py use some/model"):
            self.assertEqual(self.bash(cmd, mode="bypassPermissions"), "allow", cmd)


class RunsLater(KintBase):
    roles = False

    def test_hooks_and_servers_need_the_user(self):
        for p in (".git/hooks/pre-commit", ".mcp.json", "sub/.claude/settings.json", "sub/.claude/settings.local.json"):
            inp = {"file_path": str(self.root / p), "content": "x"}
            self.assertEqual(self.d("Write", inp, mode="bypassPermissions"), "deny", p)
            self.assertEqual(self.bash("echo x > " + p, mode="bypassPermissions"), "deny", p)
            self.assertEqual(self.bash("echo x > " + p), "ask", p)
        self.assertEqual(self.bash("python3 -c \"open('.mcp.json','w').write('{}')\"", mode="bypassPermissions"), "deny")

    def test_ordinary_work_stays_open(self):
        for p in (".claude/commands/napi.md", "docs/a.md", "sub/mcp.json"):
            self.assertEqual(self.d("Write", {"file_path": str(self.root / p), "content": "x"}, mode="bypassPermissions"), "allow", p)
        for cmd in ("git commit -m x", "git status", "cat .mcp.json", "ls .git/hooks"):
            self.assertEqual(self.bash(cmd, mode="bypassPermissions"), "allow", cmd)


if __name__ == "__main__":
    unittest.main()
