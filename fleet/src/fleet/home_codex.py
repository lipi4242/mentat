"""A Codex megnyitott ablakai a Home-nak: a futó folyamat által nyitva tartott napló fejléce és utolsó fordulója.

A naplóból csak a mappa, a kezdés és a forduló-jelek kellenek; üzenet szövege nem kerül ki innen. A segédfutások
(`codex exec`, app-server) nem megnyitott munkák, ezért kimaradnak.
"""
from __future__ import annotations
from datetime import datetime
import json
from pathlib import Path

from fleet.home_box import last_model

TAIL = 512 * 1024
_TURN = {"task_started": "working", "task_complete": "idle", "turn_aborted": "idle"}


def _time(v) -> float | None:
    try:
        return datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return None


def rollouts(listing: str) -> dict[Path, int]:
    """`lsof -Fn` kimenete → a nyitott naplók, és melyik folyamaté."""
    found, pid = {}, 0
    for ln in listing.splitlines():
        if ln[:1] == "p" and ln[1:].isdigit():
            pid = int(ln[1:])
        elif ln[:1] == "n" and "/sessions/" in ln and ln.endswith(".jsonl"):
            found[Path(ln[1:])] = pid
    return dict(sorted(found.items()))


def turn(path: Path) -> tuple[str, float | None]:
    """(állapot, mióta) a napló végéről. Hosszú fordulónál a jel kicsúszhat a végéről: az „unknown”."""
    with path.open("rb") as f:
        f.seek(max(0, path.stat().st_size - TAIL))
        lines = f.read().splitlines()
    for ln in reversed(lines):
        if not any(k.encode() in ln for k in _TURN):
            continue
        try:
            row = json.loads(ln)
            what = row["payload"]
            state = _TURN[what["type"]] if row["type"] == "event_msg" else None
        except (ValueError, KeyError, TypeError):
            continue
        if state:
            # a hibával zárt forduló (például elfogyott keret) nem pihenés: magától nem indul újra
            return ("stopped" if what.get("error") else state), _time(row.get("timestamp"))
    return "unknown", None


def titles(home: Path) -> dict[str, str]:
    out = {}
    try:
        for ln in (home / ".codex/session_index.jsonl").read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(ln)
                out[row["id"]] = row["thread_name"]
            except (ValueError, KeyError, TypeError):
                continue
    except (OSError, UnicodeDecodeError):
        pass
    return out


def codex(home: Path, listing: str) -> list[tuple]:
    """(id, mappa, cím, állapot, mióta, kezdés, folyamat, modell) soronként."""
    rows, names = [], None
    for path, pid in rollouts(listing).items():
        try:
            with path.open(encoding="utf-8") as f:
                meta = json.loads(f.readline())["payload"]
            if meta["originator"] != "codex-tui":
                continue
            sid, cwd = meta["id"], meta["cwd"]
            state, since = turn(path)
        except (OSError, ValueError, KeyError, TypeError):
            continue
        names = titles(home) if names is None else names
        title = names.get(sid)
        if isinstance(sid, str) and isinstance(cwd, str):
            rows.append((sid, cwd, title if isinstance(title, str) else None, state, since, _time(meta.get("timestamp")),
                         pid, last_model(path, TAIL)))
    return rows
