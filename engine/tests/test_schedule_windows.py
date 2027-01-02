#!/usr/bin/env python3
"""schedule on Windows: a per-user Task Scheduler task (hourly, a missed run made up, no
administrator rights), its settings next to the state, --uninstall that leaves nothing behind,
and setup / --doctor that know it. schtasks is a fake: no test registers a real task.

Compatible with both pytest and direct execution (stdlib unittest).
"""
from __future__ import annotations

import json
import os
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

try:
    import pytest  # noqa: F401
except Exception:  # pragma: no cover
    pytest = None

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from _engine_isolation import IsolatedTestCase  # noqa: E402
from test_schedule_launchd import _MacCase  # noqa: E402
from test_setup import SetupCase  # noqa: E402
from anytime_engine import schedule, tick, wintask  # noqa: E402

UNIT = "anytime-bot-hourly"
NS = "{http://schemas.microsoft.com/windows/2004/02/mit/task}"


class _WinCase(_MacCase):
    def setUp(self):
        super().setUp()
        schedule.PLATFORM = "win32"
        wintask.RUNNER = lambda cmd: self.calls.append(list(cmd)) or 0

    def field(self, name):
        root = ET.fromstring((self.agents / f"{UNIT}.xml").read_bytes())
        return [e.text for e in root.iter(NS + name)]


class TestTask(_WinCase):
    def test_install_registers_an_hourly_task_for_this_user_only(self):
        rc, out = self.install()
        self.assertEqual(rc, 0, out)
        xml = self.agents / f"{UNIT}.xml"
        self.assertEqual(self.calls, [["schtasks", "/Create", "/TN", f"Mentat\\{UNIT}", "/XML", str(xml), "/F"]])
        self.assertIn(f"enabled {UNIT}", out)
        self.assertEqual(self.field("Interval"), ["PT1H"])
        self.assertEqual(self.field("StartWhenAvailable"), ["true"])         # asleep at the hour: runs at wake
        self.assertEqual(self.field("DisallowStartIfOnBatteries"), ["false"])
        self.assertEqual(self.field("RunLevel"), ["LeastPrivilege"])
        self.assertEqual(self.field("WorkingDirectory"), [str(self.root.resolve())])

    def test_the_task_runs_the_tick_with_its_settings_and_logs_what_it_prints(self):
        self.install()
        conf = self.agents / f"{UNIT}.task.json"
        self.assertIn(str(conf), self.field("Arguments")[0])
        doc = json.loads(conf.read_text(encoding="utf-8"))
        self.assertEqual(doc["argv"][1:], ["-m", "anytime_engine.tick", "hourly", "--lock"])
        self.assertEqual(doc["env"]["ANYTIME_PLUGINS"], "a.concerns")
        code = "import os, sys; print('ran', os.environ['ANYTIME_PLUGINS']); print('bad', file=sys.stderr); sys.exit(3)"
        conf.write_text(json.dumps({**doc, "argv": [sys.executable, "-c", code]}), encoding="utf-8")
        before = dict(os.environ)
        self.assertEqual(wintask.main([str(conf)]), 3)                       # the task shows the tick's result
        log = (self.root / "data" / "logs" / "anytime-tick.log").read_text(encoding="utf-8")
        self.assertIn("ran a.concerns", log)
        self.assertIn("bad", log)
        self.assertEqual(before, dict(os.environ))

    def test_a_folder_name_with_spaces_and_an_ampersand_survives(self):
        self.agents = self.root / "Kovács & fia"
        self.assertEqual(self.install()[0], 0)
        self.assertIn(f'"{self.agents / (UNIT + ".task.json")}"', self.field("Arguments")[0])

    def test_a_refused_registration_is_not_reported_as_enabled(self):
        wintask.RUNNER = lambda cmd: 1
        rc, out = self.install()
        self.assertNotEqual(rc, 0)
        self.assertNotIn(f"enabled {UNIT}", out)

    def test_dry_run_writes_nothing_and_shows_the_command(self):
        rc, out = self.run_main("--plugins", "a.concerns", "--name", "bot")
        self.assertEqual(rc, 0)
        self.assertIn("schtasks /Create", out)
        self.assertFalse(self.agents.exists())
        self.assertEqual(self.calls, [])

    def test_uninstall_removes_the_task_and_its_files_twice_is_fine(self):
        self.install()
        for said in ("removed", "nothing to remove"):
            rc, out = self.run_main("--name", "bot", "--uninstall")
            self.assertEqual(rc, 0)
            self.assertIn(said, out)
        self.assertEqual(self.calls[-1], ["schtasks", "/Delete", "/TN", f"Mentat\\{UNIT}", "/F"])
        self.assertEqual(list(self.agents.iterdir()), [])


class TestExecutor(IsolatedTestCase):
    def test_a_recorded_python3_command_runs_with_this_python(self):
        """On Windows `python3` may be only a Store stub that opens a shop window."""
        for system, starts in (("win32", sys.executable), ("linux", "python3 ")):
            with mock.patch.object(tick.sys, "platform", system), mock.patch.object(tick.subprocess, "run") as run:
                tick.shell_executor("python3 -m anytime_cases.deliver")({})
            self.assertTrue(run.call_args.args[0].strip('"').startswith(starts), run.call_args)
            self.assertTrue(run.call_args.args[0].endswith(" -m anytime_cases.deliver"))


class TestSetup(SetupCase):
    def setUp(self):
        super().setUp()
        schedule.PLATFORM = "win32"
        wintask.RUNNER = lambda cmd: 0

    def test_setup_names_the_task_and_doctor_agrees_until_someone_edits_it(self):
        rc, out = self.run_setup("--tz", "Europe/Budapest", "--install")
        self.assertEqual(rc, 0, out)
        self.assertRegex(out, r"timer: .*anytime-.*-hourly\.xml")
        self.assertNotIn("loginctl", out)
        rc, out = self.run_setup("--doctor")
        self.assertEqual(rc, 0, out)
        xml = next(self.units.glob("*.xml"))
        xml.write_text(wintask.read(xml).replace("PT1H</Interval>", "PT9H</Interval>"), encoding="utf-16")
        rc, out = self.run_setup("--doctor")
        self.assertEqual(rc, 1)
        self.assertIn("HAND-EDITED", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
