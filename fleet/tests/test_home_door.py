"""A távoli ajtó: valódi aláírással nyílik, minden mással zárva marad."""
import base64
from concurrent.futures import ThreadPoolExecutor
from email.message import Message
import json
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import time
import http.client
import unittest

from fleet import home_door as hd, home_reader as hr, home_signed

NOW, HOST, ISS = 1798020000.0, "home.example.com", "https://ceg.cloudflareaccess.com"


def b64(data) -> str:
    return base64.urlsafe_b64encode(data if isinstance(data, bytes) else json.dumps(data).encode()).rstrip(b"=").decode()


class Keys:
    """Eldobható kulcspár az openssl-lel."""

    def __init__(self, folder: Path, name: str, bits=2048):
        self.file = folder / name
        subprocess.run(["openssl", "genrsa", "-out", str(self.file), str(bits)], check=True, capture_output=True)
        out = subprocess.run(["openssl", "rsa", "-in", str(self.file), "-noout", "-modulus"], check=True, capture_output=True, text=True).stdout
        n = int(re.search("Modulus=([0-9A-F]+)", out)[1], 16)
        self.jwk = {"kty": "RSA", "kid": name, "e": "AQAB", "n": b64(n.to_bytes((n.bit_length() + 7) // 8, "big"))}

    def token(self, head=None, **claims):
        base = {"iss": ISS, "aud": ["az-app"], "email": "Gazda@example.com", "type": "app", "nbf": NOW - 5, "exp": NOW + 600, **claims}
        text = b64({"alg": "RS256", "kid": self.jwk["kid"], **(head or {})}) + "." + b64({k: v for k, v in base.items() if v is not None})
        done = subprocess.run(["openssl", "dgst", "-sha256", "-sign", str(self.file)], input=text.encode(), check=True, capture_output=True)
        return text + "." + b64(done.stdout)


class Door(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.dir = Path(tmp.name)
        cls.good, cls.other = Keys(cls.dir, "egy"), Keys(cls.dir, "ketto")

    def setUp(self):
        self.clock, self.asked, self.keys = [NOW], [], {"egy": self.good.jwk}
        self.door = hd.Signed(HOST, "gazda@example.com", ISS, "az-app", now=lambda: self.clock[0], fetch=lambda url: self.asked.append(url) or self.keys)

    def refused(self, *tokens, host=HOST):
        h = Message()
        h["Host"] = host
        for t in tokens:
            h["Cf-Access-Jwt-Assertion"] = t
        return self.door.refuse(h, 1) is not None

    def test_owner_gets_in_until_the_token_ends(self):
        t = self.good.token()
        self.assertFalse(self.refused(t))
        self.assertFalse(self.refused(t))
        self.assertEqual([ISS + "/cdn-cgi/access/certs"], self.asked)
        self.clock[0] = NOW + 601
        self.assertTrue(self.refused(t))

    def test_everything_else_stays_out(self):
        t = self.good.token()
        head, body, sign = t.split(".")
        forged = b64({**json.loads(base64.urlsafe_b64decode(body + "==")), "exp": NOW + 9e6})
        bad = {"nincs": (), "kettő": (t, t), "üres": ("",), "szemét": ("a.b.c",), "átírt": (head + "." + forged + "." + sign,), "aláíratlan": (head + "." + body + ".",),
               "alg none": (b64({"alg": "none", "kid": "egy"}) + "." + body + ".",), "HS256": (self.good.token({"alg": "HS256"}),), "hosszú": ("a" * 9000,),
               "más kulcs": (self.other.token({"kid": "egy"}),), "ismeretlen kulcs": (self.other.token(),), "más app": (self.good.token(aud=["masik"]),),
               "más kibocsátó": (self.good.token(iss="https://evil.example"),), "más ember": (self.good.token(email="valaki@example.com"),), "névtelen": (self.good.token(email=None),),
               "lejárt": (self.good.token(exp=NOW - 1),), "nincs lejárata": (self.good.token(exp=None),), "jövőbeli": (self.good.token(nbf=NOW + 600),), "org": (self.good.token(type="org"),),
               "nem ellenőrzött cím": (self.good.token(email_verified=False),)}
        for name, tokens in bad.items():
            with self.subTest(name):
                self.assertTrue(self.refused(*tokens))
        self.assertTrue(self.refused(t, host="127.0.0.1:1"))

    def test_key_rotation_and_silent_issuer(self):
        self.assertFalse(self.refused(self.good.token()))
        self.keys = {"ketto": self.other.jwk}
        self.assertTrue(self.refused(self.other.token()))  # egy percen belül nem kérdez újra
        self.clock[0] += 61
        self.assertFalse(self.refused(self.other.token()))
        self.door.fetch = lambda url: (_ for _ in ()).throw(OSError())
        self.clock[0] += 61
        self.assertTrue(self.refused(self.good.token(exp=NOW + 900)))

    def test_withdrawn_or_old_keys_stop_working(self):
        long = {"exp": NOW + 9e5}
        t = self.good.token(**long)
        self.assertFalse(self.refused(t))
        self.door.fetch = lambda url: (_ for _ in ()).throw(OSError())
        self.clock[0] = NOW + 5 * 3600
        self.assertEqual([False] * 3, [self.refused(t) for _ in range(3)])  # rövid kiesés nem zár ki
        self.clock[0] = NOW + 7 * 3600
        self.assertEqual([True] * 3, [self.refused(t), self.refused(self.good.token(**long)), self.refused(t)])
        self.door.fetch = lambda url: {"ketto": self.other.jwk}
        self.clock[0] += 61
        self.assertEqual([True, False], [self.refused(t), self.refused(self.other.token(**long))])

    def test_first_visitors_wait_for_the_keys(self):
        self.door.fetch = lambda url: time.sleep(0.2) or self.keys
        t = self.good.token()
        with ThreadPoolExecutor(4) as pool:
            self.assertEqual([False] * 4, list(pool.map(lambda _: self.refused(t), range(4))))

    def test_weak_key(self):
        self.assertRaises(ValueError, home_signed.pem, Keys(self.dir, "gyenge", 1024).jwk)

    def test_tailnet(self):
        door = hd.Tailnet("gep.halo.ts.net", "gazda@example.com")
        for who, host, ok in ((["Gazda@example.com"], "gep.halo.ts.net", True), ([], "gep.halo.ts.net", False), (["mas@example.com"], "gep.halo.ts.net", False),
                              (["gazda@example.com"] * 2, "gep.halo.ts.net", False), (["gazda@example.com"], "127.0.0.1:1", False)):
            h = Message()
            h["Host"] = host
            for w in who:
                h["Tailscale-User-Login"] = w
            self.assertEqual(ok, door.refuse(h, 1) is None, (who, host))

    def test_settings(self):
        whole = {"kind": "signed", "host": HOST, "email": "g@example.com", "issuer": ISS, "audience": "x"}
        self.assertIsNone(hd.remote({}))
        self.assertEqual(4518, hd.remote({"remote": whole})[1])
        for bad in ({}, 5, [], {**whole, "kind": "nyitott"}, {**whole, "issuer": "http://x.example"}, {**whole, "audience": ""}, {**whole, "email": ""}, {**whole, "host": "x/y"},
                    {**whole, "port": 80}, {**whole, "keys": "file:///etc/x"}, {k: v for k, v in whole.items() if k != "email"}):
            self.assertRaises(ValueError, hd.remote, {"remote": bad})

    def test_nothing_is_served_without_it_and_the_accounts_stay_home(self):
        ui = self.dir / "ui"
        ui.mkdir()
        (ui / "home.html").write_text("Home")
        views, actions = hr.outside({p: dict for p in (hr.MODEL_PATH, hr.home_write.LOGIN_PATH, hr.home_tools.TOOLS_PATH)}, {hr.home_write.LOGIN_PATH: 1, hr.home_write.ORDER_PATH: lambda r: None})
        self.assertEqual([hr.home_write.ORDER_PATH], list(actions))
        server = hr.serve(ui, 0, views, actions, self.door)
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        for stop in (server.server_close, thread.join, server.shutdown):
            self.addCleanup(stop)

        def ask(path, method="GET", token=self.good.token(), **more):
            con = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=5)
            self.addCleanup(con.close)
            con.request(method, path, "{}" if method == "POST" else None, {"Host": HOST, "Content-Type": "application/json", **({"Cf-Access-Jwt-Assertion": token} if token else {}), **more})
            return con.getresponse().status
        self.assertEqual([403] * 3, [ask(p, token=None) for p in ("/", hr.MODEL_PATH, "/nincs")])
        self.assertEqual([200, 200, 404, 404], [ask(p) for p in ("/", hr.MODEL_PATH, hr.home_write.LOGIN_PATH, hr.home_tools.TOOLS_PATH)])
        self.assertEqual([403, 403, 200], [ask(hr.home_write.ORDER_PATH, "POST"), ask(hr.home_write.ORDER_PATH, "POST", Origin="https://evil.example"), ask(hr.home_write.ORDER_PATH, "POST", Origin="https://" + HOST)])


if __name__ == "__main__":
    unittest.main()
