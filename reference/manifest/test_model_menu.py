"""mentat_model.py menu / login / Claude models: what is offered, what is opened, and the way back."""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import json
import pathlib
import sys
import unittest

import test_model
from test_model import KEY, MODEL

CATALOG = {"data": [{"id": i, "supported_parameters": ["tools"], "pricing": {"prompt": "0.0000001", "completion": "0.000002"}}
                    for i in (MODEL, "acme/big", "acme/big:free", "z-ai/glm-5.3-flash")] + [{"id": "acme/no-tools"}]}
CLI = """#!/usr/bin/env python3
import json, os, sys, pathlib
if sys.argv[1:3] == ['auth', 'status']:
    print(json.dumps({'loggedIn': os.environ.get('FAKE_CLAUDE') != 'out', 'email': 'someone'}))
elif sys.argv[1:3] == ['login', 'status']:
    sys.exit(0 if os.environ.get('FAKE_CODEX') == 'in' else 1)
elif sys.argv[1:2] == ['-p']:
    s = json.loads(pathlib.Path('.claude/settings.local.json').read_text())
    m = os.environ.get('FAKE_ANSWER') or s.get('env', {}).get('ANTHROPIC_MODEL') or 'claude-%s-9' % s.get('model')
    print(json.dumps({'is_error': False, 'result': 'ok', 'modelUsage': {m: {}}}))
else:
    pathlib.Path(os.environ['OPENED']).write_text(pathlib.Path(sys.argv[1]).read_text())
"""


class Menu(unittest.TestCase):
    run_tool, settings = test_model.Model.run_tool, test_model.Model.settings

    def setUp(self):
        test_model.Model.setUp(self)
        fake = self.tmp / "claude"
        fake.write_text(CLI, encoding="utf-8")
        (self.tmp / "models.json").write_text(json.dumps(CATALOG), encoding="utf-8")
        self.env.update(MENTAT_CODEX=str(fake), MENTAT_OPEN=str(fake), OPENED=str(self.tmp / "opened"),
                        MENTAT_MODEL_CATALOG=str(self.tmp / "models.json"))

    def env_file(self):
        p = self.root / ".mentat" / "model.env"
        return p.read_text(encoding="utf-8") if p.exists() else None

    def test_the_menu_starts_with_now_and_shows_who_is_signed_in(self):
        out = self.run_tool("menu", FAKE_CLAUDE="out").stdout
        self.assertTrue(out.startswith("NOW   Claude (default)"), out)
        for part in ("claude      NOT signed in (login claude)", "NO key (login openrouter)", "NOT signed in (login codex)",
                     "only in the Codex program"):
            self.assertIn(part, out)
        self.run_tool("key", stdin=KEY)
        out = self.run_tool("menu", FAKE_CODEX="in").stdout
        self.assertIn("openrouter  key present", out)
        self.assertNotIn("NOT signed in", out)
        self.assertNotIn(KEY, out)
        self.assertNotIn("someone", out)

    def test_measured_models_come_first_with_price_the_others_are_marked(self):
        out = self.run_tool("menu", "--search", "ACME").stdout
        self.assertRegex(out, r"%s  \$0\.10 in / \$2\.00 out.*3\.62" % MODEL)
        self.assertLess(out.index(MODEL), out.index("NOT recommended"))
        self.assertLess(out.index("NOT recommended"), out.index("NOT MEASURED"))
        self.assertIn("matching 'ACME' (1)\n  acme/big  $", out)
        self.assertNotIn("no-tools", out)
        self.assertIn("cannot be reached", self.run_tool("menu", MENTAT_MODEL_CATALOG="/nincs").stdout)

    def test_a_claude_model_and_back_to_the_default(self):
        self.assertEqual(self.run_tool("use", "sonnet").returncode, 0)
        self.assertEqual((self.settings(), self.env_file()), ({"model": "sonnet"}, "MENTAT_MODEL=sonnet\n"))
        self.assertIn("sonnet via Claude", self.run_tool("status").stdout)
        self.assertEqual(self.run_tool("use", "claude").returncode, 0)
        self.assertEqual((self.settings(), self.env_file()), (None, None))

    def test_from_openrouter_to_a_claude_model_leaves_no_key_behind(self):
        self.run_tool("key", stdin=KEY)
        self.run_tool("use", MODEL)
        self.assertEqual(self.run_tool("use", "opus").returncode, 0)
        self.assertEqual(self.settings(), {"model": "opus"})

    def test_a_failed_probe_keeps_the_previous_model_whole(self):
        self.run_tool("key", stdin=KEY)
        self.run_tool("use", MODEL)
        before = self.settings(), self.env_file()
        r = self.run_tool("use", "opus", FAKE_ANSWER="claude-haiku-9")
        self.assertEqual(r.returncode, 1)
        self.assertIn("stays on its previous model", r.stdout)
        self.assertEqual((self.settings(), self.env_file()), before)

    def test_no_switch_to_claude_without_a_sign_in(self):
        self.run_tool("key", stdin=KEY)
        self.run_tool("use", MODEL)
        for name in ("claude", "opus"):
            r = self.run_tool("use", name, FAKE_CLAUDE="out")
            self.assertEqual(r.returncode, 2)
            self.assertIn("login claude", r.stdout)
        self.assertIn(MODEL, self.run_tool("status").stdout)

    def test_on_a_server_the_sign_in_is_not_opened_there(self):
        for provider, part in (("claude", "fleet login media-agent"), ("codex", "does not change"), ("openrouter", "openrouter.ai/settings/keys")):
            self.assertIn(part, self.run_tool("login", provider, FLEET_AGENT="media-agent").stdout)
        self.assertFalse((self.tmp / "opened").exists())

    @unittest.skipUnless(sys.platform == "darwin", "the window is opened with macOS `open`")
    def test_the_sign_in_opens_in_a_window_of_the_user(self):
        import time
        out = self.run_tool("login", "codex").stdout
        self.assertIn("run `menu` again", out)
        for _ in range(50):
            if (self.tmp / "opened").exists() and (self.tmp / "opened").read_text():
                break
            time.sleep(0.1)
        self.assertRegex(pathlib.Path(self.tmp / "opened").read_text(), r"^#!/bin/sh\n\S*codex login\n$")


if __name__ == "__main__":
    unittest.main()
