"""A `run_cmd` alap-időkorlátja: egy beragadó systemctl ne akassza meg a
telepítést és a box-upgrade-et; és a bukott systemctl nem-nulla kilépési kód.
"""
from __future__ import annotations
import _hermetic  # noqa: F401  (első import: HOME → tmp, lásd tests/_hermetic.py)
import argparse
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

import pytest  # noqa: F401  (repo konvenció: unittest és pytest alatt is fut)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fleet import cli, install_flow  # noqa: E402
from fleet.txn import StepFailed, Txn, run_cmd  # noqa: E402
from test_install_txn import Base, _entry  # noqa: E402


class TestCommandTimeout(unittest.TestCase):
    def test_run_cmd_has_a_default_timeout(self):
        import inspect
        d = inspect.signature(run_cmd).parameters["timeout"].default
        self.assertTrue(isinstance(d, (int, float)) and 0 < d <= 600, d)

    def test_stuck_command_becomes_stepfailed_after_timeout(self):
        t0 = time.monotonic()
        with self.assertRaises(StepFailed) as cm:
            Txn(lambda c: run_cmd(c, timeout=0.3)).sh(["sleep", "5"])
        self.assertLess(time.monotonic() - t0, 3)
        self.assertIn("időtúllépés", str(cm.exception))


class TestCliExitCode(Base):
    def test_failing_systemctl_gives_nonzero_exit(self):
        self.fb.fail_on("restart probe.service")
        real = install_flow.install_agent
        with mock.patch.object(cli, "_entry_or_die", lambda a: _entry()), \
                mock.patch.object(install_flow, "install_agent",
                                  lambda e: real(e, **self._args())):
            code = cli.cmd_install(argparse.Namespace(agent="probe", json=True, dry_run=False))
        self.assertNotEqual(code, 0)

    def _args(self):
        from test_install_txn import measure_seq, _proc, pc
        return dict(unit_dir=self.ud, config_dir=self.cfg, registry=self.reg, host="box1",
                    claude_bin=self.fb.claude, sleep=lambda s: None, wait_s=4, stable_s=1,
                    measure=measure_seq(_proc("up", 7)), postcheck_fn=pc("ok"),
                    record_pending=lambda a, t: None, home=self.home,
                    tmux_bin=self.fb.tmux, environ={})


if __name__ == "__main__":
    unittest.main()
