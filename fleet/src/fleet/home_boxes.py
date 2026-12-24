"""A szerverek a Home-nak: a gazda saját ssh-hozzáférésével, csak olvasással, háttérben és ritkán; a felület sosem vár rájuk.

A beállítás a gazda gépén áll, `~/.config/mentat/home.json`, és nem kötelező:
  {"boxes": ["felh@gep", {"ssh": "gazda@gep", "as": "ágensek-felhasználója"}], "manager": "ágens",
   "people": {"ágens": {"name": "…", "role": "…"}}, "machines": {"felh@gep": {"name": "…", "place": "…", "purpose": "…"}},
   "tasks": {"box": "felh@gep", "agent": "ágens"}}
A szerveren a két rögzített szonda fut (home_box.py, home_items.py), a szabványos bemeneten átadva.
"""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import threading
import time

from fleet import home_box, home_items

EVERY = 120
_TARGET = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*@[A-Za-z0-9][A-Za-z0-9.-]*")
_ID = re.compile(r"[0-9A-Za-z]{10,40}")
_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
_FOLDER = re.compile(rb"""(?<![\w.])(?:/(?:Users|home)/[^\s/"\\]+|/root)/(?:[^\s/"\\]+/)*""")


def config(path: Path) -> dict:
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def place(box) -> tuple[str, str] | None:
    """(ssh-cél, a szonda indító parancsa), vagy None, ha a beállítás nem ilyen alakú."""
    target, user = (box.get("ssh"), box.get("as")) if isinstance(box, dict) else (box, "")
    if not isinstance(target, str) or not _TARGET.fullmatch(target):
        return None
    if user == "":
        return target, "python3 -I -"
    # a szonda a megadott felhasználóé, a belépőé csak az út odáig
    return (target, "sudo -n -u " + user + " -H python3 -I -") if isinstance(user, str) and _NAME.fullmatch(user) else None


def plain(raw: bytes) -> bytes:
    """A feladatok szövegéből a szerver mappái kimaradnak, a fájl neve marad."""
    return _FOLDER.sub("…/".encode(), raw)


def ssh(target: str, command: str, probe):
    """A szonda válasza, vagy None. A célt a hívó ellenőrzi, a parancs a kódban áll."""
    try:
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "--", target, command],
                           input=Path(probe.__file__).read_bytes(), capture_output=True, timeout=90)
        d = json.loads(plain(r.stdout) if probe is home_items else r.stdout) if r.returncode == 0 else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    return d if isinstance(d, dict) and d.get("schema") == 1 else None


def sound(d) -> bool:
    """A válasz váza ép-e; egy sérült válasz olyan, mintha a szerver nem felelt volna."""
    shape = {"machine": dict, "sessions": list, "people": dict, "roster": (list, type(None)), "projects": dict, "times": list, "done": list, "items": list}
    return isinstance(d, dict) and all(isinstance(d[k], t) for k, t in shape.items() if k in d)


class Boxes:
    """`boxes`: {cél: {"at": utolsó válasz, "data": …, "silent": igaz, ha most nem válaszolt}}; `items` ugyanígy."""

    def __init__(self, path: Path, ask=ssh, now=time.time):
        self.path, self.ask, self.now = path, ask, now
        self.cfg, self.boxes, self.items, self.ignored, self.lost = config(path), {}, None, 0, False
        self.next, self.lock = 0.0, threading.Lock()

    def _one(self, old, target, command, probe):
        try:
            data = self.ask(target, command, probe)
            data = data if sound(data) else None
        except Exception:  # noqa: BLE001 — egy hibás szerver nem viheti el a többit
            data = None
        # a néma szerver utolsó ismert adata megmarad, de jelölve: nem tűnik el, és nem is látszik frissnek
        return {"at": self.now(), "data": data, "silent": False} if data else {**(old or {"at": None, "data": None}), "silent": True}

    def refresh(self) -> None:
        cfg = config(self.path)
        listed = cfg.get("boxes") if isinstance(cfg.get("boxes"), list) else []
        places = {}
        for p in filter(None, map(place, listed)):
            places.setdefault(*p)  # egy gép egy sor: a második felhasználót a hibák közt jelezzük
        job = cfg.get("tasks") if isinstance(cfg.get("tasks"), dict) else {}
        source = place(job.get("box")) if _NAME.fullmatch(str(job.get("agent"))) else None
        boxes = {t: self.boxes.get(t) or {"at": None, "data": None, "silent": None} for t in places}
        # az elírt sor ne tűnjön el szó nélkül: a felület megmondja, hogy van ilyen
        self.lost = bool(cfg.get("tasks")) and not source
        self.ignored = len(listed) - len(places) + self.lost + bool(not cfg and self.path.exists())
        self.cfg, self.boxes = cfg, boxes
        with ThreadPoolExecutor(8) as pool:
            items = pool.submit(self._one, self.items, source[0], source[1] + " " + job["agent"], home_items) if source else None
            for target, row in zip(places, pool.map(lambda t: self._one(boxes[t], t, places[t], home_box), places)):
                self.boxes = {**self.boxes, target: row}
            self.items = items.result() if items else None

    def item(self, ident: str) -> dict | None:
        """Egy tétel feltételei kérésre: a teljes listához ez túl lassú lenne. Az azonosítót a hívó a listából veszi."""
        job = self.cfg.get("tasks") or {}
        where = place(job.get("box"))
        if not where or not _NAME.fullmatch(str(job.get("agent"))) or not _ID.fullmatch(ident):
            return None
        d = self.ask(where[0], where[1] + " " + job["agent"] + " " + ident, home_items)
        return d and d.get("item")

    def view(self) -> Boxes:
        with self.lock:
            due = self.now() >= self.next
            if due:
                self.next = self.now() + EVERY
        if due:
            threading.Thread(target=self.refresh, daemon=True).start()
        return self
