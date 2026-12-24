"""Belépés a Home-ból ezen a gépen: gomb → `claude auth login` → a böngésző → kész (0.9).

A hivatalos programot indítjuk, a saját módján: az nyitja meg a böngészőt, és rendesen kód nélkül
végez. Ha kódot kér, azt a Home mezője adja át a program bemenetén. A kód sehol máshol nem jelenik
meg: nincs argumentumban, naplóban, válaszban, hibaszövegben. Más parancs innen nem indítható.
"""
from __future__ import annotations
import contextlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time

from fleet import home_windows
from fleet.home_accounts import Accounts

LIFE_S, GRACE_S = 900, 3
CODE = re.compile(r"[A-Za-z0-9_-]{16,512}(#[A-Za-z0-9_-]{8,512})?")
_ASKS, _DONE = re.compile(r"paste code", re.I), re.compile(r"login successful", re.I)

class Refused(Exception):
    """A kérés nem hajtható végre; a szövege a felületre megy."""


class Logins(Accounts):
    def __init__(self, home: Path | None = None, claude: str | None = None, now=time.monotonic, life=LIFE_S):
        super().__init__(Path(home or Path.home()), claude or shutil.which("claude"))
        self.now, self.life, self.lock, self.open, self.closed = now, life, threading.Lock(), {}, False

    def view(self) -> dict:
        names, rows = self.accounts() if self.claude else [], {}

        def read(name):
            rows[name] = self._status(name)
        threads = [threading.Thread(target=read, args=(n,), daemon=True) for n in names]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        return {"schema": 1, "installed": bool(self.claude),
                "accounts": [{"account": n, **rows[n], "login": self._phase(n)} for n in names]}

    def _phase(self, account: str) -> str | None:
        with self.lock:
            job = self.open.get(account)
            return job["phase"] if job else None

    def start(self, account: str) -> None:
        if not self.claude:
            raise Refused("A Claude Code nincs telepítve ezen a gépen.")
        if account not in self.accounts():
            raise Refused("Ezen a gépen nincs ilyen fiók.")
        with self.lock:
            job = self.open.get(account)
            if self.closed:
                raise Refused("A Home éppen leáll.")
            if job and (job["phase"] in ("browser", "checking") or job["proc"].poll() is None):
                raise Refused("Ehhez a fiókhoz már folyamatban van egy belépés.")
            proc = subprocess.Popen([self.claude, "auth", "login"], env=self._env(account), stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
            job = self.open[account] = {"phase": "browser", "proc": proc, "asks": False, "sent": False, "seen": ""}
        killer = threading.Timer(self.life, self._stop, (job, "expired"))
        killer.daemon = True
        killer.start()
        threading.Thread(target=self._follow, args=(job, killer), daemon=True).start()

    def _follow(self, job: dict, killer: threading.Timer) -> None:
        proc = job["proc"]

        def read():
            with proc.stdout:
                while chunk := proc.stdout.read1(4096):
                    job["seen"] = (job["seen"] + chunk.decode(errors="replace"))[-8192:]
                    job["asks"] = job["asks"] or bool(_ASKS.search(job["seen"]))
        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        code = proc.wait()  # a kilépés számít: egy elindított böngésző a kimenetet tovább is nyitva tarthatja
        killer.cancel()
        reader.join(2)
        with self.lock:
            with contextlib.suppress(OSError):
                proc.stdin.close()
            if job["phase"] in ("browser", "checking"):
                job["phase"] = "done" if code == 0 and _DONE.search(job["seen"]) else "failed"

    def _stop(self, job: dict, phase: str) -> None:
        with self.lock:
            if job["phase"] in ("browser", "checking"):
                job["phase"] = phase
                if os.name == "nt":  # ott a leállítás csak az indítót érné el, a mögötte futó programot nem
                    with contextlib.suppress(OSError, subprocess.TimeoutExpired):
                        home_windows.stop(job["proc"].pid)
                else:
                    job["proc"].terminate()
                hard = threading.Timer(GRACE_S, job["proc"].kill)  # aki a kérésre nem áll le
                hard.daemon = True
                hard.start()

    def code(self, account: str, code: str) -> None:
        if not CODE.fullmatch(code):
            raise Refused("Ez nem úgy néz ki, mint egy belépési kód. Másold ki újra a Claude oldaláról.")
        with self.lock:
            job = self.open.get(account)
            if not job or job["phase"] != "browser" or not job["asks"] or job["sent"]:
                raise Refused("Most nem vár kódot a belépés. Kezdd újra.")
            job["sent"], job["phase"] = True, "checking"
            try:
                job["proc"].stdin.write(code.encode() + b"\n")
                job["proc"].stdin.flush()
            except (OSError, ValueError):  # közben kilépett
                job["phase"] = "failed"

    def cancel(self, account: str) -> None:
        job = self.open.get(account)
        if job:
            self._stop(job, "cancelled")

    def close(self) -> None:
        with self.lock:
            self.closed = True
        jobs = list(self.open.values())
        for job in jobs:
            self._stop(job, "cancelled")
        for job in jobs:
            try:
                job["proc"].wait(GRACE_S)
            except subprocess.TimeoutExpired:
                job["proc"].kill()
