"""A Fiókok lap többi programja: Codex, Pi, OpenCode. Az állapotot a program saját parancsa mondja meg.

Belépési fájlt nem nyitunk meg, be- és kiléptetést nem indítunk. A programok kimenetéből csak az
állapot és a szolgáltató neve megy tovább; a nyers szövegben kulcsrészlet vagy cím is állhat.
A kérés nem vár: a parancs a háttérben fut, az eredmény öt percig él.
"""
from __future__ import annotations
import json
from pathlib import Path
import shutil
import threading
import time

from fleet import harness_install
from fleet.home_login import Refused
from fleet.home_probe import PROBES, run

TOOLS_PATH = "/api/mentat-home/v1/tools"
TTL_S = 300


class Tools:
    def __init__(self, home: Path | None = None, which=shutil.which, run=run, now=time.monotonic, ttl=TTL_S):
        self.home, self.which, self.run, self.now, self.ttl = Path(home or Path.home()), which, run, now, ttl
        self.lock, self.work, self.cache, self.busy = threading.Lock(), threading.Lock(), {}, {}

    def view(self) -> dict:
        return {"schema": 1, "tools": [self._row(name) for name in PROBES]}

    def _row(self, name: str) -> dict:
        exe = self.which(name)
        if not exe:
            return {"tool": name, "installed": False, "state": "unknown", "providers": [], "mentat": None}
        with self.lock:
            at, state, providers, mentat = self.cache.get(name, (None, "checking", [], None))
            if name not in self.busy and (at is None or self.now() - at >= self.ttl):
                job = self.busy[name] = threading.Thread(target=self._read, args=(name, exe), daemon=True)
                job.start()
        return {"tool": name, "installed": True, "state": state, "providers": providers, "mentat": mentat}

    def install(self, name: str) -> None:
        """A Mentat két bővítménye ebbe a programba; más bővítményhez és beállításhoz nem nyúl."""
        if name not in harness_install.TARGET or not self.which(name):
            raise Refused("Ez a program nincs telepítve ezen a gépen.")
        if not harness_install.works():
            raise Refused(harness_install.WINDOWS)
        with self.work:
            try:
                harness_install.apply(self.home, name)
            except SystemExit:
                raise Refused("A bővítmény helyén más van, ezért nem nyúltam hozzá.") from None
        with self.lock:
            self.cache.pop(name, None)

    def _read(self, name: str, exe: str) -> None:
        def call(*args):
            return self.run([exe, *args], self.home)
        try:
            state, providers = PROBES[name](call)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, json.JSONDecodeError):
            state, providers = "unknown", []
        try:  # a Codex védelme máshogy települ, Windowson pedig nem megy: ott nem mondunk róla semmit
            mentat = harness_install.state(self.home, name) if name in harness_install.TARGET and harness_install.works() else None
        except OSError:
            mentat = None
        with self.lock:
            self.cache[name] = (self.now(), state, providers, mentat)
            del self.busy[name]
