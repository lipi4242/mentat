"""A Home elérhetővé tétele telefonról vagy másik gépről. Alapból csak megmutatja, mit tenne; a --do hajtja végre.

    python3 -m fleet.home_publish tailscale --host gep.halo.ts.net --email en@example.com [--do]
    python3 -m fleet.home_publish cloudflare --host home.pelda.hu --email en@example.com [--do]
    python3 -m fleet.home_publish check        kívülről, belépés nélkül megpróbálja megnyitni: nem szabad sikerülnie
    python3 -m fleet.home_publish off [--do]   bezárja, és a Cloudflare-ből is leszedi, amit ez a parancs hozott létre

A Cloudflare-kulcsot a CLOUDFLARE_API_TOKEN változóból vagy rejtett beírásból veszi, és nem tárolja. Leírás: fleet/docs/workflows/home-elerese.md.
"""
from __future__ import annotations
import argparse
import getpass
import json
import os
from pathlib import Path
import tempfile
import urllib.error
from urllib.parse import urlsplit
import urllib.request

from fleet import home_door
from fleet.home_boxes import config
from fleet.home_cloudflare import Cloudflare, Stop, build, remove

PORT = 4518


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".home-")  # 0600
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None


def look(url: str) -> tuple[int, str]:
    try:
        with urllib.request.build_opener(NoRedirect).open(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15) as r:
            return r.status, ""
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Location") or ""


def check(remote: dict, look=look) -> tuple[bool, str]:
    """Belépés nélkül minden útnak zárva kell lennie; a 200 azt jelenti, hogy bárki látja."""
    host = remote["host"]
    if remote.get("kind") == "tailscale":
        return False, "Tailscale-nél innen nem ellenőrizhető: ez a gép maga is a hálózatod tagja. Nyisd meg egy Tailscale nélküli eszközön: https://%s/ ott nem jöhet be." % host
    team = urlsplit(str(remote.get("issuer"))).hostname or ""
    cloud = team.endswith(".cloudflareaccess.com")
    for path in ("/", "/api/mentat-home/v1/model", "/home.js"):
        try:
            code, to = look("https://" + host + path)
        except OSError:
            return False, "A cím még nem válaszol: https://%s/. A DNS-nek néhány perc kellhet." % host
        if cloud and code in (401, 403):
            return False, "Nem nyílt meg, de a belépő oldal sem jött elő (%d): https://%s%s. Nézd meg böngészőben, privát ablakban." % (code, host, path)
        if not (code in (302, 303, 307) and urlsplit(to).scheme == "https" and urlsplit(to).hostname == team or code in (401, 403)):
            return False, "BAJ: https://%s%s belépés nélkül %d választ ad. Zárd be: python3 -m fleet.home_publish off --do" % (host, path, code)
    return True, "Belépés nélkül zárva van: https://%s/" % host


def main(argv=None, home: Path | None = None, api=Cloudflare, look=look) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="op", required=True)
    for op in ("tailscale", "cloudflare"):
        p = sub.add_parser(op)
        p.add_argument("--host", required=True, type=str.lower)
        p.add_argument("--email", required=True)
        p.add_argument("--do", action="store_true")
    sub.add_parser("check")
    sub.add_parser("off").add_argument("--do", action="store_true")
    a = parser.parse_args(argv)
    base = (home or Path.home()) / ".config/mentat"
    path, made = base / "home.json", base / "home-cloudflare.json"
    cfg = config(path)
    if path.exists() and not cfg:
        parser.exit(1, "A %s nem olvasható, ezért nem írom felül.\n" % path)

    def cloud():
        return api(os.environ.get("CLOUDFLARE_API_TOKEN") or getpass.getpass("Cloudflare API-kulcs (nem látszik): "))
    try:
        if a.op == "check":
            if not (cfg.get("remote") or {}).get("host"):
                raise Stop("Nincs beállítva távoli elérés.")
            ok, text = check(cfg["remote"], look)
            print(text)
            return 0 if ok else 1
        if a.op == "off":
            ids = config(made)
            print("Bezárom a távoli ajtót" + (", és leszedem a Cloudflare-ből: " + ", ".join(k for k in ids if k != "trying") if ids else "") + ".")
            if a.do:
                save(path, {k: v for k, v in cfg.items() if k != "remote"})  # előbb itt zárul be
                print("Állítsd le a futó Home-ot és az alagutat is, addig az ajtaja nyitva van: python3 -m fleet.home_service off --do", flush=True)
                if ids:
                    remove(cloud(), ids, lambda left: save(made, left))
                    made.unlink(missing_ok=True)
                    (base / "home-tunnel.token").unlink(missing_ok=True)
                print("Kész. Tailscale-nél még: tailscale serve reset")
            return 0
        remote = {"kind": "tailscale", "host": a.host, "email": a.email, "port": PORT}
        home_door.remote({"remote": remote})  # a hibás címen itt elakad, mielőtt bármi létrejönne
        if cfg.get("remote") or config(made):
            raise Stop("Már van távoli elérés beállítva. Előbb zárd be: python3 -m fleet.home_publish off --do")
        if a.op == "tailscale":
            print("Beállítom: https://%s/ csak a saját Tailscale-hálózatodon, csak neki: %s" % (a.host, a.email))
            after = "tailscale serve --bg %d" % PORT
        else:
            print("Létrehozom, ebben a sorrendben: belépési szabály (csak %s), védett alkalmazás, alagút, és legvégül a cím: https://%s/" % (a.email, a.host))
            after = ""
        if a.do:
            if a.op == "cloudflare":
                # a helyi ajtó a cím előtt készül el: a cím egy pillanatig sem mutat védetlen helyre
                remote = build(cloud(), a.host, a.email, PORT, lambda ids: save(made, ids), lambda r, token: (save_token(base, token), save(path, {**cfg, "remote": r})))
            else:
                save(path, {**cfg, "remote": remote})
        steps = ["python3 -m fleet.home_service on --do    (elindítja a háttérben%s)" % ("" if after else ", az alagúttal együtt"), *filter(None, [after]), "python3 -m fleet.home_publish check"]
        print("Kész. Még ennyi:" if a.do else "Eddig semmi nem változott; a --do hajtja végre. Utána:", *("  %d. %s" % row for row in enumerate(steps, 1)), sep="\n")
        return 0
    except (Stop, ValueError) as e:
        parser.exit(1, str(e) + ("\nAmi már elkészült, így szedhető le: python3 -m fleet.home_publish off --do" if a.op == "cloudflare" and a.do and config(made) else "") + "\n")


def save_token(base: Path, token: str) -> None:
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    file = base / "home-tunnel.token"
    file.unlink(missing_ok=True)
    with os.fdopen(os.open(file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        f.write(token)


if __name__ == "__main__":
    raise SystemExit(main())
