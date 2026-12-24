"""Amit a Home maga jegyez meg ezen a gépen: a közelmúltban látott ágensek és a backlog sorrendje.

`~/.local/state/mentat/home.json`. A sorrend a gazdáé, és minden szűrésben ugyanaz: egyetlen lista, nem nézetenkénti szám.
"""
from __future__ import annotations
import json
import os
from pathlib import Path
import tempfile
import threading

KEEP = {"local": 24 * 3600, "always": 7 * 24 * 3600}  # ennyi jelentkezés nélküli idő után tűnik el egy ágens


class Store:
    def __init__(self, path: Path | None = None):
        self.path = path or Path.home() / ".local/state/mentat/home.json"
        self.lock, self.broken = threading.Lock(), False
        self.data = self._read()

    def _read(self) -> dict:
        blank = {"schema": 1, "seen": {}, "order": []}
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            if d["schema"] == 1 and isinstance(d["seen"], dict) and isinstance(d["order"], list):
                return {**blank, **d}
            self.broken = True
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError):
            self.broken = True  # az olvashatatlan fájlt nem írjuk felül: a gazda sorrendje lehet benne
        return blank

    def _write(self) -> None:
        if self.broken:
            raise OSError("a mentett sorrend nem olvasható")
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".home-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", errors="replace") as f:  # félbevágott emoji egy címben ne akassza meg
                json.dump(self.data, f, ensure_ascii=False)
            os.replace(tmp, self.path)
        except BaseException:
            os.unlink(tmp)
            raise

    def remember(self, agents: list[dict], now: float, lost=()) -> list[dict]:
        """A most látottak, és akik nemrég tűntek el (állapotuk „off”). A régieket elfelejti. `lost`: amelyik programot most nem látjuk."""
        with self.lock:
            seen, here = self.data["seen"], {a["id"] for a in agents}
            fresh = {i: {"at": a["seen"], "agent": a} for a in agents if a["seen"] for i in [a["id"]]}
            # egy program egyszeri hívása is munkamenet, amíg fut; utána név és téma nélkül nincs mit mutatni róla
            old = {i: r for i, r in seen.items() if i not in here and now - r["at"] < KEEP.get(r["agent"]["kind"], 0) and (r["agent"].get("name") or r["agent"].get("doing"))}
            new = {**old, **fresh}
            # percenként elég: a felület 5 másodpercenként kérdez
            if set(new) != set(seen) or any(new[i]["at"] - seen[i]["at"] > 60 for i in new):
                self.data["seen"] = new
                try:
                    self._write()
                except OSError:
                    pass
            return [dict(r["agent"], state="unknown" if r["agent"]["harness"] in lost else "off", since=r["at"], seen=r["at"], package=None) for r in old.values()]

    def rank(self, items: list[dict]) -> list[dict]:
        """Előbb a gazda sorrendje, utána a még be nem soroltak: folyamatban lévő, majd fontosság, majd a backlog sorrendje."""
        place = {i: n for n, i in enumerate(self.data["order"])}
        stage = {"taken": 0, "review": 0, "issued": 1, "hold": 2}
        return sorted(items, key=lambda i: (place.get(i["id"], len(place)), stage.get(i["stage"], 3), i["priority"] or 9, i["position"], i["id"]))

    def move(self, item: str, before: str | None, after: str | None, items: list[dict]) -> None:
        """A tétel egy másik elé vagy mögé kerül. A teljes sorrendet mentjük, így a szűrt nézet sem hazudik a többiről."""
        with self.lock:  # a számolás is belül: két egyszerre érkező mozgatás egyike se vesszen el
            order, to = [i["id"] for i in self.rank(items)], before or after
            if item not in order or to not in order or item == to:
                raise KeyError(item)
            order.remove(item)
            order.insert(order.index(to) + (0 if before else 1), item)
            old, self.data["order"] = self.data["order"], order
            try:
                self._write()
            except OSError:
                self.data["order"] = old
                raise
