"""Olvasás-módosítás-írás egy JSON-fájlra, amelyet MÁS folyamatok is írnak.

A ~/.claude.json-t a box minden futó claude-ja és minden `fleet install` írja,
mindig a teljes fájlt. Ha mi beolvassuk, kiegészítjük és visszaírjuk, ami a kettő
között került bele, az elveszne. Ezért:

1. a fleet-írók egymás közt sorban mennek: kizárólagos `flock` a fájl
   KÖNYVTÁRÁN (nem magán a fájlon, mert az `os.replace` inode-ot cserél, és a
   zár a régin maradna; nem is mellékfájlon, hogy ne maradjon szemét a HOME-ban);
2. a claude ezt a zárat nem ismeri, ezért írás előtt újraolvasunk: ha a fájl
   közben változott, elölről kezdjük (legfeljebb `tries`-szor), aztán `Busy`;
3. az írás tmp + rename, a régi jogosultsággal (új fájl: 0600).

Az újraolvasás és a rename közti mikroszekundumos ablak megmarad; azt csak egy
közös, a claude által is tisztelt zár zárná be.
"""
from __future__ import annotations
import fcntl
import json
import os
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path


class Busy(RuntimeError):
    """A fájl az összes próbálkozás alatt változott, vagy a zárat más tartja."""


class Invalid(ValueError):
    """A fájl nem érvényes JSON-objektum: nem írjuk felül, az ember dönt."""


def _raw(p: Path) -> bytes | None:
    try:
        return p.read_bytes()
    except FileNotFoundError:
        return None


def parse(raw: bytes | None) -> dict | None:
    """{} ha nincs fájl; None ha nem érvényes JSON-objektum."""
    if raw is None:
        return {}
    try:
        d = json.loads(raw.decode() or "{}")
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return d if isinstance(d, dict) else None


def load(p: Path) -> dict | None:
    try:
        return parse(_raw(p))
    except OSError:
        return None


def write(p: Path, doc: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    mode = (p.stat().st_mode & 0o777) if p.exists() else 0o600
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=f".{p.name}.")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
        os.chmod(tmp, mode)
        os.replace(tmp, p)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


@contextmanager
def dir_lock(d: Path, wait_s: float = 10.0, poll_s: float = 0.1):
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(d, os.O_RDONLY)
    try:
        deadline = time.monotonic() + wait_s
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise Busy(f"{d}: a zárat {wait_s:g} s után is más fleet-folyamat tartja")
                time.sleep(poll_s)
        yield
    finally:
        os.close(fd)   # a zár a leíróval együtt szabadul


def update(p: Path, mutate, *, tries: int = 3) -> list:
    """`mutate(doc)` helyben módosít és a változások listáját adja; üres lista = nincs írás."""
    with dir_lock(p.parent):
        for _ in range(tries):
            raw = _raw(p)
            doc = parse(raw)
            if doc is None:
                raise Invalid(f"{p} nem érvényes JSON")
            ch = mutate(doc)
            if not ch:
                return []
            if _raw(p) == raw:
                write(p, doc)
                return ch
    raise Busy(f"{p}: a fájlt közben más is írja ({tries} próbálkozás) — nem írom, futtasd újra")
