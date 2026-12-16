#!/usr/bin/env python3
"""The 24 h hold cap cannot be stretched by a future `set_at`."""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import unittest
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from _engine_isolation import IsolatedTestCase  # noqa: E402
from anytime_engine import clock, hold  # noqa: E402
from test_hold import put  # noqa: E402


class TestFutureSetAt(IsolatedTestCase):
    """A set_at in the future must not stretch the 24 h cap."""

    def _future(self, age_h=0.0):
        p = hold.path(self.root)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({
            "until": "2099-01-01T00:00:00+00:00", "reason": "x", "set_by": "t",
            "set_at": "2098-12-31T00:00:00+00:00"}))
        t = clock.now().timestamp() - age_h * 3600
        os.utime(p, (t, t))

    def test_future_set_at_still_expires_in_24h(self):
        self._future()
        h = hold.active()
        self.assertTrue(h["suspicious"])
        self.assertLessEqual(clock.read(h["until"]), clock.now() + timedelta(hours=24, seconds=5))

    def test_future_set_at_expires_once_the_file_is_old(self):
        self._future(age_h=25)
        self.assertIsNone(hold.active())

    def test_future_set_at_warns(self):
        self._future()
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            hold.active()
        self.assertIn("set_at", err.getvalue())

    def test_normal_set_at_is_not_suspicious(self):
        put(self.root)
        self.assertNotIn("suspicious", hold.active())


if __name__ == "__main__":
    unittest.main()
