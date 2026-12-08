"""Lejárt Claude-login az ágens pane-jében: a látható szöveg a második bizonyíték az auth-jelhez.

A transzkript-alapú jel (authsig) csak a session.id-hez kötött transzkript utolsó assistant-rekordját
látja. Ha az nincs, idegen, vagy a vizsgált szeletben nincs assistant-rekord, a telepítéskori
`claude auth status` bizonyíték mond „ok”-ot, közben a pane alján ez áll (2026-11-19, három ágens):

    ⎿  Login reached its time limit · Please run /login

A felismerés: a pane alsó TAIL_LINES sorában egy „Please run /login” sor, ami nem a felhasználó
idézete (`>`), és UTÁNA nincs újabb assistant-kimenet (`⏺`) — az a gyógyulás nyoma. Csak olvasunk
(tmux capture-pane), billentyűt soha nem küldünk; a kiírt ok csak az az egy sor, levágva.
"""
from __future__ import annotations
import re

from fleet import pane
from fleet.tick_gate_inject import TAIL_LINES
from fleet.txn import run_cmd

_LOGIN = re.compile(r"Please run /login\b")
_LEAD = re.compile(r"^[\s│|⎿⏺●*]+")
_MAX = 120


def read(text: str | None) -> str | None:
    """Pure: a login-sor (pl. „Login reached its time limit · Please run /login”), vagy None."""
    if not text:
        return None
    lines = [x.strip() for x in text.rstrip().split("\n")[-TAIL_LINES:]]
    hit = None
    for i, x in enumerate(lines):
        if x.startswith(">"):
            continue                      # a felhasználó (vagy a híd) idézi, nem a claude mondja
        if _LOGIN.search(x):
            hit = i
        elif hit is not None and x.startswith("⏺"):
            hit = None                    # újabb valódi kimenet a login-sor után: meggyógyult
    if hit is None:
        return None
    s = _LEAD.sub("", lines[hit])
    return s if len(s) <= _MAX else s[:_MAX - 1] + "…"


def login_line(entry: dict, run=run_cmd) -> str | None:
    """A felügyelt ágens pane-jéből; nincs session / tmux / felügyelet = None (azt más jel méri)."""
    if not entry.get("session") or entry.get("supervision") == "none":
        return None
    return read(pane.capture(entry["session"], run))
