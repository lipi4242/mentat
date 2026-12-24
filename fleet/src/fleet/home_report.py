"""A közös jelentés olvasója: `~/.mentat/live/<harness>-<pid>.json`, programonként egy fájl.

Bármelyik harness ide jelenthet, ha a harness/report.js alakját követi. A fájl önmagában nem bizonyíték:
csak akkor számít, ha a folyamata ugyanaz, amelyik írta (pid és indulási idő).
"""
from __future__ import annotations
import calendar
import json
import math
from pathlib import Path
import re
import time

STATES = {"working", "needs_you", "idle", "stopped", "background"}
SLACK = 5  # a program a saját órájából számolja az indulását, a rendszer egész másodpercben adja
_FILE = re.compile(r"([a-z][a-z0-9-]{0,30})-(\d+)\.json")


def _began(start: str) -> float | None:
    try:
        return calendar.timegm(time.strptime(start, "%a %b %d %H:%M:%S %Y"))
    except ValueError:
        return None


def _number(v) -> float | None:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 and math.isfinite(v) else None


def reported(home: Path, alive: dict[int, str]) -> list[tuple]:
    """(id, harness, mappa, cím, állapot, mióta, kezdés, folyamat, modell) soronként."""
    rows = []
    for f in sorted((home / ".mentat/live").glob("*.json")):
        named = _FILE.fullmatch(f.name)
        began = _began(alive.get(int(named[2]), "")) if named else None
        if began is None:
            continue
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            started = _number(d["started"])
            if d["schema"] != 1 or started is None or abs(started - began) > SLACK:
                continue
            for s in d["sessions"]:
                if isinstance(s["id"], str) and isinstance(s["cwd"], str):
                    title, state, model = s.get("title"), s.get("state"), s.get("model")
                    rows.append((s["id"], named[1], s["cwd"], title if isinstance(title, str) else None,
                                 state if isinstance(state, str) and state in STATES else "unknown", _number(s.get("since")), started,
                                 int(named[2]), model[:80] if isinstance(model, str) else None))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return rows
