"""A háttérben futó Home: semmit nem tesz kérés nélkül, és maga után rendet hagy."""
import contextlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
from pathlib import Path
import plistlib
import tempfile
import threading
import unittest
from unittest import mock

from fleet import home_service as hs


class Service(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home, self.ran, self.up, self.ok = Path(tmp.name), [], False, True

    def call(self, *argv, system="darwin", tunnel="/opt/cloudflared"):
        def run(*command):
            self.ran.append(command)
            self.up = self.up or any(w in command for w in ("bootstrap", "restart"))
            return self.ok
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                code = hs.main(list(argv), self.home, system, run, lambda tries=1: self.up, lambda name: tunnel if name == "cloudflared" else "/usr/bin/" + name)
            except SystemExit as e:
                code = e.code
        return code, out.getvalue()

    def test_windows_is_told_how_to_start_it_by_hand(self):
        code, said = self.call("on", "--do", system="win32")
        self.assertEqual((code, self.ran, self.files()), (1, [], []))
        self.assertIn("home_reader --open", said)

    def files(self):
        return sorted(p.name for p in self.home.rglob("*") if p.suffix in (".plist", ".service"))

    def remote(self, kind="signed"):
        base = self.home / ".config/mentat"
        base.mkdir(parents=True)
        (base / "home-tunnel.token").write_text("ALAGUTKULCS")
        (base / "home.json").write_text(json.dumps({"remote": {"kind": kind}}))

    def test_dry_by_default(self):
        for system in ("darwin", "linux"):
            self.assertEqual(0, self.call("on", system=system)[0])
        self.assertEqual(([], []), (self.ran, self.files()))

    def test_on_and_off(self):
        self.assertEqual(0, self.call("on", "--do")[0])
        self.assertEqual(["mentat.mentat-home.plist"], self.files())
        d = plistlib.loads((self.home / "Library/LaunchAgents/mentat.mentat-home.plist").read_bytes())
        self.assertEqual((True, True, ["-m", "fleet.home_reader"]), (d["KeepAlive"], d["RunAtLoad"], d["ProgramArguments"][1:3]))
        self.assertEqual(0, self.call("status")[0])
        self.assertEqual(0, self.call("on", "--do")[0])  # újra: a sajátját lecseréli
        self.assertEqual(0, self.call("off", "--do")[0])
        self.assertEqual([], self.files())

    def test_linux(self):
        self.assertEqual(0, self.call("on", "--do", system="linux")[0])
        text = (self.home / ".config/systemd/user/mentat-home.service").read_text()
        self.assertIn("Restart=always", text)
        self.assertEqual('ExecStart="/a b/$$x%%"', [ln for ln in hs.Systemd(self.home, None).text("n", ["/a b/$x%"], {}).decode().splitlines() if ln.startswith("Exec")][0])
        self.assertRaises(ValueError, hs.Systemd(self.home, None).text, "n", ["/a\nExecStart=x"], {})

    def test_tunnel_only_behind_the_door_and_never_its_key(self):
        self.remote()
        self.assertEqual(0, self.call("on", "--do")[0])
        self.assertEqual(["mentat.mentat-home-tunnel.plist", "mentat.mentat-home.plist"], self.files())
        self.assertNotIn("ALAGUTKULCS", "".join(p.read_text() for p in self.home.rglob("*.plist")))
        (self.home / ".config/mentat/home.json").write_text("{}")  # a távoli elérés bezárva
        self.assertEqual(0, self.call("on", "--do")[0])
        self.assertEqual(["mentat.mentat-home.plist"], self.files())

    def test_missing_cloudflared_and_a_hand_started_home(self):
        self.up = True
        self.assertIn("Állítsd le", self.call("on", "--do")[1])
        self.remote()
        self.assertEqual(1, self.call("on", tunnel=None)[0])
        self.assertEqual([], self.files())


class Answers(unittest.TestCase):
    def serve(self, name):
        class H(BaseHTTPRequestHandler):
            server_version, sys_version = name, ""

            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *a):
                pass
        srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return srv.server_port

    def asked(self, port):
        with mock.patch.object(hs, "PORT", port), mock.patch.dict("os.environ", {"http_proxy": "http://127.0.0.1:1"}):
            return hs.answers()

    def test_only_our_own_home_counts(self):
        self.assertTrue(self.asked(self.serve("MentatHome/1")))
        self.assertFalse(self.asked(self.serve("Other/1")))
        self.assertFalse(self.asked(1))


if __name__ == "__main__":
    unittest.main()
