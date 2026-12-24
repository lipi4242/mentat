"""A Home belépése egy hamis `claude` programmal, elkülönített HOME-ban. Valódi fiók nem érintett."""
import http.client
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from fleet import home_login as hl, home_reader as hr, home_write as hw, home_write as hw

CODE = "proba-kod-0123456789#allapot-0123"
FAKE = '''#!%s
import json, os, sys, time
cfg = os.environ.get("CLAUDE_CONFIG_DIR") or os.environ["HOME"] + "/.claude"
bad = [k for k in ("CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY", "CLAUDECODE") if k in os.environ]
mode, flag = open(os.environ["HOME"] + "/mode").read(), cfg + "/in"
if sys.argv[1:] == ["auth", "status"]:
    if mode == "junk":
        print("[1]"); sys.exit(0)
    print(json.dumps({"loggedIn": os.path.exists(flag), "email": "proba@example.com", "loginExpiresAt": "2027-01-20T03:44:45Z", "titok": "NE"}))
elif sys.argv[1:] == ["auth", "login"] and not bad:
    print("Opening browser to sign in", flush=True)
    if mode == "stubborn":
        import signal
        signal.signal(signal.SIGTERM, signal.SIG_IGN); print("kész", flush=True); time.sleep(60)
    if mode == "child":
        import subprocess
        subprocess.Popen(["sleep", "8"])
    if mode == "hang":
        time.sleep(60)
    if mode == "code":
        print("Paste code here if prompted > ", end="", flush=True)
        got = sys.stdin.readline().strip()
        if got != %r:
            print("Invalid code " + got); sys.exit(1)
    if mode == "fail":
        sys.exit(1)
    open(flag, "w").close(); print("Login successful.")
else:
    sys.exit(9)
''' % (sys.executable, CODE)


