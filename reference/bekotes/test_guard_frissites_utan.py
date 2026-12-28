"""After an upgrade the guard is on: the page's own steps must run, and the rehearsal must not ask twice."""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import contextlib
import io
import os
import pathlib
import re
import unittest
import unittest.mock

import szerep_proba as proba
from test_guard_kerelem import KerelemBase

REFERENCE = pathlib.Path(__file__).resolve().parents[1]


class AfterUpgrade(KerelemBase):
    def rehearsed(self, *cmds):
        """(the last part of each place it would ask for, calls with nothing to ask for)"""
        todo = [("s", str(self.root), "Bash", {"command": c}) for c in cmds]
        with unittest.mock.patch.object(proba, "TEMP", ()):  # the test's home is itself under /tmp on Linux
            _, _, places, loose = proba.rehearse(self.root, todo)
        return sorted(os.path.basename(p) for p in places), loose

    def test_the_guard_lets_the_news_be_fetched_and_told(self):
        for page in ("optional-parts.md", "optional-parts.hu.md"):
            text = (REFERENCE / page).read_text(encoding="utf-8")
            block = re.search(r"## 1\..*?```bash\n(.*?)```", text, re.S).group(1)
            lines = re.sub(r"<[^>]+>", "0.8.0", block).strip().splitlines()
            self.assertEqual(len(lines), 2, page)
            for line in lines:
                self.assertEqual(self.bash(line), "allow", line)
        self.assertEqual(self.bash(lines[0].replace(".mentat/state/", ".mentat/bin/")), "deny", "the tools stay closed")

    def test_a_narrower_yes_is_not_followed_by_a_request_for_the_whole_repo(self):
        (self.other / "docs").mkdir()
        (self.other / "docs" / "a.md").write_text("a\n", encoding="utf-8")
        cmds = ("cat ~/szomszed/docs/a.md", "~/szomszed/scripts/token.sh x")
        self.assertEqual(self.rehearsed(*cmds), (["szomszed"], 0))
        code, rid = self.ask("~/szomszed/scripts")
        self.said(code)
        self.assertEqual(self.tool("szerep_kerelem.py", "ad", rid).returncode, 0)
        self.assertEqual(self.rehearsed(*cmds), (["docs"], 0))
        todo = [("s", str(self.root), "Bash", {"command": c}) for c in cmds + ("ls ~/szomszed",)]
        with unittest.mock.patch.object(proba, "TEMP", ()), unittest.mock.patch.object(proba, "calls", lambda *a: todo), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            proba.main(["--repo", str(self.root)])
        self.assertRegex(out.getvalue(), r"PLACE 1× \S*/szomszed \(olvas\): a part of it is open already")
        self.assertRegex(out.getvalue(), r"ASK python3 \S+ ker \S*/szomszed/docs --miert")

    def test_a_place_that_is_not_on_this_computer_is_not_asked_for(self):
        self.assertEqual(self.rehearsed("cat ~/code/mas/a", "head ~/code/mas/a"), ([], 2))


if __name__ == "__main__":
    unittest.main()
