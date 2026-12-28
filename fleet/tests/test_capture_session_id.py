"""A session.id az always-on ágensé: egy általa indított egyszeri `claude -p` nem veheti át
(2026-12-28: a híd a próba transzkriptjét figyelte, és háromszor azt írta, nem jött meg az üzenet;
az újraindítás is a próbát folytatta). A folyamat-fát egy ál-`ps` adja, a hook a termelő szkript."""
from __future__ import annotations
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import pytest  # noqa: F401  (repo konvenció: unittest és pytest alatt is fut)

HOOK = Path(__file__).resolve().parents[1] / "bin" / "capture-session-id.sh"
AGENT = ("claude", "/home/a/.local/bin/claude --dangerously-skip-permissions --remote-control agent --model opus")
SHELL = ("bash", "/bin/bash -c python3 mentat_upgrade.py apply --yes")
UNIT = ("sh", "/bin/sh -c set -a; claude --resume x || exec claude")
TMUX = ("tmux: server", "/usr/bin/tmux new-session -d -s agent")
PS = """#!/bin/sh
# ps -ww -o args= -p N | ps -o comm= -p N | ps -o ppid= -p N — a fa sorai a legközelebbi őstől
case "$*" in *args=*) f=args ;; *comm=*) f=comm ;; *) f=ppid ;; esac
for p; do :; done
n=$((p - 90000000)); [ "$n" -gt 0 ] || n=0   # a hook valódi szülője = a fa 0. sora
[ "$f" = ppid ] && { [ -e "$TREE/$((n + 1)).comm" ] && echo $((90000001 + n)) || echo 1; exit 0; }
cat "$TREE/$n.$f" 2>/dev/null
"""


@unittest.skipIf(os.name == "nt", "POSIX hook")
class TestCaptureSessionId(unittest.TestCase):
    def pinned(self, *tree):
        """A hook lefut a megadott ősökkel (legközelebbi elöl); mi áll utána a session.id-ben."""
        home = Path(tempfile.mkdtemp(prefix="fleet-capture-"))
        (home / "bin").mkdir(); (home / "tree").mkdir()
        (home / "bin" / "ps").write_text(PS); (home / "bin" / "ps").chmod(0o755)
        for i, (comm, args) in enumerate(tree):
            (home / "tree" / f"{i}.comm").write_text(comm + "\n")
            (home / "tree" / f"{i}.args").write_text(args + "\n")
        pin = home / ".config" / "agent" / "session.id"
        pin.parent.mkdir(parents=True); pin.write_text("agent-session")
        r = subprocess.run(["sh", str(HOOK)], capture_output=True, text=True, timeout=30, env={
            "PATH": f"{home}/bin:{os.environ['PATH']}", "HOME": str(home), "TREE": str(home / "tree"),
            "FLEET_AGENT": "agent", "CLAUDE_CODE_SESSION_ID": "new-session"})
        self.assertEqual(r.returncode, 0, r.stderr)
        return pin.read_text()

    def test_the_agent_itself_is_pinned(self):
        self.assertEqual(self.pinned(AGENT, UNIT, TMUX), "new-session")

    def test_a_print_mode_probe_does_not_take_the_pin(self):
        for args in ("claude -p question", "claude --print question", "claude --model opus -p"):
            self.assertEqual(self.pinned(("claude", args), UNIT, TMUX), "agent-session", args)

    def test_a_claude_under_the_agents_claude_does_not_take_the_pin(self):
        self.assertEqual(self.pinned(("claude", "claude --model opus"), SHELL, AGENT, UNIT, TMUX), "agent-session")

    def test_a_fork_still_does_not_take_the_pin(self):
        self.assertEqual(self.pinned(("claude", "claude --fork-session"), UNIT, TMUX), "agent-session")


if __name__ == "__main__":
    unittest.main()
