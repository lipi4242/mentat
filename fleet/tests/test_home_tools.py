"""A Fiókok lap többi programja hamis programokkal, elkülönített HOME-ban."""
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from fleet import home_probe as hp, home_tools as ht, home_write

FAKE = '''#!%s
import json, os, sys, time
name, args = os.path.basename(sys.argv[0]), sys.argv[1:]
mode = open(os.environ["HOME"] + "/" + name + ".mode").read()
if mode == "junk":
    print("valami mas"); sys.exit(0)
if name == "codex" and args == ["login", "status"]:
    if mode == "out":
        sys.exit(print("Not logged in", file=sys.stderr) or 1)
    print("Logged in using " + mode, file=sys.stderr)
elif name == "pi" and args[:3] == ["auth", "check", "--provider"] and args[4:] == ["--json", "--no-refresh"]:
    ok = mode == "ready" and args[3] == "anthropic"
    print(json.dumps({"status": "ready", "authType": "oauth"} if ok else
                     {"status": "not_ready", "reason": "credentials_not_configured"}))
    sys.exit(0 if ok else 1)
elif name == "opencode" and args == ["auth", "list", "--standalone", "--format", "json"]:
    links = {"out": [], "key": [("credential", "titok@example.com")], "env": [("env", "X_API_KEY")]}[mode]
    print(json.dumps([{"name": "Anthropic", "connections": [{"type": t, "name": n}]} for t, n in links]))
else:
    sys.exit(9)
''' % sys.executable


class Tools(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home, self.clock = Path(tmp.name), 0.0
        for name in hp.PROBES:
            (self.home / name).write_text(FAKE)
            (self.home / name).chmod(0o700)
        which = lambda name: str(self.home / name) if (self.home / name).exists() else None
        self.tools = ht.Tools(self.home, which, now=lambda: self.clock)

    def mode(self, **modes):
        for name, m in modes.items():
            (self.home / (name + ".mode")).write_text(m)

    def read(self):
        self.tools.view()
        for job in list(self.tools.busy.values()):
            job.join(20)
        return {t["tool"]: (t["state"], t["providers"]) for t in self.tools.view()["tools"]}

    def fresh(self, **modes):
        self.mode(**modes)
        self.clock += ht.TTL_S
        return self.read()

    def test_signed_in_with_the_provider_the_program_names(self):
        got = self.fresh(codex="ChatGPT", pi="ready", opencode="key")
        self.assertEqual(("ok", ["ChatGPT"]), got["codex"])
        self.assertEqual(("ok", ["Anthropic (fiókkal)"]), got["pi"])
        self.assertEqual(("ok", ["Anthropic"]), got["opencode"])
        self.assertNotIn("titok", json.dumps(self.tools.view()))

    def test_key_fragments_and_env_names_stay_inside(self):
        got = self.fresh(codex="an API key - sk-proj-***abcd", pi="none", opencode="env")
        self.assertEqual(("ok", ["API-kulcs"]), got["codex"])
        self.assertEqual(("ok", ["Anthropic (kulcs a környezetből)"]), got["opencode"])
        self.assertNotIn("abcd", json.dumps(self.tools.view()))

    def test_signed_out(self):
        self.assertEqual({n: ("out", []) for n in hp.PROBES}, self.fresh(codex="out", pi="none", opencode="out"))

    def test_unreadable_is_unknown_never_signed_out(self):
        self.assertEqual({n: ("unknown", []) for n in hp.PROBES}, self.fresh(codex="junk", pi="junk", opencode="junk"))

    def test_the_guard_is_installed_only_where_the_program_is(self):
        guard = lambda: {t["tool"]: t["mentat"] for t in self.tools.view()["tools"]}
        self.fresh(codex="out", pi="none", opencode="out")
        self.assertEqual({"codex": None, "pi": "none", "opencode": "none"}, guard())
        act = home_write.install(self.tools)
        act({"install": "pi"})
        self.read()
        self.assertEqual({"codex": None, "pi": "fresh", "opencode": "none"}, guard())
        (self.home / "opencode").unlink()
        for name in ("codex", "opencode", "../x"):
            with self.assertRaises(ht.Refused):
                act({"install": name})
        own = self.home / ".pi/agent/extensions/mentat/package.json"
        own.write_text("{}")
        with self.assertRaises(ht.Refused):
            act({"install": "pi"})
        self.assertEqual("{}", own.read_text())
        for bad in ({}, {"install": 5}, {"install": "pi", "x": "y"}):
            with self.assertRaises(ValueError):
                act(bad)

    def test_windows_offers_no_guard(self):
        with mock.patch.object(ht.harness_install, "works", lambda: False):
            self.fresh(codex="out", pi="none", opencode="out")
            self.assertEqual([None] * 3, [t["mentat"] for t in self.tools.view()["tools"]])
            with self.assertRaisesRegex(ht.Refused, "Windowson"):
                self.tools.install("pi")

    def test_missing_program(self):
        (self.home / "pi").unlink()
        self.mode(codex="out", opencode="out")
        self.assertFalse(self.tools.view()["tools"][1]["installed"])

    def test_page_does_not_wait_and_the_answer_is_cached(self):
        gate, calls = threading.Event(), []

        def slow(cmd, home):
            calls.append(cmd)
            gate.wait(10)
            return 1, "", "Not logged in"
        self.tools.run, self.tools.which = slow, lambda n: n if n == "codex" else None
        start = time.monotonic()
        for _ in range(3):
            self.assertEqual("checking", self.tools.view()["tools"][0]["state"])
        self.assertLess(time.monotonic() - start, 2)
        gate.set()
        self.assertEqual(("out", []), self.read()["codex"])
        self.clock += ht.TTL_S - 1
        self.read()
        self.assertEqual(1, len(calls))
        self.clock += 1
        self.read()
        self.assertEqual(2, len(calls))

    def test_timeout_is_unknown(self):
        old, hp.TIMEOUT_S = hp.TIMEOUT_S, 0.2
        self.addCleanup(setattr, hp, "TIMEOUT_S", old)
        got = hp.run([sys.executable, "-c", "import time; time.sleep(30)"], self.home)
        self.assertEqual((-1, "", ""), got)


if __name__ == "__main__":
    unittest.main()
