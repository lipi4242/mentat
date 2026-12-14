"""A PENDING telepítés előtti unit mentése, és EGYSZERI visszaállítása a reconcile-ból.

Egy `fleet install` PENDING-gel is zárulhat: a processz fut, de a postcheck még nem
dőlt el, és a döntést a reconcile hozza meg később. A tranzakció mentése a telepítés
végén elveszne, így egy később bukó postcheck után csak karantén maradt, a régi, működő
unit nem jött vissza. Ezért a telepítés az ÁGENS SAJÁT unitjának (a unit-fájl és a
drop-in könyvtára) régi tartalmát ide menti. Az első bukott utó-postcheck visszaírja,
újratölti a systemd-t, újraindítja a unitot, és riaszt: a régi unit elfedheti a hibát.
A mentés egyszer használható (a visszaírás előtt törlődik), és egy zöld postcheck után
eldobjuk. A felügyeleti unitokat (reconcile-timer stb.) ez szándékosan nem írja vissza:
a reconcile nem írhatja át a saját ütemezését.
"""
from __future__ import annotations
import json
import os
from pathlib import Path


def path(agent: str, state_dir: Path) -> Path:
    return Path(state_dir) / f"{agent}.install-backup.json"


def own_unit(snapshot: dict, unit_dir: Path, unit: str) -> dict:
    """{útvonal: régi szöveg vagy None} — csak az ágens unit-fájlja és drop-injei."""
    own, dropins = Path(unit_dir) / unit, Path(unit_dir) / f"{unit}.d"
    return {p: v for p, v in snapshot.items() if Path(p) == own or Path(p).parent == dropins}


def save(agent: str, files: dict, state_dir: Path, *, now: float) -> None:
    if not files:
        return
    p = path(agent, state_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_text(json.dumps({"at": now, "files": files}, ensure_ascii=False))
    os.replace(tmp, p)


def discard(agent: str, state_dir: Path) -> None:
    path(agent, state_dir).unlink(missing_ok=True)


def restore(entry: dict, state_dir: Path, *, sysctl, alert, log) -> bool:
    """True, ha volt mentés, és visszaállt. A mentés a visszaírás ELŐTT törlődik: egyszer fut."""
    a, unit = entry["agent"], entry["unit"]
    p = path(a, state_dir)
    try:
        doc = json.loads(p.read_text())
    except FileNotFoundError:
        return False
    except (OSError, ValueError) as e:
        log(f"{a}: a telepítés előtti unit-mentés nem olvasható ({type(e).__name__}) — nem állítom vissza")
        return False
    p.unlink(missing_ok=True)
    for f, old in (doc.get("files") or {}).items():
        f = Path(f)
        if old is None:
            f.unlink(missing_ok=True)
        else:
            f.parent.mkdir(parents=True, exist_ok=True)
            tmp = f.with_name(f".{f.name}.fleet-tmp")
            tmp.write_text(old)
            os.replace(tmp, f)
    sysctl("daemon-reload")
    rc = sysctl("restart", unit)
    msg = (f"↩ {a}: a telepítés utáni postcheck bukott — a telepítés előtti unit visszaállítva "
           f"és újraindítva" + ("" if rc == 0 else f", de az újraindítás hibával tért vissza ({rc})")
           + ". A régi unit elfedheti a hibát: nézd meg, mi bukott.")
    log(msg)
    alert(f"install-rollback:{a}:{int(doc.get('at') or 0)}", msg)
    return True
