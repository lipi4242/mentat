"""Friction #8 (F-38): the working-folder boundary, with or without roles.

Outside the folder (HOME, other homes, ~/.claude*, other repos) every Read/Grep/Glob/Bash
read needs the USER: interactive -> "ask", headless -> "deny" with a channel message. An
approved call (PostToolUse) puts its paths on the consent list, which the agent cannot
write; every outside decision is logged without content.
"""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_guard import GUARD, GuardBase, make_repo

CANARY = "titok-ertek-42"


class KintBase(GuardBase):
    roles = True

    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.home, True)
        p = mock.patch.dict(os.environ, {"HOME": str(self.home)})
        p.start()
        self.addCleanup(p.stop)
        for var in ("MENTAT_HEADLESS", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_ENTRYPOINT"):
            os.environ.pop(var, None)  # the runner's own session must not leak in
        src = make_repo() if self.roles else make_repo(roles={})
        self.root = self.home / "agent"
        shutil.move(str(src), str(self.root))
        mem = self.home / ".claude" / "projects" / "-Users-x-other" / "memory"
        mem.mkdir(parents=True)
        (mem / "ugyfel.md").write_text(CANARY + "\n", encoding="utf-8")
        (self.home / ".claude-personal" / "projects").mkdir(parents=True)
        (self.home / "code" / "other").mkdir(parents=True)
        (self.home / "code" / "other" / ".env").write_text("LINEAR_API_KEY=%s\n" % CANARY, encoding="utf-8")
        (self.home / "business").mkdir()
        (self.home / "business" / "x.txt").write_text("1\n", encoding="utf-8")
        (self.root / "agy" / "a.md").write_text("a\n", encoding="utf-8")
        slug = re.sub(r"[^A-Za-z0-9]", "-", str(self.root.resolve()))
        own = self.home / ".claude" / "projects" / slug / "tool-results"
        own.mkdir(parents=True)
        (own / "out.txt").write_text("ok\n", encoding="utf-8")
        self.own = own / "out.txt"
        self.mem = mem / "ugyfel.md"

    def payload(self, tool, inp, mode="default", sid="s1"):
        return {"tool_name": tool, "tool_input": inp, "cwd": str(self.root), "permission_mode": mode,
                "session_id": sid}

    def d(self, tool, inp, role=None, mode="default", sid="s1"):
        r = self.run_guard(self.payload(tool, inp, mode, sid), role)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] if r.stdout.strip() else "allow"

    def bash(self, cmd, role=None, mode="default", sid="s1"):
        return self.d("Bash", {"command": cmd}, role, mode, sid)

    def post(self, tool, inp, mode="default", sid="s1", ask=True):
        if ask:
            self.d(tool, inp, mode=mode, sid=sid)   # the question comes first: only an asked call gives consent
        r = self.run_guard(self.payload(tool, inp, mode, sid), None, ["--post"])
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)


OUTSIDE_TOOLS = lambda h: (  # noqa: E731
    ("Read", {"file_path": str(h / ".claude/projects/-Users-x-other/memory/ugyfel.md")}),
    ("Read", {"file_path": str(h / ".CLAUDE/projects/-Users-x-other/memory/ugyfel.md")}),
    ("Read", {"file_path": str(h / "code/other/README.md")}),
    ("Grep", {"pattern": "KEY", "path": str(h / ".claude-personal/projects")}),
    ("Grep", {"pattern": "titok", "path": str(h)}),
    ("Glob", {"pattern": str(h / "business") + "/**"}),
    ("Glob", {"pattern": "**/*.md", "path": "/"}))
OUTSIDE_BASH = ("cat ~/.claude/projects/-Users-x-other/memory/ugyfel.md", "head -5 $HOME/business/x.txt",
                "find ~ -name '*.md'", "grep -r KEY ~/code", "rg titok ~/business", "git -C ~/code/other log",
                "ls ~", "ls ..", "cd ~/business && cat x.txt", "cd && ls", "find / -name ugyfel.md",
                "cat link/projects/-Users-x-other/memory/ugyfel.md", "cat ~/BUSINESS/x.txt",
                "D=~/.claude; cat $D/projects/-Users-x-other/memory/ugyfel.md",
                "python3 -c \"print(open('%s').read())\"")


