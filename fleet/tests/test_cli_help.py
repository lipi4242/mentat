"""Minden `fleet` parancsnak és minden kapcsolójának van súgója (refactor-terv 9a), és a map,
capabilities és bridge parancsok a saját moduljukban élnek (cli.py csak összeköt).

KÉSŐBB: a kivett parancsok parserei más, most párhuzamosan szerkesztett vagy emberi jóváhagyású
fájlokban vannak (fleet-kritikus: login_cli, titok_cli, plugin_install; incident_cli: a
sec-admin 3. tétele). Ezek súgója külön PR; a kivétel szándékosan parancsra, nem fájlra szól.
"""
import _hermetic  # noqa: F401  (első import: HOME → tmp, lásd tests/_hermetic.py)
import unittest

from fleet import bridge_cli, capabilities_cli, cli, cli_util, fleet_map_cli

LATER = ("fleet login", "fleet secrets", "fleet plugin", "fleet incident")


class TestHelp(unittest.TestCase):
    def test_every_command_and_option_has_help(self):
        gaps = [m for m in cli_util.missing(cli.build_parser()) if not m.startswith(LATER)]
        self.assertEqual(gaps, [])

    def test_the_ones_named_in_the_plan(self):
        rows = list(cli_util._walk(cli.build_parser(), ()))
        self.assertTrue(next(h for p, a, h, _ in rows if p == ("unlock",) and a is None))
        doctor = [a for p, a, _, _ in rows if p == ("doctor",) and a is not None]
        self.assertEqual({o for a in doctor for o in a.option_strings} >= {"--fix", "--json"}, True)
        self.assertEqual([a.dest for a in doctor if not a.help], [])

    def test_missing_finds_a_bare_option(self):
        import argparse
        p = argparse.ArgumentParser()
        s = p.add_subparsers(dest="c")
        x = s.add_parser("v", help="ige"); x.add_argument("--bare")
        s.add_parser("w")
        self.assertEqual(cli_util.missing(p), ["fleet v --bare", "fleet w"])


class TestMoved(unittest.TestCase):
    def test_handlers_live_next_to_their_modules(self):
        p = cli.build_parser()
        for argv, fn in ((["bridge", "status"], bridge_cli.cmd_bridge_status),
                         (["bridge", "rollback", "a"], bridge_cli.cmd_bridge_rollback),
                         (["map", "validate"], fleet_map_cli.cmd_map),
                         (["map", "check", "--root"], fleet_map_cli.cmd_map_check),
                         (["capabilities", "collect"], capabilities_cli.cmd_capabilities)):
            with self.subTest(argv=argv):
                self.assertIs(p.parse_args(argv).fn, fn)
        for gone in ("cmd_map", "cmd_map_audit", "cmd_capabilities", "cmd_bridge_install"):
            self.assertFalse(hasattr(cli, gone), gone)


if __name__ == "__main__":
    unittest.main()
