"""The upgrade stops BEFORE it changes anything when the USER's own concern pack would refuse the new
engine: one refused pack stops every tick, and the engine selftest does not load the USER's packs."""
import _tmp_run  # noqa: F401
import pathlib
import tempfile
import unittest

import mentat_upgrade_packs as mp


class OwnPacks(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp())

    def pack(self, body, name="sajat"):
        folder = self.root.joinpath(*name.split("."))
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "__init__.py").write_text(body, encoding="utf-8")
        return mp.problem(self.root, [name], "0.9.0")

    def test_a_range_that_stops_below_the_new_engine_blocks_with_the_exact_fix(self):
        for upper in ("0.9", "0.8", "0.9.0"):
            text = self.pack('ANYTIME_PLUGIN = {"name": "sajat", "engine": ">=0.4,<%s"}\n' % upper)
            self.assertIn("sajat/__init__.py", text)
            self.assertIn('"<0.10"', text)

    def test_a_range_that_admits_it_passes(self):
        for spec in (">=0.4,<0.10", ">=0.4", ">=0.4,<1.0", "<0.9.1"):
            self.assertIsNone(self.pack('ANYTIME_PLUGIN = {"name": "sajat", "engine": "%s"}\n' % spec), spec)

    def test_what_cannot_be_read_is_left_to_the_engine(self):
        for body in ("", "ANYTIME_PLUGIN = make()\n", "ANYTIME_PLUGIN = {'engine': 3}\n", "def broken(\n", "ANYTIME_PLUGIN = []\n"):
            self.assertIsNone(self.pack(body), body)
        self.assertIsNone(mp.problem(self.root, ["nincs"], "0.9.0"))

    def test_the_shipped_packs_move_with_the_engine(self):
        self.assertIsNone(self.pack('ANYTIME_PLUGIN = {"engine": "<0.9"}\n', "anytime_cases"))

    def test_a_dotted_package_is_found(self):
        self.assertIn("csomagok/a/__init__.py", self.pack('ANYTIME_PLUGIN = {"engine": "<0.9"}\n', "csomagok.a"))

    def test_the_pack_is_never_imported(self):
        marker = self.root / "lefutott"
        self.pack('open(%r, "w")\nANYTIME_PLUGIN = {"engine": "<0.9"}\n' % str(marker))
        self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()
