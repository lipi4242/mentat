"""The vendored bekotes.py puts no folder that does not exist on sys.path.

Installed, .mentat/bin/bekotes/ has no sibling manifest/: the reference-tree fallback must stay
off sys.path there. Put first anyway, an empty slot ahead of the stdlib would let a json.py that
later appears in it shadow the real one.
"""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

from _bekotes_repo import vendor

PROBE = ("import json, runpy, sys; runpy.run_path(sys.argv[1], run_name='probe'); "
         "print(json.dumps(sys.path))")


class VendoredSysPath(unittest.TestCase):
    def test_no_missing_manifest_folder_goes_on_sys_path(self):
        root = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        vendor(root)
        tool = root / ".mentat" / "bin" / "bekotes" / "bekotes.py"
        self.assertFalse((tool.parent.parent / "manifest").exists())
        r = subprocess.run([sys.executable, "-I", "-c", PROBE, str(tool)], capture_output=True, text=True,
                           encoding="utf-8", cwd=root)
        self.assertEqual(r.returncode, 0, r.stderr)
        path = [pathlib.Path(p).resolve() for p in json.loads(r.stdout.strip().splitlines()[-1]) if p]
        self.assertNotIn((tool.parent.parent / "manifest").resolve(), path)
        self.assertEqual(path[0], tool.parent.resolve())


if __name__ == "__main__":
    unittest.main()
