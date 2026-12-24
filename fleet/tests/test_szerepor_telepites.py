"""#315: a szerep-őr be van kötve (.claude/settings.json), de a checkoutból hiányzik a .mentat/bin
(gitignore-os: merge vagy friss klón nem hozza), vagy egy felvett szerepnek nincs szerepfájlja.
Az ágens ilyenkor csak-olvasó módban áll: a doctor piros sorban mondja, az egylépéses
helyreállítással. Gyártási kód: szerepor.py, doctor.hook_problems_for."""
from __future__ import annotations
import _hermetic  # noqa: F401  (első import: HOME → tmp)
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
os.environ.setdefault("FLEET_MAINTENANCE_DIR", tempfile.mkdtemp(prefix="fleet-test-locks-"))

from fleet import doctor, szerepor  # noqa: E402
from test_truthful_health import _entry  # noqa: E402

GUARD = 'python3 -I "$CLAUDE_PROJECT_DIR"/.mentat/bin/bekotes/szerep_guard.py'
WIRED = {"hooks": {"PreToolUse": [{"matcher": "*", "hooks": [
    {"type": "command", "command": GUARD, "timeout": 10, "onFailure": "block"}]}]}}


def repo(settings=WIRED, roles=("kiado", "fejleszto"), files=("kiado", "fejleszto"), tools=True):
    r = Path(tempfile.mkdtemp())
    (r / ".claude").mkdir()
    (r / ".claude" / "settings.json").write_text(json.dumps(settings))
    m = {"schema": 1, "components": {"brain": {"root": "agy"}}}
    if roles:
        m["roles"] = {"default": roles[0], "installed": list(roles)}
    (r / "mentat.json").write_text(json.dumps(m))
    (r / "agy" / "szerepek").mkdir(parents=True)
    for n in files:
        (r / "agy" / "szerepek" / (n + ".md")).write_text("---\nname: %s\n---\n" % n)
    if tools:
        (r / ".mentat" / "bin" / "bekotes").mkdir(parents=True)
        (r / ".mentat" / "bin" / "bekotes" / "szerep_guard.py").write_text("")
    return r


class SzereporTelepites(unittest.TestCase):
    def test_a_complete_install_has_no_problem(self):
        self.assertEqual(szerepor.problems(repo()), [])

    def test_missing_tools_with_the_hook_wired_is_red_with_the_recovery(self):
        probs = szerepor.problems(repo(tools=False))
        self.assertEqual(len(probs), 1, probs)
        self.assertIn("csak-olvasó", probs[0])
        self.assertIn(".mentat/bin", probs[0])
        self.assertIn("cp -R", probs[0])

    def test_a_missing_role_file_is_red_with_the_recovery(self):
        probs = szerepor.problems(repo(files=("fejleszto",)))
        self.assertEqual(len(probs), 1, probs)
        self.assertIn("kiado", probs[0])
        self.assertIn("mentat_cli.py role-files", probs[0])

    def test_nothing_wired_or_no_roles_is_not_this_checks_business(self):
        self.assertEqual(szerepor.problems(repo(settings={}, tools=False, files=())), [])
        self.assertEqual(szerepor.problems(repo(roles=(), files=())), [])
        self.assertEqual(szerepor.problems(Path(tempfile.mkdtemp())), [])

    def test_doctor_reports_it_among_the_hook_problems(self):
        r = repo(tools=False)
        probs = doctor.hook_problems_for(_entry(workdir=str(r)))
        self.assertTrue(any("csak-olvasó" in p for p in probs), probs)


if __name__ == "__main__":
    unittest.main()
