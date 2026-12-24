"""A helyi Mentat Home olvasója: a felület és a közös adatmodell egy loopback originen (0.9).

    python3 -m fleet.home_reader [--ui MAPPA] [--port 4517] [--open]

Alapból csak ezen a gépen; a távoli elérés külön, zárt ajtó (home_door.py). Két dolgot ír: a belépést és a backlog itteni sorrendjét (home_write.py). Nincs CORS, nincs titok az URL-ben,
nincs feltöltés. A leállítása egyetlen munkamenetet sem érint.
"""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import signal
import sys
import threading
import webbrowser
from urllib.parse import urlsplit

from fleet import home_door, home_login, home_model, home_packages, home_tools, home_write
from fleet.home_asset import asset

UI = Path(__file__).resolve().parents[3] / "admin/admin/home-ui"  # lefordítva jön a kiadással, Node nem kell hozzá
MODEL_PATH = "/api/mentat-home/v1/model"
BACKLOG_PATH = "/api/mentat-home/v1/backlog"
HEADERS = {
    "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin", "X-Frame-Options": "DENY",
    "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                               "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
}


def handler(ui, views, actions, door):
    class Home(BaseHTTPRequestHandler):
        server_version, sys_version, timeout = "MentatHome", "", 30  # a néma kapcsolat nem foglal szálat örökre

        def log_message(self, *args):
            pass

        def answer(self, code, body, kind="application/json; charset=utf-8"):
            self.send_response(code)
            for name, value in {**HEADERS, "Content-Type": kind, "Content-Length": str(len(body))}.items():
                self.send_header(name, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def fail(self, code, error):
            self.answer(code, json.dumps({"error": error}, ensure_ascii=False).encode(errors="replace"))

        def refused(self):
            no = door.refuse(self.headers, self.server.server_address[1])
            if no:
                self.fail(*no)
            return bool(no)

        def do_POST(self):
            self.close_connection = True  # elutasított kérés olvasatlan törzse ne legyen a következő kérés
            if self.refused():
                return
            code, out = home_write.post(actions, self.headers, door.origin(self.headers), self.rfile.read, urlsplit(self.path).path)
            self.answer(code, json.dumps(out, ensure_ascii=False).encode(errors="replace"))

        def do_GET(self):
            if self.refused():
                return
            path = urlsplit(self.path).path
            if path not in views:
                found = asset(ui, path)
                if not found:
                    return self.fail(404, "Nincs ilyen oldal.")
                kind = mimetypes.guess_type(found.name)[0] or "application/octet-stream"
                return self.answer(200, found.read_bytes(), kind)
            if self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none"):
                return self.fail(403, "Más oldal nem olvashatja.")
            try:
                body = json.dumps(views[path](), ensure_ascii=False).encode(errors="replace")
            except Exception:  # noqa: BLE001 — a felület „Nem frissült”-et mutat; a részlet helyi utat árulna el
                return self.fail(503, "Ez az adat most nem olvasható.")
            self.answer(200, body)

        do_HEAD = do_GET
    return Home


def serve(ui, port=0, views=None, actions=None, door=None):
    """`views`: út → olvasó függvény; `actions`: út → a kérést elvégző függvény (home_write.py)."""
    return ThreadingHTTPServer(("127.0.0.1", port), handler(ui, views or {}, actions or {}, door or home_door.Local()))


def wire(model, logins, tools):
    def items():
        return home_packages.backlog(model.boxes.view(), model.store)
    return {MODEL_PATH: model.view, BACKLOG_PATH: items, home_write.LOGIN_PATH: logins.view, home_tools.TOOLS_PATH: tools.view}, \
        {home_write.LOGIN_PATH: home_write.login(logins), home_tools.TOOLS_PATH: home_write.install(tools),
         home_write.ORDER_PATH: home_write.order(model), home_write.ITEM_PATH: home_write.item(model)}


def outside(views: dict, actions: dict) -> tuple[dict, dict]:
    """Ami kívülről is elérhető: minden, kivéve a fiókokat és a belépést. Azok a géphez kötöttek."""
    keep = {home_write.LOGIN_PATH, home_tools.TOOLS_PATH}
    return tuple({p: f for p, f in table.items() if p not in keep} for table in (views, actions))


def open_remote(ui, model, tables):
    """A távoli ajtó, ha be van állítva; a hibás beállítás nem viszi el a helyi Home-ot."""
    try:
        found = home_door.remote(model.boxes.cfg)
        if found:
            door, port = found
            server = serve(ui, port, *outside(*tables), door)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            print("Kívülről: https://%s/" % door.host, flush=True)
    except (ValueError, OSError) as e:
        print(e if isinstance(e, ValueError) else "A távoli elérés portja foglalt, kívülről most nem érhető el.", file=sys.stderr, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ui", default=UI, type=Path)
    parser.add_argument("--port", type=int, default=4517)
    parser.add_argument("--open", action="store_true", help="megnyitja a böngészőben")
    a = parser.parse_args()
    if not (a.ui / "home.html").is_file():
        parser.error("hiányzik a felület (%s). Hiányos a letöltés: töltsd le újra ezt a kiadást." % a.ui)
    logins = home_login.Logins()
    for name in ("SIGTERM", "SIGHUP"):  # leállításkor vagy az ablak bezárásakor félbehagyott belépés se maradjon
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), signal.default_int_handler)
    model = home_model.Model()
    tables = wire(model, logins, home_tools.Tools())
    with serve(a.ui, a.port, *tables) as server:
        open_remote(a.ui, model, tables)
        url = "http://127.0.0.1:%d/" % server.server_address[1]
        print("Mentat Home: " + url, flush=True)
        if a.open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            logins.close()


if __name__ == "__main__":
    main()
