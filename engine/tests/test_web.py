"""web: a token goes only to the configured address — no redirect is followed, no public plain http."""
import ipaddress
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anytime_engine import web  # noqa: E402
try:
    from anytime_todo.api import Client, TodoApiError
except ImportError:
    raise unittest.SkipTest("anytime_todo pack not present")

LAN, TAILNET, PUBLIC = (ipaddress.ip_address(n) for n in (0xC0A80114, 0x64656667, 0x08080808))
REPO = Path(__file__).resolve().parents[3]


class Server:
    def __init__(self, to=None):
        seen = self.seen = []

        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.headers.get("X-Mentat-Token"))
                self.send_response(302 if to else 200)
                if to:
                    self.send_header("Location", to)
                self.end_headers()
                self.wfile.write(b"[]")

            def log_message(self, *a):
                pass
        self.http = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.http.server_port}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def close(self):
        self.http.shutdown()
        self.http.server_close()


class Web(unittest.TestCase):
    def test_the_token_does_not_follow_a_redirect(self):
        other = Server()
        self.addCleanup(other.close)
        api = Server(to=other.url + "/tasks")
        self.addCleanup(api.close)
        with self.assertRaises(TodoApiError) as e:
            Client(api.url, "t" * 20).get_json("/tasks")
        self.assertEqual((e.exception.status, api.seen, other.seen), (302, ["t" * 20], []))
        self.assertEqual(Client(other.url, "t").get_json("/tasks"), [])

    def test_plain_http_only_near_by(self):
        for url in ("https://admin.example.com/x", "http://localhost:8787", "http://127.0.0.1:1", "http://127.1", "http://[::1]:1",
                    f"http://{LAN}", f"http://{TAILNET}:8787", "http://box:8787", "http://box.tail1.ts.net"):
            web.check(url)
        for url in ("http://admin.example.com/x", f"http://{PUBLIC}", f"http://{int(PUBLIC)}", "ftp://localhost/x", "file:///etc/hosts", "https://", "http://"):
            with self.assertRaises(ValueError, msg=url):
                web.check(url)
        with self.assertRaisesRegex(TodoApiError, "use https"):
            Client("http://admin.example.com", "t").get_json("/tasks")

    @unittest.skipUnless((REPO / "admin/agent/cases/cases_cli").is_dir(), "the admin is not in this tree")
    def test_the_cases_cli_carries_the_same_file(self):
        self.assertEqual(Path(web.__file__).read_bytes(), (REPO / "admin/agent/cases/cases_cli/web.py").read_bytes())


if __name__ == "__main__":
    unittest.main()
