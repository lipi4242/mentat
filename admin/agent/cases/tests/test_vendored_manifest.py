"""The cases CLI reads and writes mentat.json with the brain's current rules, not 0.3.0's.

The vendored copy was five minors old: it did not know the `roles` section (owner: brain), so
`update("brain", "roles", ...)` was refused, and a broken roles section validated clean.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cases_cli"))

import mentat_manifest as mm  # noqa: E402
import mentat_rules as rules  # noqa: E402


class VendoredManifest(unittest.TestCase):
    def test_the_brain_owns_the_roles_section(self):
        with tempfile.TemporaryDirectory() as root:
            mm.update("brain", "roles", {"installed": ["alice"], "default": "alice"}, root)
            self.assertEqual(mm.load(root)["roles"]["default"], "alice")
            text = (Path(root) / "mentat.json").read_bytes()
        self.assertNotIn(b"\r\n", text)

    def test_a_broken_roles_section_is_an_error(self):
        errors = rules._manifest_errors({"roles": {"installed": ["alice"], "default": "bob"}})
        self.assertIn({"code": "invalid_value", "at": "roles.default"}, errors)


if __name__ == "__main__":
    unittest.main()
