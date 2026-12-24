"""Mi fut most ezen a gépen: a megnyitott munkamenetek, harnesstől független alakban.

Forrásonként egy olvasó ad sorokat (`Session`), a felület csak a közös alakot ismeri. A Claude Code
(`<mappa>/sessions/<pid>.json`) és a Codex (home_codex.py) saját nyilvántartását a program írja, nem az
ágens, így nem felejtődik el, és nem fogyaszt keretet. A Pi és az OpenCode bővítménye jelent (home_report.py).
A teljes út és a folyamatszám helyben marad: a felületnek a home_model.py ad alakot.
"""
from __future__ import annotations
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import re
import subprocess

from fleet.home_box import alive as ticking, claude_model
from fleet.home_codex import codex
from fleet.home_report import reported

WINDOWS = os.name == "nt"
if WINDOWS:
    from fleet.home_windows import processes as _listed, same as ticking  # noqa: F811

#: a program szava → a miénk; ismeretlen szóból „unknown” lesz, sosem „dolgozik”
STATES = {"busy": "working", "waiting": "needs_you", "idle": "idle", "shell": "background"}
_NAME = re.compile(r"\d+\.json")  # a mappában kapcsolódási kulcsok is állnak: azokat meg sem nyitjuk
_GIT_DROP = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE")


@dataclass(frozen=True)
class Session:
    id: str
    harness: str
    cwd: str
    title: str | None
    state: str
    since: float | None     # mióta ebben az állapotban
    started: float | None
    pid: int | None = None
    model: str | None = None


def _run(*cmd: str, cwd: str | None = None) -> str | None:
    """A kimenet, vagy None, ha a program nem futott le; az nem ugyanaz, mint az üres válasz."""
    env = {**{k: v for k, v in os.environ.items() if k not in _GIT_DROP}, "LC_ALL": "C", "TZ": "UTC"}
    try:
        r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, encoding="utf-8", errors="replace", timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout


def processes() -> dict[int, str]:
    """pid → indulási idő UTC-ben, ahogy a Claude Code is írja. Üres, ha a folyamatlista nem olvasható."""
    if WINDOWS:
        return _listed()
    out = {}
    for ln in (_run("ps", "-Ao", "pid=,lstart=") or "").splitlines():
        pid, _, start = ln.strip().partition(" ")
        if pid.isdigit():
            out[int(pid)] = " ".join(start.split())
    return out


def _ms(v) -> float | None:
    return v / 1000 if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 and math.isfinite(v) else None


def state(word) -> str:
    return STATES.get(word, "unknown") if isinstance(word, str) else "unknown"


def opened() -> str | None:
    return _run("lsof", "-nP", "-c", "codex", "-Fn")


def claude(home: Path, alive: dict[int, str]) -> list[Session]:
    rows = []
    for root in [home / ".claude", *sorted(home.glob(".claude-*"))]:
        for f in sorted((root / "sessions").glob("*.json")):
            if not _NAME.fullmatch(f.name):
                continue
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                pid, cwd, sid, start = d["pid"], d["cwd"], d["sessionId"], " ".join(d["procStart"].split())
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                continue
            # az újra kiosztott pid nem a régi munkamenet: az indulási időnek is egyeznie kell
            # Macen a Claude Code a kiírt időt jegyzi fel, Linuxon és Windowson a rendszer számlálóját
            if not (isinstance(cwd, str) and isinstance(sid, str) and isinstance(pid, int) and (ticking(pid, start) if start.isdigit() else alive.get(pid) == start)):
                continue
            if str(d.get("entrypoint")).startswith("sdk"):  # egy program egyszeri hívása (`claude -p`), nem megnyitott munka
                continue
            # a magától adott „mappa-c8” név nem mond semmit; amit az ember vagy a téma adott, az igen
            name = d.get("name") if d.get("nameSource") in ("user", "auto") else None
            rows.append(Session(sid, "claude", cwd, name if isinstance(name, str) else None,
                                state(d.get("status")), _ms(d.get("statusUpdatedAt")), _ms(d.get("startedAt")), pid, claude_model(str(root), sid)))
    return rows


def local(home: Path, processes=processes, opened=opened) -> list[Session] | None:
    """Minden megnyitott munkamenet ezen a gépen; None, ha a folyamatlista nem olvasható."""
    alive = processes()
    if not alive:
        return None
    return (claude(home, alive) + [Session(i, "codex", *rest) for i, *rest in codex(home, opened() or "")]
            + [Session(*row) for row in reported(home, alive)])
