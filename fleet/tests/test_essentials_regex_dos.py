"""Az essentials forrás-keresője ügynök-írta szkripten is lineáris idejű (reconcile nem akadhat el)."""
import _hermetic  # noqa: F401  (első import: HOME → tmp)
import time
import unittest

from fleet import essentials_env as EE


class SourceRegex(unittest.TestCase):
    def test_blank_lines_are_linear(self):
        text = "\n" * 20_000 + "x"
        t0 = time.monotonic()
        self.assertEqual(list(EE.SOURCE.finditer(text)), [])
        self.assertLess(time.monotonic() - t0, 0.5)

    def test_whitespace_runs_are_linear(self):
        text = (" " * 50 + "\n") * 4_000
        t0 = time.monotonic()
        list(EE.SOURCE.finditer(text))
        self.assertLess(time.monotonic() - t0, 0.5)

    def test_real_source_lines_still_match(self):
        text = "echo hi\n  . ~/.config/a/telegram.env\nset -a; source '/x/y.env'\n\n. /z\n"
        self.assertEqual([m.group(1) for m in EE.SOURCE.finditer(text)],
                         ["~/.config/a/telegram.env", "/x/y.env", "/z"])


if __name__ == "__main__":
    unittest.main()
