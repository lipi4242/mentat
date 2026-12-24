"""Ki nyithatja meg a Home-ot. Alapból csak ez a gép; kívülről csak aláírt vagy a saját hálózat által igazolt belépéssel.

A távoli ajtó is csak a 127.0.0.1-en hallgat: a külső címet egy alagút vagy fordított proxy adja. Mivel az alagút forgalma is
helyinek látszik, a „helyi, tehát megbízható” itt nem igaz: minden kérés igazol, a kép és a stíluslap is.
Beállítás (`~/.config/mentat/home.json`, "remote" kulcs), leírás: fleet/docs/workflows/home-elerese.md.
"""
from __future__ import annotations
import re

from fleet.home_signed import DENIED, Signed

_HOST = re.compile(r"(?=.{4,253}$)[a-z0-9-]+(\.[a-z0-9-]+)+")
_HEADER = re.compile(r"[A-Za-z][A-Za-z0-9-]{1,60}")


class Local:
    """A gép saját böngészője. DNS-átkötés ellen: idegen név alatt ez a gép sem szolgál ki semmit."""

    def refuse(self, headers, port):
        return None if headers.get_all("Host") in (["127.0.0.1:%d" % port], ["localhost:%d" % port]) else (421, "Ismeretlen cím.")

    def origin(self, headers):
        return "http://" + str(headers.get("Host"))


class Tailnet:
    """A saját Tailscale-hálózat: a `tailscale serve` írja be, ki kérdez, és a kívülről hozott ilyen fejlécet kiveszi."""

    def __init__(self, host, email):
        self.host, self.email = host, email.casefold()

    def origin(self, headers):
        return "https://" + self.host

    def refuse(self, headers, port):
        who = headers.get_all("Tailscale-User-Login") or []
        return None if headers.get_all("Host") == [self.host] and [w.casefold() for w in who] == [self.email] else DENIED


def remote(cfg: dict):
    """(ajtó, port) a beállításból; None, ha nincs; ValueError, ha félkész: félkész ajtó nem nyílik ki."""
    r = cfg.get("remote")
    if r is None:
        return None
    try:
        host, email, port = r["host"], r["email"], r.get("port", 4518)
        ok = _HOST.fullmatch(host) and "@" in email and type(port) is int and 1024 <= port < 65536
        if r["kind"] == "tailscale":
            door = Tailnet(host, email)
        elif r["kind"] == "signed":
            door = Signed(host, email, r["issuer"], r["audience"], r.get("header", "Cf-Access-Jwt-Assertion"), r.get("keys"))
            ok = ok and door.url.startswith("https://") and door.issuer.startswith("https://") and door.audience and _HEADER.fullmatch(door.header)
        else:
            ok = False
    except (KeyError, TypeError, AttributeError):
        ok = False
    if not ok:
        raise ValueError("A távoli elérés beállítása hiányos (home.json, remote). Kívülről most nem érhető el.")
    return door, port