class Login(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        for d in (".claude", ".claude-munka", ".claude-ures", "ui"):
            (self.home / d).mkdir()
        (self.home / ".claude-munka/.claude.json").write_text("{}")
        (self.home / "ui/home.html").write_text("Home")
        exe = self.home / "claude"
        exe.write_text(FAKE)
        exe.chmod(0o700)
        env = mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": "/idegen", "CLAUDE_CODE_OAUTH_TOKEN": "x", "CLAUDECODE": "1"})
        env.start()
        self.addCleanup(env.stop)
        self.mode("auto")
        self.logins = hl.Logins(self.home, str(exe))
        self.addCleanup(self.logins.close)
        server = hr.serve(self.home / "ui", views={hw.LOGIN_PATH: self.logins.view}, actions={hw.LOGIN_PATH: hw.login(self.logins)})
        self.port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        for stop in (server.server_close, thread.join, server.shutdown):
            self.addCleanup(stop)

    def mode(self, m):
        (self.home / "mode").write_text(m)

    def ask(self, body=None, path=hw.LOGIN_PATH, **headers):
        con = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(con.close)
        base = {} if body is None else {"Origin": "http://127.0.0.1:%d" % self.port, "Content-Type": "application/json"}
        base.update({k.replace("_", "-"): v for k, v in headers.items()})
        raw = body if body is None or isinstance(body, str) else json.dumps(body)
        con.request("GET" if body is None else "POST", path, raw, {k: v for k, v in base.items() if v is not None})
        res = con.getresponse()
        return res.status, json.loads(res.read())

    def row(self, account="munka"):
        return next(a for a in self.ask()[1]["accounts"] if a["account"] == account)

    def until(self, phase, account="munka"):
        end = time.monotonic() + 10
        while self.logins._phase(account) != phase and time.monotonic() < end:
            time.sleep(0.02)
        self.assertEqual(phase, self.logins._phase(account))

    def asked(self):
        end = time.monotonic() + 10
        while not self.logins.open["munka"]["asks"] and time.monotonic() < end:
            time.sleep(0.02)

    def test_accounts_are_the_ones_in_use(self):
        view = self.ask()[1]
        self.assertEqual(["shared", "munka"], [a["account"] for a in view["accounts"]])
        self.assertEqual({"account": "munka", "state": "out", "email": "proba@example.com",
                          "expires_at": "2027-01-20T03:44:45Z", "login": None}, self.row())

    def test_browser_login_needs_no_code_and_stays_in_its_account(self):
        self.assertEqual(200, self.ask({"action": "start", "account": "munka"})[0])
        self.until("done")
        self.assertEqual("ok", self.row()["state"])
        self.assertEqual("out", self.row("shared")["state"])

    def test_code_goes_in_once_and_is_never_shown(self):
        self.mode("code")
        self.ask({"action": "start", "account": "munka"})
        self.asked()
        with mock.patch.object(sys, "stderr") as err:
            status, out = self.ask({"action": "code", "account": "munka", "code": CODE})
            self.assertEqual((200, {"ok": True}), (status, out))
            self.assertEqual(409, self.ask({"action": "code", "account": "munka", "code": CODE})[0])
            self.until("done")
        self.assertNotIn(CODE, json.dumps(self.ask()[1]) + str(err.mock_calls) + str(self.logins.open))

    def test_bad_code_shapes_never_reach_the_program(self):
        self.mode("code")
        self.ask({"action": "start", "account": "munka"})
        self.asked()
        for bad in ("", "rovid", CODE + "\n", CODE + " x", "a" * 20 + "\x1b[A", "a" * 20 + ";id", "a" * 513):
            status, out = self.ask({"action": "code", "account": "munka", "code": bad})
            self.assertEqual(409, status, repr(bad))
            self.assertIn("belépési kód", out["error"])
        self.assertFalse(self.logins.open["munka"]["sent"])

    def test_wrong_code_and_refusal_fail_visibly(self):
        self.mode("code")
        self.ask({"action": "start", "account": "munka"})
        self.asked()
        self.ask({"action": "code", "account": "munka", "code": "masik-kod-0123456789"})
        self.until("failed")
        self.mode("fail")
        self.assertEqual(200, self.ask({"action": "start", "account": "munka"})[0])
        self.until("failed")

    def test_one_at_a_time_cancel_and_expiry(self):
        self.mode("hang")
        self.ask({"action": "start", "account": "munka"})
        self.assertEqual(409, self.ask({"action": "start", "account": "munka"})[0])
        self.assertEqual(200, self.ask({"action": "cancel", "account": "munka"})[0])
        self.until("cancelled")
        self.logins.open["munka"]["proc"].wait(5)
        self.logins.life = 0.2
        self.ask({"action": "start", "account": "munka"})
        self.until("expired")

    def test_a_program_that_will_not_stop_is_killed_first(self):
        self.mode("stubborn")
        with mock.patch.object(hl, "GRACE_S", 0.3):
            self.ask({"action": "start", "account": "munka"})
            job = self.logins.open["munka"]
            end = time.monotonic() + 10
            while "kész" not in job["seen"] and time.monotonic() < end:
                time.sleep(0.02)
            self.ask({"action": "cancel", "account": "munka"})
            self.assertEqual(409, self.ask({"action": "start", "account": "munka"})[0])
            self.assertEqual(-9, job["proc"].wait(5))

    def test_open_browser_does_not_hold_the_result(self):
        self.mode("child")
        begun = time.monotonic()
        self.ask({"action": "start", "account": "munka"})
        self.until("done")
        self.assertLess(time.monotonic() - begun, 6)

    def test_nothing_starts_after_closing(self):
        self.logins.close()
        self.assertEqual(409, self.ask({"action": "start", "account": "munka"})[0])

    def test_only_known_accounts(self):
        for name in ("ures", "nincs", "../x", "", "munka;id"):
            self.assertEqual(409, self.ask({"action": "start", "account": name})[0], name)
        self.assertEqual({}, self.logins.open)

    def test_foreign_or_malformed_requests_start_nothing(self):
        go, own = {"action": "start", "account": "munka"}, "http://127.0.0.1:%d" % self.port
        for want, kw in ((403, {"Origin": None}), (403, {"Origin": "https://evil.example"}), (403, {"Origin": "null"}),
                         (403, {"Origin": own.replace("127.0.0.1", "localhost")}), (403, {"Sec_Fetch_Site": "same-site"}),
                         (415, {"Content_Type": "text/plain"}), (415, {"Content_Type": None}),
                         (421, {"Host": "evil.example"}), (404, {"path": "/api/mentat-home/v1/masik"})):
            self.assertEqual(want, self.ask(go, **kw)[0], kw)
        for body in ("[]", "{", "null", {"action": "rm", "account": "munka"}, {**go, "cmd": "id"}, {**go, "account": 1}, {"action": ["start"], "account": "munka"}):
            self.assertEqual(400, self.ask(body)[0], body)
        self.assertEqual(413, self.ask("x" * 3000)[0])
        self.assertEqual({}, self.logins.open)

    def test_unreadable_status_is_unknown_not_fine(self):
        self.mode("junk")
        self.assertEqual("unknown", self.row()["state"])
        self.logins.claude = str(self.home / "nincs")
        self.assertEqual("unknown", self.row()["state"])
        self.assertEqual(503, self.ask({"action": "start", "account": "munka"})[0])
        self.logins.claude = None
        self.assertEqual({"schema": 1, "installed": False, "accounts": []}, self.ask()[1])


if __name__ == "__main__":
    unittest.main()
