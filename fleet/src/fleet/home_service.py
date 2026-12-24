"""A Home a háttérben: bejelentkezéskor magától indul, és ha leáll, újraindul. Alapból csak megmutatja, mit tenne.

    python3 -m fleet.home_service on [--do]     Macen launchd, Linuxon a felhasználó systemd-je
    python3 -m fleet.home_service status
    python3 -m fleet.home_service off [--do]

Ha a Cloudflare-elérés be van állítva (home_publish), az alagutat is viszi. Leírás: fleet/docs/workflows/home-elerese.md.
"""
from __future__ import annotations
import argparse
import http.client
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from fleet.home_boxes import config
from fleet.home_keeper import Launchd, Systemd

SRC = Path(__file__).resolve().parents[1]
PORT = 4517


def jobs(home: Path, which=shutil.which) -> dict[str, tuple[list[str], dict]]:
    """Név → (parancs, környezet). Az alagút csak akkor, ha a Home oldali védelem is áll."""
    path = os.pathsep.join(dict.fromkeys([*(str(Path(p).parent) for p in map(which, ("claude", "openssl", "ssh", "git", "cloudflared")) if p), "/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"]))
    out = {"mentat-home": ([sys.executable, "-m", "fleet.home_reader", "--port", str(PORT)], {"PYTHONPATH": str(SRC), "PATH": path, "PYTHONDONTWRITEBYTECODE": "1"})}
    token = home / ".config/mentat/home-tunnel.token"
    if token.exists() and (config(home / ".config/mentat/home.json").get("remote") or {}).get("kind") == "signed":
        tunnel = which("cloudflared")
        if not tunnel:
            raise ValueError("Az alagúthoz a cloudflared is kell: telepítsd, és futtasd újra.")
        out["mentat-home-tunnel"] = ([tunnel, "tunnel", "--no-autoupdate", "run", "--token-file", str(token)], {"PATH": path})
    return out


def run(*command: str) -> bool:
    try:
        return subprocess.run(command, capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def answers(tries=1) -> bool:
    for n in range(tries):
        con = http.client.HTTPConnection("127.0.0.1", PORT, timeout=3)  # közvetlenül: beállított proxyn át sem kérdez mást
        try:
            con.request("GET", "/")
            return (con.getresponse().headers.get("Server") or "").startswith("MentatHome")
        except (OSError, http.client.HTTPException):
            time.sleep(0.5 if n + 1 < tries else 0)
        finally:
            con.close()
    return False


NAMES = ("mentat-home-tunnel", "mentat-home")


def main(argv=None, home: Path | None = None, system=sys.platform, run=run, answers=answers, which=shutil.which) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="op", required=True)
    for op in ("on", "off"):
        sub.add_parser(op).add_argument("--do", action="store_true")
    sub.add_parser("status")
    a = parser.parse_args(argv)
    if system == "win32":
        parser.exit(1, "Windowson a Home egyelőre nem fut magától a háttérben. Indítsd így: python -m fleet.home_reader --open\n")
    home = home or Path.home()
    keeper = Launchd(home, run) if system == "darwin" else Systemd(home, run)
    ours = [n for n in NAMES if keeper.file(n).exists()]
    if a.op == "status":
        for n in ours:
            print("%s: %s" % (n, "fut" if keeper.running(n) else "NEM fut"))
        up = answers()
        print("A Home %s: http://127.0.0.1:%d/" % ("válaszol" if up else "nem válaszol", PORT))
        return 0 if up and all(map(keeper.running, ours)) else 1
    if a.op == "off":
        print("Leállítom és kiveszem az indulásból: " + (", ".join(ours) or "nincs mit"))
        for n in ours if a.do else ():
            keeper.stop(n)
            keeper.file(n).unlink()
        return 0
    try:
        want = {n: keeper.text(n, *job) for n, job in jobs(home, which).items()}
    except ValueError as e:
        parser.exit(1, str(e) + "\n")
    print("Magától induló szolgáltatás lesz: " + ", ".join(want) + "".join("\n  " + str(keeper.file(n)) for n in want))
    if not a.do:
        print("Eddig semmi nem változott; a --do hajtja végre.")
        return 0
    if not ours and answers():
        parser.exit(1, "A Home már fut kézzel indítva ezen a porton. Állítsd le, és futtasd újra.\n")
    for n in ours:
        keeper.stop(n)
        keeper.file(n).unlink()
    for n, text in want.items():
        keeper.dir.mkdir(parents=True, exist_ok=True)
        keeper.file(n).write_bytes(text)
        if not keeper.start(n):
            parser.exit(1, "Nem indult el: %s. A leszedés: python3 -m fleet.home_service off --do\n" % n)
    if not answers(tries=30):
        parser.exit(1, "Elindult, de nem válaszol. Napló Macen: ~/Library/Logs/mentat-home.log, Linuxon: journalctl --user -u mentat-home\n")
    print("Fut, és bejelentkezéskor magától indul: http://127.0.0.1:%d/" % PORT + ("" if system == "darwin" else "\nHogy kijelentkezve is fusson: loginctl enable-linger"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