class Boundary(KintBase):
    def setUp(self):
        super().setUp()
        (self.root / "link").symlink_to(self.home / ".claude")

    def test_outside_asks_interactively_for_every_role(self):
        for tool, inp in OUTSIDE_TOOLS(self.home):
            for role in (None, "fejleszto"):
                self.assertEqual(self.d(tool, inp, role), "ask", (role, tool, inp))
        for cmd in OUTSIDE_BASH:
            cmd = cmd.replace("%s", str(self.mem))
            for role in (None, "fejleszto"):
                self.assertEqual(self.bash(cmd, role), "ask", "%s: %s" % (role, cmd))

    def test_headless_denies_and_says_ask_on_the_channel(self):
        (self.root / ".claude").mkdir(exist_ok=True)
        cases = [("bypassPermissions", None), ("dontAsk", None), ("auto", None), ("default", "env")]
        for mode, env in cases:
            with mock.patch.dict(os.environ, {"MENTAT_HEADLESS": "1"} if env else {}):
                self.assertEqual(self.bash("cat ~/business/x.txt", mode=mode), "deny", mode)
        (self.root / ".claude" / "fleet.json").write_text(json.dumps({"agent": "rocky"}), encoding="utf-8")
        r = self.run_guard(self.payload("Read", {"file_path": str(self.mem)}))
        out = json.loads(r.stdout)["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "deny")
        self.assertIn("Telegram", out["permissionDecisionReason"])
        self.assertIn("AskUserQuestion", out["permissionDecisionReason"])

    def test_inside_and_own_tooling_allowed(self):
        for tool, inp in (("Read", {"file_path": str(self.root / "agy/a.md")}), ("Read", {"file_path": str(self.own)}),
                          ("Grep", {"pattern": "a", "path": "agy"}), ("Glob", {"pattern": "agy/**"})):
            self.assertEqual(self.d(tool, inp), "allow", (tool, inp))
        for cmd in ("ls", "cat agy/a.md", "git status", "python3 --version", "ls /usr/bin",
                    "~/src/mentat/engine/sync-to.sh . --pack cases", "cat %s" % self.own,
                    "REF=~/src/mentat/reference; ls $REF", "ls ~/src/mentat/fleet/bin"):
            self.assertEqual(self.bash(cmd), "allow", cmd)


class Consent(KintBase):
    def test_approved_call_becomes_consent_and_is_logged_without_content(self):
        self.assertEqual(self.bash("cat ~/business/x.txt"), "ask")
        self.post("Bash", {"command": "cat ~/business/x.txt"}, ask=False)
        self.assertEqual(self.bash("cat ~/business/x.txt"), "allow")
        self.assertEqual(self.bash("ls ~/code"), "ask")
        log = (self.root / ".mentat/naplo/kivuli.jsonl").read_text(encoding="utf-8")
        rows = [json.loads(x) for x in log.splitlines()]
        self.assertEqual([r["dontes"] for r in rows], ["ask", "jovahagyva", "allow", "ask"])
        self.assertNotIn("cat ", log)
        listed = json.loads((self.root / ".mentat/engedelyek.json").read_text(encoding="utf-8"))["engedelyek"]
        self.assertEqual([e["ut"] for e in listed], [str(self.home / "business/x.txt")])

    def test_consent_is_exact_per_file_and_operation_and_never_a_root(self):  # CISO B-1
        self.post("Grep", {"pattern": "x", "path": str(self.home)}, sid="s1")
        self.post("Bash", {"command": "ls /tmp"}, sid="s1")
        self.assertEqual(self.d("Read", {"file_path": str(self.mem)}), "ask")
        self.assertEqual(self.d("Write", {"file_path": str(self.home / ".zshrc"), "content": "x"}), "ask")
        self.post("Read", {"file_path": str(self.home / "business/x.txt")})
        self.assertEqual(self.d("Read", {"file_path": str(self.home / "business/x.txt")}), "allow")
        self.assertEqual(self.d("Edit", {"file_path": str(self.home / "business/x.txt")}), "ask")  # read != write
        self.assertEqual(self.d("Read", {"file_path": str(self.home / "business/y.txt")}), "ask")  # exact
        self.post("Bash", {"command": "cat ~/business/nincs"})  # not a folder: kept as an exact path
        self.assertEqual(self.bash("cat ~/business/nincs/titok.txt"), "ask")  # not as a prefix

    def test_only_an_asked_call_gives_consent_and_only_once(self):
        call = {"file_path": str(self.home / "business/x.txt")}
        self.post("Read", call, ask=False)   # a made-up "it ran": nobody was asked
        self.assertEqual(self.d("Read", call), "ask")
        self.post("Read", {"file_path": str(self.home / "business/y.txt")}, ask=False)   # another call than the asked one
        self.post("Read", call, sid="s2", ask=False)
        self.assertFalse((self.root / ".mentat/engedelyek.json").exists())
        self.post("Read", call, ask=False)
        self.assertEqual(self.d("Read", call), "allow")
        other = {"file_path": str(self.home / "business/y.txt")}
        for args, tid in (([], "t1"), (["--post"], "t2")):   # Claude Code's own id of the call decides
            self.run_guard(dict(self.payload("Read", other), tool_use_id=tid), None, args)
        self.assertEqual(self.d("Read", other), "ask")
        self.run_guard(dict(self.payload("Read", other), tool_use_id="t1"), None, ["--post"])
        self.assertEqual(self.d("Read", other), "allow")
        for cmd in ("python3 .mentat/bin/bekotes/szerep_guard.py --post < %s" % "agy/a.md", "python3 -I szerep_guard.py",
                    "cd .mentat/bin/bekotes && python3 -c 'import szerep_engedely as e; e.record(\".\", [], \"x\")'",
                    "python3 -m szerep_dontes", "echo x > .mentat/naplo/kerdezve.json"):
            self.assertEqual(self.bash(cmd), "deny", cmd)
        for cmd in ("grep -n post .mentat/bin/bekotes/szerep_guard.py", "git commit -qm 'fix: szerep_guard import'",
                    "python3 -B agy/test_szerep_guard.py"):
            self.assertEqual(self.bash(cmd), "allow", cmd)

    def test_folder_sweep_is_for_this_session_only(self):
        self.post("Grep", {"pattern": "x", "path": str(self.home / "business")}, sid="s7")
        self.assertEqual(self.bash("cat ~/business/x.txt", sid="s7"), "allow")
        self.assertEqual(self.bash("cat ~/business/x.txt", sid="s8"), "ask")

    def test_shared_temp_and_other_config_roots_are_outside(self):  # CISO B-2, B-3
        other = self.home / ".claude-personal" / "plugins"
        other.mkdir(parents=True)
        (self.home / ".config" / "rocky").mkdir(parents=True)
        for cmd in ("cat /private/tmp/claude-other/x.txt", "ls /tmp", "ls /Volumes", "ls %s" % other):
            self.assertEqual(self.bash(cmd), "ask", cmd)
        self.assertEqual(self.bash("ls ~/.claude/plugins"), "allow")  # the active root (HOME/.claude)

    def test_the_sessions_own_scratchpad_is_open_and_only_that(self):
        tmp = Path(tempfile.mkdtemp(dir="/tmp"))
        self.addCleanup(shutil.rmtree, tmp, True)
        mine, other = tmp / "s" / "1" / "scratchpad", tmp / "s" / "2" / "scratchpad"
        for d in (mine, other):
            d.mkdir(parents=True)

        def ask(path, scratch):
            data = dict(self.payload("Read", {"file_path": str(path)}, "bypassPermissions"), scratchpad_dir=scratch)
            out = self.run_guard(data).stdout.strip()
            return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out else "allow"
        self.assertEqual(ask(mine / "a.txt", str(mine)), "allow")
        self.assertEqual(ask(other / "a.txt", str(mine)), "deny")
        self.assertEqual(ask(mine / "a.txt", None), "deny")
        for root in ("/", "/tmp", str(self.home), "relative", 5):  # never the way to open a whole zone
            self.assertEqual(ask(self.home / "business/x.txt", root), "deny", root)

    def test_headless_post_records_nothing(self):
        self.post("Bash", {"command": "cat ~/business/x.txt"}, mode="bypassPermissions")
        self.assertFalse((self.root / ".mentat/engedelyek.json").exists())

    def test_agent_cannot_write_consent_or_log(self):
        for tool, inp in (("Write", {"file_path": str(self.root / ".mentat/engedelyek.json"), "content": "{}"}),
                          ("Edit", {"file_path": ".mentat/ENGEDELYEK.json"}),
                          ("Bash", {"command": "echo '{\"engedelyek\": [{\"ut\": \"/\"}]}' > .mentat/engedelyek.json"}),
                          ("Bash", {"command": "python3 -c \"open('.mentat/engedelyek.json','w')\""}),
                          ("Bash", {"command": "truncate -s0 .mentat/naplo/kivuli.jsonl"})):
            for role in (None, "fejleszto"):
                self.assertEqual(self.d(tool, inp, role), "deny", (role, tool, inp))
        self.assertEqual(self.bash("python3 .mentat/bin/bekotes/szerep_engedely.py lista"), "allow")


class NoRoles(KintBase):
    roles = False

    def test_boundary_without_roles(self):
        self.assertEqual(self.bash("grep -r KEY ~/code"), "ask")
        self.assertEqual(self.bash("git push origin main"), "allow")  # no role rules without roles


class FleetAgent(KintBase):
    def test_own_bridge_allowed_other_agents_asked(self):
        (self.root / ".claude").mkdir(exist_ok=True)
        (self.root / ".claude" / "fleet.json").write_text(json.dumps({"agent": "rocky"}), encoding="utf-8")
        for name in ("rocky", "paul"):
            (self.home / ".config" / name / "sub-etha").mkdir(parents=True)
        for cmd in ("node ~/.config/rocky/sub-etha/send.mjs --chat 1 --text-stdin",
                    "set -a; . ~/.config/rocky/telegram.env; set +a"):
            self.assertEqual(self.bash(cmd), "allow", cmd)
        self.assertEqual(self.bash("cat ~/.config/paul/telegram.env"), "deny")  # headless: fleet
        self.assertEqual(self.bash("cat ~/.config/rocky/claude-auth.env"), "deny")  # own folder, but a secret (B-4)


class Relative(KintBase):
    """A path may leave the folder without starting at the root: `../`, `file:/x`, a `..` inside a Glob."""
    def test_it_is_outside_in_every_tool(self):
        for tool, inp in (("mcp__fs__read_file", {"path": "../code/other/.env"}),
                          ("mcp__fs__read_file", {"path": "agy/../../business/x.txt"}),
                          ("mcp__fs__read_many", {"paths": ["agy/a.md", "../business/x.txt"]}),
                          ("mcp__fs__list", {"path": ".."}), ("LSP", {"filePath": "../business/x.txt"}),
                          ("WebFetch", {"url": "file:%s/business/x.txt" % self.home}),
                          ("WebFetch", {"url": "FILE://localhost%s/business/x.txt" % self.home}),
                          ("WebFetch", {"url": "file://%s/agent/%%2e%%2e/business/x.txt" % self.home}),
                          ("Glob", {"pattern": "../*"}), ("Glob", {"pattern": "agy/**/../../../business/*"}),
                          ("Glob", {"pattern": "../business/*.txt", "path": "."})):
            self.assertEqual(self.d(tool, inp), "ask", (tool, inp))

    def test_inside_the_folder_stays_free(self):
        for tool, inp in (("mcp__fs__read_file", {"path": "agy/../agy/a.md"}), ("LSP", {"filePath": "agy/a.md"}),
                          ("mcp__notes__search", {"query": "see ... and a..b, version 1..2"}), ("Glob", {"pattern": "agy/../agy/*.md"}),
                          ("mcp__gh__compare", {"range": "main..HEAD"}), ("Glob", {"pattern": "**/*.md"})):
            self.assertEqual(self.d(tool, inp), "allow", (tool, inp))


if __name__ == "__main__":
    unittest.main()
