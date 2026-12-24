"""The Pi and OpenCode adapters (plugin/harness/) against these gates: runs their node tests, so the
plugin gate covers them. A missing node is red, not skipped."""
import pathlib
import subprocess
import unittest

TESTS = pathlib.Path(__file__).resolve().parents[2] / "harness" / "test" / "gate.test.mjs"


class HarnessAdapters(unittest.TestCase):
    def test_node_tests(self):
        r = subprocess.run(["node", "--test", str(TESTS)], capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout[-4000:] + r.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
