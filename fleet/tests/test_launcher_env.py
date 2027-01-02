"""Az ágens csak a saját env-fájljaiból kap kulcsot: a közös tmux-szerver öröksége nem jut el hozzá.

A VALÓDI sablonból renderelt pane-parancs fut, a claude helyén egy csonkkal, ami a környezetét írja ki."""
from __future__ import annotations
import _hermetic  # noqa: F401  (első import: HOME → tmp)
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from fleet import TEMPLATES_DIR, registry, render
from fleet.launcher_env import ENV_KEEP
from test_launcher_token_source import _script

TMPL = (TEMPLATES_DIR / "agent.service.tmpl").read_text()
FOREIGN = {"CLOUDFLARE_API_TOKEN": "a-masike", "OTHER_BOT_TOKEN": "a-masike", "lower_key": "x",
           "MULTI": "egy\nPATH=/rossz\nketto", "MENTAT_MODEL": "masik-modell", "FLEET_AGENT": "masik"}
MACHINE = {"LANG": "hu_HU.UTF-8", "LC_ALL": "C.UTF-8", "TERM": "tmux-256color", "TMUX": "/tmp/t,1,0", "TMUX_PANE": "%1",
           "XDG_RUNTIME_DIR": "/run/user/1000", "HTTPS_PROXY": "http://proxy:3128", "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "500000"}


class LauncherEnv(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="fleet-launcher-env-"))
        self.addCleanup(shutil.rmtree, self.home)
        self.work = self.home / "w"
        for d in (self.home / ".local/bin", self.home / ".config/probe", self.work):
            d.mkdir(parents=True)
        self.out = self.home / "seen"
        stub = self.home / ".local/bin/claude"
        stub.write_text(f"#!/bin/sh\nenv > {self.out}\nprintf '%s ' \"$@\" > {self.out}.args\n")
        stub.chmod(0o755)
        (self.home / ".config/probe/telegram.env").write_text("TELEGRAM_BOT_TOKEN=sajat\n")
        (self.home / ".config/probe/extra.env").write_text("CLOUDFLARE_ACCOUNT_ID=sajat-fiok\n")

    def run_unit(self, inherited, shell="/bin/sh", **entry):
        e = registry.normalize({"agent": "probe", "workdir": str(self.work), "model": "sonnet", "description": "Próba",
                                "env_files": ["telegram.env"], **entry})
        script = _script(render.render_unit(e, template=TMPL), self.home)
        env = {"PATH": "/usr/bin:/bin", "HOME": str(self.home), **inherited}
        r = subprocess.run([shell, "-c", script], env=env, capture_output=True, text=True, timeout=20)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        return dict(ln.split("=", 1) for ln in self.out.read_text().splitlines() if "=" in ln)

    def shells(self):
        return [s for s in ("/bin/sh", "/bin/dash", "/bin/bash") if os.access(s, os.X_OK)]

    def test_another_agents_keys_do_not_reach_this_one(self):
        for shell in self.shells():
            got = self.run_unit({**FOREIGN, **MACHINE}, shell)
            self.assertEqual({k for k in FOREIGN if k in got}, {"FLEET_AGENT"}, shell)
            self.assertEqual(got["FLEET_AGENT"], "probe")
            self.assertEqual(got["PATH"], "/usr/bin:/bin")
            self.assertIn("--model sonnet", (self.home / "seen.args").read_text())

    def test_the_machines_own_settings_and_the_agents_files_stay(self):
        got = self.run_unit({**FOREIGN, **MACHINE}, extra_env_files=["%h/.config/probe/extra.env"])
        self.assertEqual({k: got.get(k) for k in MACHINE}, MACHINE)
        self.assertEqual((got["TELEGRAM_BOT_TOKEN"], got["CLOUDFLARE_ACCOUNT_ID"]), ("sajat", "sajat-fiok"))

    def test_nothing_to_remove_is_not_an_error(self):
        self.assertEqual(self.run_unit({})["TELEGRAM_BOT_TOKEN"], "sajat")

    def test_the_list_names_no_secret_and_survives_systemd(self):
        self.assertNotRegex(ENV_KEEP, r"TOKEN|KEY|SECRET|PASS|[%$'\"\\\\]")
        self.assertTrue(re.compile(ENV_KEEP))


if __name__ == "__main__":
    unittest.main()
