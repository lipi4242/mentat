"""A bug report is never lost and never claimed sent when it was not: without gh, with a failing gh,
or with a gh that prints no issue URL, the approved, redacted text is saved in the agent's repo
(brain/bug-reports/), the output says NOT SENT and gives the text ready to paste; only a real
issue URL counts as posted."""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import json
import pathlib
import shutil
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.append(str(HERE))
import _no_gh  # noqa: E402
import test_bugreport as tb  # noqa: E402  (the harness only: a module, so its tests are not collected here)

CREATE = '''if a[:2] in (["issue", "create"], ["issue", "comment"]):
    mode = os.environ.get("FAKE_GH_CREATE", "")
    if mode == "fail":
        print("HTTP 502: Bad Gateway", file=sys.stderr); sys.exit(1)
    if mode == "nourl":
        print("Creating issue in lipi4242/mentat"); sys.exit(0)
'''


class Unsent(unittest.TestCase):
    setUp, run_tool, draft, gh_calls, code = (tb.BugReport.setUp, tb.BugReport.run_tool, tb.BugReport.draft,
                                              tb.BugReport.gh_calls, tb.BugReport.code)

    def post(self, **env):
        r, d = self.draft()
        gh = self.tmp / "bin" / "gh"
        gh.write_text(tb.FAKE_GH.replace('if a[:2] in (["issue", "create"], ["issue", "comment"]):\n', CREATE),
                      encoding="utf-8")
        p = self.run_tool("post", str(d), "--approve", self.code(d), "--owner-said", "igen, mehet", **env)
        return p, json.loads((d / "draft.json").read_text(encoding="utf-8")), d

    def saved(self):
        return sorted((self.repo / "brain" / "bug-reports").glob("*.md"))

    def assert_kept_not_claimed(self, p, draft, d):
        self.assertNotEqual(p.returncode, 0, p.stdout)
        self.assertNotRegex(p.stdout, r"(?m)^POSTED")
        self.assertIn("NOT SENT", p.stdout)
        files = self.saved()
        self.assertEqual(len(files), 1, p.stdout)
        text = files[0].read_text(encoding="utf-8")
        self.assertIn(draft["body"], text)
        self.assertIn(draft["title"], text)
        self.assertIn(str(files[0]), p.stdout)
        self.assertIn(draft["body"].strip(), p.stdout, "the text ready to paste")
        self.assertIn("issues/new", p.stdout)
        self.assertFalse((d / "approval.json").exists())
        self.assertFalse((d.parent / "posted.log").exists())

    def test_without_gh_login_the_report_is_saved_in_the_repo(self):
        p, draft, d = self.post(FAKE_GH_NOAUTH="1")
        self.assertEqual(p.returncode, 4, p.stdout)
        self.assert_kept_not_claimed(p, draft, d)

    def test_without_gh_installed_the_report_is_saved_in_the_repo(self):
        nowhere = _no_gh.path()
        self.assertIsNone(shutil.which("gh", path=nowhere), "the real gh must be out of reach: it would post")
        p, draft, d = self.post(PATH=nowhere)
        self.assertEqual(p.returncode, 4, p.stdout)
        self.assert_kept_not_claimed(p, draft, d)

    def test_a_failing_gh_is_not_a_success(self):
        p, draft, d = self.post(FAKE_GH_CREATE="fail")
        self.assert_kept_not_claimed(p, draft, d)

    def test_no_issue_url_is_not_a_success(self):
        p, draft, d = self.post(FAKE_GH_CREATE="nourl")
        self.assert_kept_not_claimed(p, draft, d)

    def test_a_real_post_prints_the_issue_url_and_saves_nothing(self):
        p, draft, d = self.post()
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("POSTED: https://github.com/lipi4242/mentat/issues/99", p.stdout)
        self.assertEqual(self.saved(), [])


if __name__ == "__main__":
    unittest.main()
