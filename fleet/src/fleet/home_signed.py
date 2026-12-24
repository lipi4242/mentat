"""Aláírt belépés ellenőrzése (JWT, RS256) a távoli ajtóhoz. Az aláírást az openssl nézi meg, nem saját kód."""
from __future__ import annotations
import base64
import binascii
import hashlib
import http.client
import json
from pathlib import Path
import subprocess
import tempfile
import threading
import time
from urllib.parse import urlsplit

DENIED = 403, "Ehhez a címhez nincs hozzáférésed."
FRESH, STALE = 3600, 6 * 3600  # ennyi után kérjük le újra a kulcsokat, és ennyi után nem hiszünk a régieknek
_FEW = threading.BoundedSemaphore(4)  # egyszerre ennyi openssl futhat, bárhányan kopogtatnak


def _unpack(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _der(tag: int, body: bytes) -> bytes:
    n = len(body)
    size = bytes([n]) if n < 128 else bytes([128 + (n.bit_length() + 7) // 8]) + n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([tag]) + size + body


def pem(jwk: dict) -> bytes:
    """A kibocsátó nyilvános RSA-kulcsa abban az alakban, amit az openssl olvas."""
    n, e = (int.from_bytes(_unpack(jwk[k]), "big") for k in ("n", "e"))
    if jwk.get("kty") != "RSA" or n.bit_length() < 2048 or e < 3:
        raise ValueError("nem használható kulcs")
    key = _der(0x30, b"".join(_der(2, x.to_bytes(x.bit_length() // 8 + 1, "big")) for x in (n, e)))
    info = _der(0x30, bytes.fromhex("300d06092a864886f70d0101010500") + _der(3, b"\0" + key))
    return b"-----BEGIN PUBLIC KEY-----\n" + base64.encodebytes(info) + b"-----END PUBLIC KEY-----\n"


def signed_by(key: bytes, message: bytes, signature: bytes) -> bool:
    """Az aláírást az openssl ellenőrzi, nem saját kód."""
    with _FEW, tempfile.TemporaryDirectory(prefix="mentat-") as d:
        (Path(d) / "k").write_bytes(key)
        (Path(d) / "s").write_bytes(signature)
        r = subprocess.run(["openssl", "dgst", "-sha256", "-verify", d + "/k", "-signature", d + "/s"], input=message, capture_output=True, timeout=10)
    return r.returncode == 0 and r.stdout.strip() == b"Verified OK"


def fetch(url: str) -> dict:
    to = urlsplit(url)
    con = http.client.HTTPSConnection(to.netloc, timeout=8)  # átirányítást nem követ: a kulcs csak a megadott helyről jöhet
    try:
        con.request("GET", to.path + ("?" + to.query if to.query else ""))
        r = con.getresponse()
        if r.status != 200:
            raise OSError("a kulcs nem kérhető le")
        return {k["kid"]: k for k in json.loads(r.read(200_000))["keys"]}
    finally:
        con.close()


class Signed:
    """Aláírt belépés (JWT, RS256): Cloudflare Access, vagy bármely proxy, amely ilyet ad."""

    def __init__(self, host, email, issuer, audience, header="Cf-Access-Jwt-Assertion", keys=None, now=time.time, fetch=fetch):
        self.host, self.email, self.issuer, self.audience, self.header = host, email.casefold(), issuer, audience, header
        self.url, self.now, self.fetch = keys or issuer + "/cdn-cgi/access/certs", now, fetch
        self.keys, self.asked, self.got, self.good, self.lock = {}, 0.0, 0.0, {}, threading.Lock()

    def origin(self, headers):
        return "https://" + self.host

    def _key(self, kid):
        """A kibocsátó most is érvényes kulcsa. Ismeretlen számra percenként legfeljebb egyszer kérdezünk; aki közben jön, megvárja."""
        with self.lock:
            now = self.now()
            if (kid not in self.keys or now - self.got > FRESH) and now - self.asked > (60 if self.keys else 5):
                self.asked = now
                try:
                    self.keys, self.got = self.fetch(self.url), now
                except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
                    pass  # a meglévő kulcsok STALE ideig még jók
            if now - self.got > STALE:
                raise KeyError(kid)
            return self.keys[kid]

    def _until(self, token: str) -> tuple[float, str]:
        """Meddig jó ez a belépés, és melyik kulccsal írták alá; minden más kivétel."""
        head, body, signature = token.split(".")
        top, claims = json.loads(_unpack(head)), json.loads(_unpack(body))
        aud = claims["aud"] if isinstance(claims["aud"], list) else [claims["aud"]]
        if top["alg"] != "RS256" or claims["iss"] != self.issuer or self.audience not in aud or claims.get("type", "app") != "app" \
                or claims["email"].casefold() != self.email or claims.get("email_verified", True) is not True \
                or claims.get("nbf", 0) > self.now() + 30 or claims["exp"] <= self.now():
            raise ValueError("nem ide szól")
        if not signed_by(pem(self._key(top["kid"])), (head + "." + body).encode(), _unpack(signature)):
            raise ValueError("hamis aláírás")
        return float(claims["exp"]), top["kid"]

    def refuse(self, headers, port):
        tokens = headers.get_all(self.header) or []
        if headers.get_all("Host") != [self.host] or len(tokens) != 1 or len(tokens[0]) > 8192:
            return DENIED
        mark = hashlib.sha256(tokens[0].encode()).digest()
        try:
            until, kid = self.good.get(mark, (0, ""))
            if until <= self.now():
                until, kid = self._until(tokens[0])
                self.good = {k: v for k, v in self.good.items() if v[0] > self.now()} | {mark: (until, kid)}
            self._key(kid)  # a visszavont kulccsal aláírt belépés sem marad jó
        except (ValueError, KeyError, TypeError, AttributeError, OSError, http.client.HTTPException, binascii.Error, subprocess.SubprocessError):
            return DENIED  # ha a kulcs nem kérhető le, akkor sem nyílik ki
        return None
