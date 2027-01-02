"""web — a request that carries a token goes to the address that was configured, and nowhere else.

    send(req, timeout)   like urllib.request.urlopen, but it follows no redirect (urllib would send
                         the token header on to the new address; here a 3xx is an HTTPError), and it
                         refuses plain http to a public address (ValueError, before anything is sent)

Plain http stays allowed on this computer and on a private network (a LAN or tailnet address, a name
without a dot, .local, .internal, .ts.net).
"""
from __future__ import annotations

import ipaddress
import socket
import urllib.parse
import urllib.request

PRIVATE_NAMES = (".local", ".internal", ".ts.net", ".localhost", ".test")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_send = urllib.request.build_opener(_NoRedirect).open


def private(host: str) -> bool:
    try:
        host = socket.inet_ntoa(socket.inet_aton(host))   # the short and the purely numeric forms
    except (OSError, ValueError):
        pass
    try:
        return not ipaddress.ip_address(host).is_global
    except ValueError:
        name = host.lower().rstrip(".")
        return bool(name) and ("." not in name or name.endswith(PRIVATE_NAMES))


def check(url: str) -> None:
    p = urllib.parse.urlsplit(url)
    if p.scheme == "https" and p.hostname or p.scheme == "http" and private(p.hostname or ""):
        return
    raise ValueError(f"{p.scheme}://{p.hostname or ''} is not safe for a token: use https")


def send(req: urllib.request.Request, timeout: float):
    check(req.full_url)
    return _send(req, timeout=timeout)
