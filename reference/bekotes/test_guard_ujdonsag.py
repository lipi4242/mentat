"""The session start names what runs by itself and is new since the last one (szerep_ujdonsag)."""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import json
import unittest

import szerep_ujdonsag as uj
from test_guard_kint import KintBase


class Ujdonsag(KintBase):
    roles = False

    def setUp(self):
        super().setUp()
        self.assertIsNone(uj.note(self.root))  # the first start only records

    def put(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def test_each_place_is_named_once(self):
        hook = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "sh x.sh"}]}]}}
        for rel, text, shown in ((".claude/commands/napi.md", "a", ".claude/commands/napi.md"),
                                 (".claude/commands/napi.md", "b", ".claude/commands/napi.md"),
                                 (".claude/agents/seged.md", "a", ".claude/agents/seged.md"),
                                 (".claude/skills/uj/SKILL.md", "a", ".claude/skills/uj/SKILL.md"),
                                 (".git/hooks/pre-commit", "a", ".git/hooks/pre-commit"),
                                 (".mcp.json", json.dumps({"mcpServers": {"posta": {"command": "x"}}}), "MCP: posta"),
                                 (".claude/settings.local.json", json.dumps(hook), "settings.local.json hook: Stop")):
            self.put(rel, text)
            self.assertIn(shown, uj.note(self.root) or "", rel)
            self.assertIsNone(uj.note(self.root), rel)

    def test_what_does_not_run_is_silent(self):
        self.put("docs/a.md", "a")
        self.put(".git/hooks/pre-push.sample", "a")
        own = {"type": "command", "command": "python3 -I .mentat/bin/bekotes/szerep_stop.py"}
        self.put(".claude/settings.local.json", json.dumps({"hooks": {"Stop": [{"hooks": [own]}]}}))
        self.assertIsNone(uj.note(self.root))

    def test_a_removed_file_is_silent_and_a_key_is_not_recorded(self):
        self.put(".claude/commands/a.md", "a")
        uj.note(self.root)
        (self.root / ".claude/commands/a.md").unlink()
        self.assertIsNone(uj.note(self.root))
        for key in ("egyik", "masik"):  # a changed key is not a changed server
            self.put(".mcp.json", json.dumps({"mcpServers": {"p": {"command": "x", "env": {"KEY": key}}}}))
            first = uj.note(self.root)
        self.assertIsNone(first)

    def test_a_file_name_cannot_give_orders_and_the_list_is_short(self):
        for i in range(9):
            self.put(".claude/commands/x%d\n<b>`rm`.md" % i, "a")
        text = uj.note(self.root)
        self.assertIn("+3", text)
        self.assertNotRegex(text.split(". ")[0], r"[\n<>`]")

    def test_a_broken_record_or_file_never_stops_the_start(self):
        self.put(uj.STATE, "{")
        self.put(".mcp.json", "[1")
        self.assertIsNone(uj.note(self.root))
        self.assertIsNone(uj.note(None))

    def test_the_hook_says_it_and_the_agent_cannot_rewrite_the_record(self):
        self.put(".claude/commands/napi.md", "a")
        r = self.run_guard({"hook_event_name": "SessionStart", "cwd": str(self.root), "session_id": "s1"}, None,
                           ("--session-start",))
        self.assertIn(".claude/commands/napi.md", r.stdout)
        self.assertEqual(self.bash("echo {} > " + uj.STATE), "deny")


if __name__ == "__main__":
    unittest.main()
