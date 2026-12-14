"""Az almappás ágens szövegei: a new-agent skill sparse-mintái ugyanazok, mint a kódé
(fleet.in_repo.sparse_patterns), a leírt parancs létezik, és a flotta-szabály kimondja, hogy
ágensmappán belül nincs worktree."""
import _hermetic  # noqa: F401  (első import: HOME → tmp, lásd tests/_hermetic.py)
import io
import re
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from fleet import TEMPLATES_DIR, cli, in_repo

SKILL = Path(__file__).resolve().parents[1] / "plugin" / "skills" / "new-agent" / "SKILL.md"


class Texts(unittest.TestCase):
    def setUp(self):
        self.skill = SKILL.read_text(encoding="utf-8")

    def test_the_skill_sparse_patterns_are_the_codes(self):
        m = re.search(r"sparse-checkout set --no-cone (.+)", self.skill)
        self.assertIsNotNone(m, "a skill nem írja le a sparse-checkoutot")
        self.assertEqual(m.group(1).split(), in_repo.sparse_patterns("<név>"))

    def test_the_skill_names_an_existing_command_and_keeps_the_default(self):
        self.assertIn("fleet new-agent <név> --in-repo", self.skill)
        self.assertIn("Az alapút továbbra is az önálló repó", self.skill)
        with redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as e:
                cli.main(["new-agent", "--help"])
        self.assertEqual(e.exception.code, 0)

    def test_the_rule_forbids_a_worktree_inside_an_agent_folder(self):
        rules = (TEMPLATES_DIR / "rules" / "fleet.md.tmpl").read_text(encoding="utf-8")
        self.assertIn("Worktree-t ágensmappán belül ne hozz létre", rules)
        self.assertIn("worktree-in-agent", rules)


if __name__ == "__main__":
    unittest.main()
