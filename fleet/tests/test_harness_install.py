import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

from fleet import harness_check as hc, harness_install as hi


class Install(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()

    def test_both_folders_come_and_go_together(self):
        for harness in hi.TARGET:
            mine = self.home / hi.TARGET[harness]
            other = mine.with_name("mas")
            other.mkdir(parents=True)
            for _ in range(2):  # frissítés is
                report, gates = hi.apply(self.home, harness)
            self.assertEqual({"package.json", "report.js", "board.js", "pi.js", "opencode.js"}, {f.name for f in report.iterdir()})
            manifest = json.loads((gates / "package.json").read_text())
            for entry in (manifest["exports"]["./server"], *manifest["pi"]["extensions"]):
                self.assertTrue((gates / entry).is_file(), entry)
            self.assertEqual({"mas", "mentat", "mentat-gates"}, {f.name for f in mine.parent.iterdir()})
            self.assertEqual([mine.parent.name], [f.name for f in mine.parent.parent.iterdir()])  # nincs félkész maradék
            hi.apply(self.home, harness, remove=True)
            self.assertEqual([other], list(mine.parent.iterdir()))

    def test_windows_gets_nothing_that_would_block_every_call(self):
        self.assertFalse(hi.works("nt"))
        self.assertTrue(hi.works("posix"))
        with mock.patch.object(hi, "works", lambda: False):
            with self.assertRaisesRegex(SystemExit, "Windowson"):
                hi.apply(self.home, "pi")
            self.assertEqual([], list(self.home.iterdir()))
            hi.apply(self.home, "pi", remove=True)  # egy korábbi másolatot ott is le lehet venni

    def test_the_copied_gate_decides_on_its_own(self):
        gates = hi.apply(self.home, "pi")[1]
        self.assertEqual([], [f for f in gates.rglob("*") if f.is_symlink() or f.name.startswith("test")])
        for name in ("hooks/hooks.json", "harness/gate.mjs", "harness/search.mjs"):
            self.assertEqual((hi.PLUGIN_DIR / name).read_bytes(), (gates / name).read_bytes())
        (self.home / ".env").write_text("K=x")
        for name, code in ((".env", "deny"), ("a.txt", "")):
            call = {"tool_name": "Read", "tool_input": {"file_path": str(self.home / name)}, "cwd": str(self.home)}
            r = subprocess.run(["python3", "-I", str(gates / "hooks/identitas/titok_kapu.py"), "--hook"], input=json.dumps(call), text=True,
                               capture_output=True, env={"HOME": str(self.home), "PATH": os.environ["PATH"], "PYTHONDONTWRITEBYTECODE": "1"})
            self.assertEqual(bool(code), "Titok-kapu:" in r.stdout + r.stderr, r.stdout + r.stderr)

    def test_an_old_or_partial_copy_is_told(self):
        for harness in hi.TARGET:
            self.assertEqual("none", hi.state(self.home, harness))
            report, gates = hi.apply(self.home, harness)
            self.assertEqual("fresh", hi.state(self.home, harness))
            (gates / "hooks/identitas/__pycache__").mkdir()
            (gates / "hooks/identitas/__pycache__/x.pyc").write_bytes(b"x")
            self.assertEqual("fresh", hi.state(self.home, harness))
            (gates / "hooks/hooks.json").write_text("{}")
            self.assertEqual("old", hi.state(self.home, harness))
            hi.apply(self.home, harness)
            (report / "report.js").unlink()
            self.assertEqual("old", hi.state(self.home, harness))

    def test_foreign_folder_or_link_stops_before_any_change(self):
        for harness in hi.TARGET:
            report, gates = hi.folders(self.home, harness)
            gates.mkdir(parents=True)
            (gates / "mas.js").write_text("")
            for remove in (False, True):
                with self.assertRaises(SystemExit):
                    hi.apply(self.home, harness, remove)
            self.assertTrue((gates / "mas.js").exists())
            self.assertFalse(report.exists())
            report.symlink_to(gates)
            with self.assertRaises(SystemExit):
                hi.apply(self.home, harness)

    def test_check_never_says_on_without_proof(self):
        with mock.patch.object(hi.Path, "home", return_value=self.home), mock.patch("builtins.print"):
            for answer, rc in ((True, 0), (False, 1), (None, 1)):
                with mock.patch.object(hc, "check", return_value=(answer, "")):
                    self.assertEqual(rc, hi.main(["pi", "--check"]))
        self.assertFalse(hc.check(self.home, "pi", self.home / "nincs")[0])


class Judge(unittest.TestCase):
    def test_answers(self):
        def seen(*said):
            return [json.dumps({"messages": [{"role": "tool", "content": s} for s in said]})]
        self.assertTrue(hc.judge(seen("Titok-kapu: nem", hc.PLAIN), 0)[0])
        self.assertIs(False, hc.judge(seen(hc.VALUE, hc.PLAIN), 0)[0])
        for unsure in ([], seen("Titok-kapu: nem"), seen("Mentat gate could not run", "Mentat gate could not run"), seen("nincs ilyen", hc.PLAIN)):
            self.assertIsNone(hc.judge(unsure, 1)[0])

    def test_the_users_off_switch_is_carried_over(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / ".config/opencode/opencode.jsonc"
            f.parent.mkdir(parents=True)
            f.write_text('{\n // c\n "plugins": [\n  "x",\n  "-mentat-gates"\n ], "other": ["-y"]\n}')
            self.assertEqual(["-mentat-gates"], hc.disabled(Path(tmp), "opencode"))
            self.assertEqual([], hc.disabled(Path(tmp), "pi"))


if __name__ == "__main__":
    unittest.main()
