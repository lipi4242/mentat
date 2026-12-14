"""A Telegram-képességpróba valódi (nem-küldő) hívással mér: getMe + getChat.

A `send.mjs --dry-run` csak a token alakját nézte, ezért visszavont token vagy kirúgott bot mellett is
zöld volt. Itt egy helyi hamis Bot API felel; a Telegramot egyik teszt sem hívja (_hermetic.py)."""
import _hermetic  # noqa: F401  (első import: HOME → tmp)
import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from _essentials_box import entry
from test_kepesseg import NODE, TOKEN, box
from fleet import kepesseg as K, kepesseg_tg as T


class FakeBotApi:
    """`answers[method] = (http-kód, törzs)`; a hívások listája a `calls`-ban (csak a metódusnév)."""

    def __init__(self, case):
        self.answers, self.calls = {}, []
        api = self

        class H(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                method = self.path.split("?")[0].rsplit("/", 1)[-1]
                api.calls.append((method, self.path.split("/")[1] == f"bot{TOKEN}"))
                code, body = api.answers.get(method, (200, {"ok": True, "result": {}}))
                data = json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *a):
                pass
        self.srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        case.addCleanup(self.srv.server_close)
        case.addCleanup(self.srv.shutdown)
        self.url = f"http://127.0.0.1:{self.srv.server_port}"


REVOKED = (401, {"ok": False, "error_code": 401, "description": "Unauthorized"})


@unittest.skipUnless(NODE, "node kell a send.mjs dry-run-jához")
class TelegramProbe(unittest.TestCase):
    def setUp(self):
        self.home = box(self)
        self.vilma = entry("vilma")
        self.api = FakeBotApi(self)
        for p in (mock.patch.dict(os.environ, {T.API_ENV: self.api.url}),
                  mock.patch.object(T, "STATE", self.home / "kepesseg-tg.json")):
            p.start()
            self.addCleanup(p.stop)

    def test_visszavont_token_piros(self):
        self.api.answers["getMe"] = REVOKED
        r = K.check(self.vilma, self.home)
        red = " ".join(r["red"])
        self.assertIn("getMe 401 Unauthorized", red, r)
        self.assertNotIn(TOKEN, json.dumps(r))

    def test_ervenyes_token_zold_es_a_unit_tokenjevel_hiv(self):
        r = K.check(self.vilma, self.home)
        self.assertEqual(r["red"], [], r)
        self.assertIn("Telegram (getMe+getChat)", r["ok"])
        self.assertEqual(self.api.calls, [("getMe", True), ("getChat", True)])

    def test_nem_latott_chat_piros(self):
        self.api.answers["getChat"] = (400, {"ok": False, "error_code": 400, "description": "Bad Request: chat not found"})
        self.assertTrue(any("getChat 400" in x for x in K.check(self.vilma, self.home)["red"]))

    def test_tiz_percig_gyorsitotarazva_utana_ujra_mer(self):
        K.check(self.vilma, self.home)
        K.check(self.vilma, self.home)
        self.assertEqual(len(self.api.calls), 2)  # egy getMe + egy getChat
        st = json.loads(T.STATE.read_text())
        st["vilma"]["at"] -= T.CACHE_S + 1
        T.STATE.write_text(json.dumps(st))
        self.api.answers["getMe"] = REVOKED
        self.assertTrue(K.check(self.vilma, self.home)["red"])

    def test_env_fajl_valtozasa_ervenyteleniti_a_tarat(self):
        K.check(self.vilma, self.home)
        self.api.answers["getMe"] = REVOKED
        (self.home / ".config/vilma/telegram.env").write_text(f"TELEGRAM_BOT_TOKEN={TOKEN}\nTELEGRAM_GROUP_CHAT_ID=-200\n")
        self.assertTrue(K.check(self.vilma, self.home)["red"])

    def test_halozati_hiba_nem_merheto_nem_zold_nem_piros(self):
        self.srv_down()
        r = K.check(self.vilma, self.home)
        self.assertEqual(r["red"], [], r)
        self.assertNotIn("Telegram (getMe+getChat)", r["ok"])
        self.assertTrue(any("NEM MERHETO" in x for x in r["unknown"]), r)

    def test_telegram_tulterheles_nem_merheto(self):
        self.api.answers["getMe"] = (429, {"ok": False, "error_code": 429, "description": "Too Many Requests"})
        r = K.check(self.vilma, self.home)
        self.assertEqual(r["red"], [], r)
        self.assertTrue(r["unknown"], r)

    def srv_down(self):
        self.api.srv.shutdown()
        self.api.srv.server_close()
        os.environ[T.API_ENV] = "http://127.0.0.1:9"


if __name__ == "__main__":
    unittest.main()
