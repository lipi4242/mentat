"""A Cloudflare-oldal: belépési szabály, védett alkalmazás, alagút, cím. Mindig ebben a sorrendben.

A cím (DNS) az utolsó: amíg a védelem nem áll, nincs mit megnyitni. Meglévő alkalmazást vagy címet sosem ír felül.
"""
from __future__ import annotations
import http.client
import json
import secrets
import urllib.parse

HOST, BASE, NAME = "api.cloudflare.com", "/client/v4", "Mentat Home"


class Stop(Exception):
    """Emberi mondat arról, miért nem ment tovább."""


class Cloudflare:
    def __init__(self, token: str):
        self.token = token.strip()

    def __call__(self, method: str, path: str, body=None):
        con = http.client.HTTPSConnection(HOST, timeout=30)
        try:
            con.request(method, BASE + path, None if body is None else json.dumps(body), {"Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
            r = con.getresponse()
            code, data = r.status, r.read()
            if method == "DELETE" and code == 404:
                return None  # már nincs ott: ez volt a cél
            if code >= 300:
                hint = " A kulcsnak ezek kellenek: Access: Apps and Policies, Access: Organizations and Identity Providers (olvasás), Cloudflare Tunnel, Zone (olvasás), DNS." if code in (400, 401, 403) else ""
                raise Stop("A Cloudflare nem engedte (%d): %s %s.%s" % (code, method, path.split("?")[0].rsplit("/", 1)[-1], hint))
            return json.loads(data or b"{}").get("result")
        except (OSError, http.client.HTTPException, ValueError):
            raise Stop("A Cloudflare most nem érhető el. Próbáld újra később.") from None
        finally:
            con.close()


def _zone(cf, host: str) -> dict:
    parts = host.split(".")
    for n in range(len(parts) - 1):
        found = cf("GET", "/zones?name=" + urllib.parse.quote(".".join(parts[n:])))
        if found:
            return found[0]
    raise Stop("Ez a cím nem a Cloudflare-fiókod egyik domainjéhez tartozik: " + host)


def build(cf, host: str, email: str, port: int, note, ready) -> dict:
    """`note(azonosítók)`: minden létrehozás után, hogy félbeszakadva is le lehessen szedni; `ready(beállítás, alagútkulcs)`: a cím előtt."""
    zone = _zone(cf, host)
    account = "/accounts/" + zone["account"]["id"]
    if cf("GET", "/zones/%s/dns_records?name=%s" % (zone["id"], urllib.parse.quote(host))):
        raise Stop("Ezen a címen már van valami: %s. Válassz másikat." % host)
    team = (cf("GET", account + "/access/organizations") or {}).get("auth_domain")
    if not team or not cf("GET", account + "/access/identity_providers"):
        raise Stop("Előbb kapcsold be a Zero Trustot a Cloudflare felületén, és állíts be benne egy belépési módot.")
    if any(host in str(a.get("domain")) for a in cf("GET", account + "/access/apps?per_page=1000") or []):
        raise Stop("Ehhez a címhez már tartozik egy védett alkalmazás: %s. Válassz másikat." % host)
    ids: dict = {}
    name = "%s %s %s" % (NAME, host, secrets.token_hex(4))  # erről ismerjük fel a sajátunkat, ha a válasz elveszett

    def create(kind: str, base: str, body: dict, find: str, key: str = "name") -> dict:
        ids["trying"] = [kind, base, find, key, body[key]]
        note(dict(ids))
        new = cf("POST", base, body)
        del ids["trying"]
        ids[kind] = base + "/" + new["id"]
        note(dict(ids))
        return new
    policy = create("policy", account + "/access/policies", {"name": name, "decision": "allow", "include": [{"email": {"email": email}}]}, "?per_page=1000")
    app = create("app", account + "/access/apps", {"type": "self_hosted", "name": name, "domain": host, "session_duration": "24h", "app_launcher_visible": False,
                                                  "http_only_cookie_attribute": True, "same_site_cookie_attribute": "lax", "policies": [{"id": policy["id"], "precedence": 1}]}, "?per_page=1000")
    tunnel = create("tunnel", account + "/cfd_tunnel", {"name": name, "config_src": "cloudflare"}, "?is_deleted=false&name=" + urllib.parse.quote(name))
    where = ids["tunnel"]
    # a védelem kétszer is ellenőrzött: az alagút kapujánál és a Home ajtajánál
    guard = {"required": True, "teamName": team.removesuffix(".cloudflareaccess.com"), "audTag": [app["aud"]]}
    cf("PUT", where + "/configurations", {"config": {"ingress": [{"hostname": host, "service": "http://127.0.0.1:%d" % port, "originRequest": {"access": guard}},
                                                                {"service": "http_status:404"}]}})
    remote = {"kind": "signed", "host": host, "email": email, "port": port, "issuer": "https://" + team, "audience": app["aud"]}
    ready(remote, cf("GET", where + "/token"))
    create("dns", "/zones/%s/dns_records" % zone["id"], {"type": "CNAME", "name": host, "content": tunnel["id"] + ".cfargotunnel.com", "proxied": True},
           "?name=" + urllib.parse.quote(host), "content")
    return remote


def remove(cf, ids: dict, note) -> None:
    """Fordított sorrend: előbb a cím tűnik el, a védelem csak azután."""
    left = dict(ids)
    if "trying" in left:  # a kérés elment, a válasz nem jött meg: lehet, hogy mégis elkészült
        kind, base, find, key, value = left["trying"]
        for x in cf("GET", base + find) or []:
            if x.get(key) == value:
                left[kind] = base + "/" + x["id"]
        del left["trying"]
        note(dict(left))
    for kind in ("dns", "tunnel", "app", "policy"):
        if kind in left:
            if kind == "tunnel":
                cf("DELETE", left[kind] + "/connections")
            try:
                cf("DELETE", left[kind])
            except Stop as e:
                raise Stop(str(e) + " Ha még fut a cloudflared, állítsd le, és add ki újra ugyanezt a parancsot." if kind == "tunnel" else str(e)) from None
            del left[kind]
            note(dict(left))
