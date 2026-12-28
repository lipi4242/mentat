"""Őr: a tesztfutás nem ír a valódi HOME `.config/fleet` alá.

A `zz` előtag miatt a `unittest discover` utolsónak futtatja, így a teljes
futás alatti változást látja. A `_hermetic` nélkül (vagy ha egy útvonal
importkor a valódi HOME-ból számolódik) piros."""
from __future__ import annotations
import _hermetic  # noqa: F401  (az első import: HOME → tmp)
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import pytest  # noqa: F401  (repo konvenció: unittest és pytest alatt is fut)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import fleet  # noqa: E402


def _under(p: Path, root: Path) -> bool:
    p = Path(p).resolve()
    return p == root or root in p.parents


class TestHermeticGuard(unittest.TestCase):
    def test_real_home_config_fleet_unchanged(self):
        after = _hermetic.snapshot(_hermetic.GUARDED)
        changed = _hermetic.changed(_hermetic.BEFORE, after)  # live state/*.lock is not ours
        self.assertEqual(changed, [], f"a futás írt ide: {_hermetic.GUARDED}")

    def test_real_claude_settings_unchanged(self):
        after = _hermetic.claude_settings_stat(list(_hermetic.CLAUDE_BEFORE))
        changed = sorted(k for k in set(after) | set(_hermetic.CLAUDE_BEFORE)
                         if after.get(k) != _hermetic.CLAUDE_BEFORE.get(k) and "bak" not in k)
        self.assertEqual(changed, [], "a futás egy valódi Claude-beállításhoz nyúlt (vagy egy élő session írta)")

    def test_titok_kapu_targets_inside_test_home(self):
        from fleet import titok_telepit
        for r in titok_telepit.roots(Path.home()):
            self.assertTrue(_under(r, _hermetic.TEST_HOME), f"a titok-kapu ide telepítene: {r}")

    def test_paths_do_not_point_into_real_home(self):
        real = _hermetic.REAL_HOME
        for name, p in [("registry_pointer_file()", fleet.registry_pointer_file()),
                        ("CONFIG_DIR", fleet.CONFIG_DIR)]:
            self.assertFalse(_under(p, real), f"{name} a valódi HOME alá mutat: {p}")

    def test_live_tmux_sessions_and_services_are_out_of_reach(self):
        live = Path("/tmp") / f"tmux-{os.getuid()}"
        self.assertNotIn("TMUX", os.environ)
        self.assertFalse(_under(Path(os.environ["TMUX_TMPDIR"]) / live.name, live))
        self.assertFalse(Path(os.environ["XDG_RUNTIME_DIR"]).exists())
        if shutil.which("tmux"):
            r = subprocess.run(["tmux", "list-sessions", "-F", "#{session_name}"], capture_output=True, text=True)
            self.assertEqual([s for s in r.stdout.split() if not s.startswith("seedtest-")], [])


if __name__ == "__main__":
    unittest.main()
