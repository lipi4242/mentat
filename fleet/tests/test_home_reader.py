import contextlib
import http.client
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import types
import unittest
from unittest import mock

from fleet import home_reader as hr


class Reader(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ui = self.root / "ui"
        self.ui.mkdir()
        (self.ui / "home.html").write_text("<p>Home</p>")
        (self.root / "titok.txt").write_text("nem ide tartozik")
        (self.ui / "link.txt").symlink_to(self.root / "titok.txt")
        self.source = lambda: {"schema": 1}
        self.server = hr.serve(self.ui, views={hr.MODEL_PATH: lambda: self.source()})
        self.port = self.server.server_address[1]
        thread = threading.Thread(target=self.server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def ask(self, path=hr.MODEL_PATH, method="GET", **headers):
        con = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        self.addCleanup(con.close)
        con.request(method, path, headers={k.replace("_", "-"): v for k, v in headers.items()})
        res = con.getresponse()
        return res, res.read().decode()

    def test_model_and_page_share_the_origin(self):
        res, body = self.ask()
        self.assertEqual((200, {"schema": 1}), (res.status, json.loads(body)))
        self.assertIsNone(res.getheader("Access-Control-Allow-Origin"))
        self.assertEqual("no-store", res.getheader("Cache-Control"))
        self.assertEqual((200, "<p>Home</p>"), (self.ask("/")[0].status, self.ask("/")[1]))

    def test_missing_page_says_what_to_do(self):
        """A felület lefordítva jön a kiadással: a hiánya hibás letöltés, nem fordítási teendő."""
        err = io.StringIO()
        with mock.patch.object(sys, "argv", ["home", "--ui", str(self.root / "nincs")]), \
                contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            hr.main()
        self.assertIn("töltsd le újra", err.getvalue())
        self.assertNotIn("npm", err.getvalue())

    def test_only_loopback(self):
        self.assertEqual("127.0.0.1", self.server.server_address[0])
        for host in ("evil.example", "evil.example:%d" % self.port, "127.0.0.1", "127.0.0.1:1"):
            self.assertEqual(421, self.ask(Host=host)[0].status, host)
            self.assertEqual(421, self.ask("/", Host=host)[0].status, host)
        self.assertEqual(200, self.ask(Host="localhost:%d" % self.port)[0].status)

    def test_foreign_page_cannot_read(self):
        for site in ("cross-site", "same-site"):
            self.assertEqual(403, self.ask(Sec_Fetch_Site=site)[0].status)

    def test_files_stay_inside(self):
        for path in ("/../titok.txt", "/%2e%2e/titok.txt", "/link.txt", "/..%5ctitok.txt", "/%00", "/nincs"):
            res, body = self.ask(path)
            self.assertEqual(404, res.status, path)
            self.assertNotIn("tartozik", body)

    def test_read_only(self):
        for method in ("PUT", "DELETE", "OPTIONS"):
            self.assertEqual(501, self.ask(method=method)[0].status)
        self.assertEqual(404, self.ask(method="POST")[0].status)

    def test_broken_source_is_not_empty(self):
        def broken():
            raise RuntimeError("/Users/user/titkos/valaki")
        self.source = broken
        res, body = self.ask()
        self.assertEqual(503, res.status)
        self.assertNotIn("valaki", body)

    def test_wiring(self):
        """Minden út be van kötve, és ami ír, az sem út a gépre: csak a négy ismert kérés, kívülről kettő."""
        thing = types.SimpleNamespace(view=dict, start=None, cancel=None, code=None)
        views, actions = hr.wire(thing, thing, thing)
        self.assertEqual({"model", "backlog", "login", "tools"}, {p.rsplit("/", 1)[1] for p in views})
        self.assertEqual({"login", "tools", "order", "item"}, {p.rsplit("/", 1)[1] for p in actions})
        self.assertEqual([{"model", "backlog"}, {"order", "item"}], [{p.rsplit("/", 1)[1] for p in t} for t in hr.outside(views, actions)])


if __name__ == "__main__":
    unittest.main()
