#!/usr/bin/env python3
"""status prints one todo wiring warning when the todo is configured but its pack is not loaded.

Compatible with both pytest and direct execution (stdlib unittest).
"""
from __future__ import annotations

import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

try:
    import pytest  # noqa: F401
except Exception:  # pragma: no cover
    pytest = None

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from anytime_engine import status, todo_wiring  # noqa: E402

_KEYS = ("ANYTIME_PLUGINS", "TODO_API", "TODO_HANDLE", "TODO_TOKEN_FILE", "FLEET_AGENT",
         "HOME", "XDG_CONFIG_HOME", "MENTAT_ROOT", "ANYTIME_REPO_ROOT")
SECRET = "s3cret-token-value"


class Wiring(unittest.TestCase):
    def setUp(self):
        self.saved = {k: os.environ.get(k) for k in _KEYS}
        for k in _KEYS:
            os.environ.pop(k, None)
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        os.environ["HOME"] = str(self.tmp / "home")
        (self.tmp / "home").mkdir()
        self.root = self.tmp / "repo"
        self.root.mkdir()

    def tearDown(self):
        for k, v in self.saved.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)

    def configure(self):
        os.environ["TODO_API"] = "https://todo.example/api/todo/v1"
        os.environ["TODO_HANDLE"] = "alice"
        os.environ["TODO_TOKEN_FILE"] = str(self.tmp / "tok")
        (self.tmp / "tok").write_text(SECRET)

    def test_configured_and_loaded_is_silent(self):
        self.configure()
        self.assertIsNone(todo_wiring.warning(self.root, ["anytime_todo", "anytime_cases"]))

    def test_configured_not_loaded_warns_with_fix(self):
        self.configure()
        w = todo_wiring.warning(self.root, ["anytime_cases"])
        self.assertIn("sync-to.sh --pack todo", w)
        self.assertIn("todo-pack.md", w)
        self.assertNotIn(SECRET, w)
        self.assertNotIn("alice", w)
        self.assertNotIn("todo.example", w)
        self.assertNotIn("\n", w)

    def test_not_configured_is_silent(self):
        self.assertIsNone(todo_wiring.warning(self.root, []))
        os.environ["TODO_API"] = "https://todo.example/api/todo/v1"    # no handle
        self.assertIsNone(todo_wiring.warning(self.root, []))

    def test_env_plugins_count_as_loaded(self):
        self.configure()
        os.environ["ANYTIME_PLUGINS"] = "anytime_todo"
        self.assertIsNone(todo_wiring.warning(self.root, []))

    def test_status_prints_one_line_with_manifest(self):
        self.configure()
        (self.root / "mentat.json").write_text(json.dumps(
            {"schema": 1, "components": {"engine": {"plugins": ["anytime_cases"]}}}))
        os.environ["MENTAT_ROOT"] = os.environ["ANYTIME_REPO_ROOT"] = str(self.root)
        buf = io.StringIO()
        with redirect_stdout(buf):
            status.main([])
        lines = [x for x in buf.getvalue().splitlines() if x.startswith("todo:")]
        self.assertEqual(len(lines), 1)
        self.assertNotIn(SECRET, buf.getvalue())


if __name__ == "__main__":
    unittest.main()
