"""A renderelt launcher után a claude környezetében csak a kijelölt forrás tokenje van.

Három forrás versenyzett: a claude-auth.env (a kijelölt), a systemd user manager környezete és a
közös tmux-szerver globális környezete (amit az elsőként induló unit öröklött), valamint a
credential-fájl. Egy `fleet login` után az ágens így a régi, környezetből örökölt tokenen maradhatott.
A teszt a VALÓDI sablonból renderelt pane-parancsot futtatja /bin/sh-val, a claude helyén egy
csonkkal, ami kiírja, milyen tokent kapott."""
from __future__ import annotations
import _hermetic  # noqa: F401  (első import: HOME → tmp)
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from fleet import registry, render, TEMPLATES_DIR

TMPL = (TEMPLATES_DIR / "agent.service.tmpl").read_text()
VAR = "CLAUDE_CODE_OAUTH_TOKEN"


def _script(unit: str, home: Path) -> str:
    line = next(ln for ln in unit.splitlines() if ln.startswith("ExecStart="))
    body = line.split("/bin/sh -c '", 1)[1].rsplit("'", 1)[0]
    return body.replace("%h", str(home))


class LauncherTokenSource(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="fleet-launcher-"))
        self.work = self.home / "w"
        (self.home / ".local" / "bin").mkdir(parents=True)
        (self.home / ".config" / "probe").mkdir(parents=True)
        self.work.mkdir()
        self.out = self.home / "seen"
        stub = self.home / ".local" / "bin" / "claude"
        stub.write_text(f'#!/bin/sh\nprintf "%s" "${{{VAR}:-<nincs>}}" > {self.out}\n')
        stub.chmod(0o755)
        entry = registry.normalize({"agent": "probe", "workdir": str(self.work), "model": "sonnet",
                                    "description": "Próba", "bridge": {"unit": "probe-bridge.service"}})
        self.script = _script(render.render_unit(entry, template=TMPL), self.home)

    def tearDown(self):
        shutil.rmtree(self.home)

    def seen(self, inherited: str | None) -> str:
        env = {"PATH": "/usr/bin:/bin", "HOME": str(self.home)}
        if inherited:
            env[VAR] = inherited          # a systemd manager / a tmux-szerver öröksége
        subprocess.run(["/bin/sh", "-c", self.script], env=env, check=True, timeout=20)
        return self.out.read_text()

    def test_inherited_token_never_reaches_claude_without_a_designated_source(self):
        self.assertEqual(self.seen("OLD-INHERITED"), "<nincs>")   # a credential-fájl dönt

    def test_claude_auth_env_is_the_only_token(self):
        (self.home / ".config" / "probe" / "claude-auth.env").write_text(f"{VAR}=FROM-AUTH-FILE\n")
        self.assertEqual(self.seen("OLD-INHERITED"), "FROM-AUTH-FILE")

    def test_unit_env_unsets_the_token_too(self):
        unit = render.render_unit(registry.normalize({"agent": "probe", "workdir": "/w", "description": "P"}),
                                  template=TMPL)
        unset = next(ln for ln in unit.splitlines() if "UnsetEnvironment=" in ln)
        self.assertIn(VAR, unset.split())


if __name__ == "__main__":
    unittest.main()
