"""A helyi Home írható útjai: a belépés, a Mentat bővítményei a Pi-ben és az OpenCode-ban,
a backlog itteni sorrendje, és egy tétel feltételeinek lekérése.

Pontos Origin, JSON, 2 KB, rögzített mezők. Parancsot, munkamenetet és a közös backlogot egyik sem érinti.
"""
from __future__ import annotations
import json

from fleet.home_login import Refused
from fleet.home_packages import check
from fleet.home_pairs import stamp

LOGIN_PATH, ORDER_PATH, ITEM_PATH = ("/api/mentat-home/v1/" + p for p in ("login", "order", "item"))
MAX = 2048


def fields(req, *want) -> list[str]:
    if not isinstance(req, dict) or set(req) != set(want) or not all(isinstance(v, str) for v in req.values()):
        raise ValueError
    return [req[w] for w in want]


def login(logins):
    def act(req):
        calls = {"start": logins.start, "cancel": logins.cancel, "code": logins.code}
        call = calls[req["action"]]
        if req["action"] == "code":
            call(*fields(req, "action", "account", "code")[1:])
        else:
            call(fields(req, "action", "account")[1])
    return act


def install(tools):
    return lambda req: tools.install(fields(req, "install")[0])


def _items(model) -> list[dict]:
    row = model.boxes.items
    if not row or not row["data"]:
        raise Refused("A backlog most nem olvasható, ezért a sorrend sem változott.")
    return row["data"]


def order(model):
    def act(req):
        side = "before" if "before" in req else "after"
        item, to = fields(req, "item", side)
        try:
            model.store.move(item, to if side == "before" else None, to if side == "after" else None, _items(model)["items"])
        except KeyError:
            raise Refused("Ez a tétel közben lezárult. Frissítettem a listát.") from None
    return act


def item(model):
    def act(req):
        (ident,), data = fields(req, "item"), _items(model)
        found = next((i for i in [*data["items"], *data.get("done", [])] if i["id"] == ident), None)
        if not found:
            raise Refused("Ez a tétel nem található: közben törölték, vagy hibás a cím.")
        more = model.boxes.item(ident)
        if not more:
            raise Refused("A feltételek most nem olvashatók.")
        return {"key": found["key"], "title": found["title"], "stage": found["stage"], "due": found["due_date"], "updated": stamp(found["updated_at"]),
                "project": data["projects"].get(found["project_id"]), "text": more.get("text") or None, "checks": [check(c) for c in more["checks"]], "links": [u for u in more["links"] if u.startswith("https://")]}
    return act


def post(actions, headers, origin, body, path: str) -> tuple[int, dict]:
    """(állapotkód, válasz). A `body` olvasó függvény: elutasított kérés törzsét el sem olvassuk. `origin`: a Home saját címe."""
    if path not in actions:
        return 404, {"error": "Nincs ilyen oldal."}
    if headers.get_all("Origin") != [origin] or \
            headers.get("Sec-Fetch-Site", "same-origin") != "same-origin":
        return 403, {"error": "Ezt csak a Home saját oldala kérheti."}
    if headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
        return 415, {"error": "Érvénytelen kérés."}
    size = headers.get("Content-Length", "")
    if not (size.isascii() and size.isdigit()) or headers.get("Transfer-Encoding"):
        return 411, {"error": "Érvénytelen kérés."}
    if int(size) > MAX:
        return 413, {"error": "Túl hosszú kérés."}
    try:
        return 200, {"ok": True, **(actions[path](json.loads(body(int(size)))) or {})}
    except Refused as e:
        return 409, {"error": str(e)}
    except (ValueError, KeyError, TypeError):
        return 400, {"error": "Érvénytelen kérés."}
    except OSError:
        return 503, {"error": "Most nem sikerült. Próbáld újra."}
