"""Egy olvasó a box todo-konvenciójához (fleet.todo_box), és ugyanazt tudja, mint a motor és a híd:
XDG_CONFIG_HOME/todo előnyben, `export ` és idézőjel az env/handles soraiban, a token 0600 és egy sor.
A tábla ugyanazt a fixture-t futtatja a todo_box-on és a motor `settings._box` + `_read_token_file`-ján;
a híd (bridge/lib/todo-config.mjs `readToken`) elvárása ugyanez a `bridge` oszlop."""
from __future__ import annotations
import _hermetic  # noqa: F401
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fleet import precheck_todo as pt, todo_box, wake

ENGINE = Path(__file__).resolve().parents[2] / "engine" / "release" / "src"
if ENGINE.is_dir():
    sys.path.insert(0, str(ENGINE))
try:
    from anytime_todo import settings as engine
except Exception:  # a motor nincs a csomagban: a paritás-tábla kimarad
    engine = None

# (név, fájlok a todo/ alatt, XDG-ben-e, token mód, ágens) -> api, handle, token állapota
OK, LOOSE, MULTI, MISSING = "ok", "loose", "multi", "missing"
TABLE = [
    ("plain", {"env": "TODO_API=https://a.example/api/", "handles": "ag=h1", "h1.token": "tok\n"}, False, 0o600, "ag", ("https://a.example/api", "h1", OK)),
    ("export and quotes", {"env": 'export TODO_API="https://a.example"', "handles": "export ag='h1'", "h1.token": "tok"}, False, 0o600, "ag", ("https://a.example", "h1", OK)),
    ("xdg wins", {"env": "TODO_API=https://x.example", "h1.token": "tok"}, True, 0o600, "h1", ("https://x.example", "h1", OK)),
    ("agent is the handle", {"env": "TODO_API=https://a.example", "ag.token": "tok"}, False, 0o600, "ag", ("https://a.example", "ag", OK)),
    ("group-readable", {"env": "TODO_API=https://a.example", "ag.token": "tok"}, False, 0o640, "ag", ("https://a.example", "ag", LOOSE)),
    ("world-readable", {"env": "TODO_API=https://a.example", "ag.token": "tok"}, True, 0o644, "ag", ("https://a.example", "ag", LOOSE)),
    ("two lines", {"env": "TODO_API=https://a.example", "ag.token": "a\nb\n"}, False, 0o600, "ag", ("https://a.example", "ag", MULTI)),
    ("empty", {"env": "TODO_API=https://a.example", "ag.token": "\n"}, False, 0o600, "ag", ("https://a.example", "ag", MULTI)),
    ("no token file", {"env": "TODO_API=https://a.example"}, False, 0o600, "ag", ("https://a.example", "ag", MISSING)),
]


class Box(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.root, True)
        self.home = self.root / "home"; self.xdg = self.root / "xdg"
        self.home.mkdir()
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": "", "TODO_API": "", "TODO_HANDLE": "", "FLEET_AGENT": ""})
        patch.start(); self.addCleanup(patch.stop)

    def lay(self, files, xdg, mode):
        d = (self.xdg if xdg else self.home / ".config") / "todo"
        d.mkdir(parents=True)
        for name, text in files.items():
            (d / name).write_text(text)
            if name.endswith(".token"):
                (d / name).chmod(mode)
        if xdg:
            os.environ["XDG_CONFIG_HOME"] = str(self.xdg)
        return d

    def fleet_view(self, agent):
        handle = todo_box.handle_of(agent, self.home)
        try:
            tok = todo_box.token(handle, self.home)
        except todo_box.TokenProblem as e:
            return todo_box.api(self.home), handle, MULTI if "egy token" in str(e) else LOOSE
        return todo_box.api(self.home), handle, OK if tok else MISSING

    def test_table_against_the_expectations_of_the_engine_and_the_bridge(self):
        for name, files, xdg, mode, agent, want in TABLE:
            with self.subTest(name):
                self.setUp()
                self.lay(files, xdg, mode)
                self.assertEqual(self.fleet_view(agent), want)

    @unittest.skipIf(engine is None, "no engine on this checkout")
    def test_table_matches_the_engine(self):
        for name, files, xdg, mode, agent, want in TABLE:
            with self.subTest(name):
                self.setUp()
                self.lay(files, xdg, mode)
                with mock.patch.dict(os.environ, {"FLEET_AGENT": agent, "HOME": str(self.home)}), \
                        mock.patch.object(Path, "home", return_value=self.home):
                    box = engine._box(None)
                    state = MISSING
                    if box.get("token_file"):
                        try:
                            engine._read_token_file(Path(box["token_file"]))
                            state = OK
                        except engine.TodoConfigError as e:
                            state = MULTI if "exactly one" in str(e) else LOOSE
                self.assertEqual((box.get("api", "").rstrip("/") or None, box.get("handle"), state), want)

    def test_precheck_and_wake_honour_xdg_and_refuse_a_loose_token(self):
        self.lay({"env": "TODO_API=https://a.example", "ag.token": "tok"}, True, 0o600)
        self.assertEqual(pt._todo_cfg("ag", self.home), ("https://a.example", "tok"))
        (self.xdg / "todo" / "ag.token").chmod(0o644)
        with self.assertRaises(todo_box.TokenProblem) as cm:
            pt._todo_cfg("ag", self.home)
        self.assertIn("chmod 600", str(cm.exception))
        out = pt.todo_events("ag", None, None, self.home)
        self.assertIn("chmod 600", out["skipped"])
        self.assertIsNone(wake.principal_id("x", "ag", self.home))


if __name__ == "__main__":
    unittest.main()
