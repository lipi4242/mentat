"""Engedélykérő ablak az ágens pane-jében: PIROS a doctorban és a flotta-jelentésben, okkal.

A felismerés a híd szabálya (bridge/lib/pane-guard.mjs, a Python-tükre tick_gate_inject.py: a
„Do you want to …?” kérdés ÉS az „1. Yes” sor együtt, a pane alján). Az ok kiolvasása a
bridge/lib/pane-dialog.mjs-é: a hook-sor („Hook … requires confirmation”), a [plugin:…] jelölő
és az első magyarázó mondat; keretes ablaknál csak a cím, a parancs törzse nem (titok is lehet).

Egy Claude Code-hook a skip-permissions mellett is kérhet jóváhagyást, a headless ágens addig
áll, a processz és a csatorna közben zöld. A tulajdonos Telegramon válaszolhat (/igen, /nem).
"""
from __future__ import annotations
import re

from fleet import pane
from fleet.tick_gate_inject import TAIL_LINES, _QUESTION, permission_dialog
from fleet.txn import run_cmd

_OPTION = re.compile(r"^(?:❯\s*)?(\d)\.\s+(.+)$")
_HOOK = re.compile(r"^Hook\b.*\brequires confirmation\b")
_PLUGIN = re.compile(r"\[plugin:[^\]\s]{1,80}\]")
_HEAD_MAX = 12
#: a Claude Code saját ablakának vonalai a 0. oszloptól (a parancs sorai behúzva állnak, nem hamisíthatják)
_TOP, _EDGE = re.compile(r"^[─━]{20,}\s*$"), re.compile(r"^╌{20,}\s*$")


def _strip(line: str) -> str:
    return re.sub(r"[\s│|╮╯─]+$", "", re.sub(r"^[\s│|╭╰─]+", "", line))


def _clip(s: str, n: int = 200) -> str:
    return s if len(s) <= n else s[:n - 1] + "…"


def _sentence(lines: list[str]) -> str:
    t = re.sub(r"\s+", " ", " ".join(lines)).strip()
    m = re.match(r"^.*?[.!?](?=\s|$)", t)
    return _clip(m.group(0) if m else t)


def _framed(raw: list[str], q: int) -> tuple[str, list[str]] | None:
    """(cím, az ok sorai), ha az ablaknak saját vonalai vannak; kilógó tetejű ablaknál a cím üres."""
    edges = [i for i in range(q) if _EDGE.match(raw[i])]
    if not edges:
        return None
    title = ""
    if len(edges) > 1:
        top = max((i for i in range(edges[-2]) if _TOP.match(raw[i])), default=-1)
        title = next((_strip(x) for x in raw[top + 1:edges[-2]] if x.strip()), "") if top >= 0 else ""
    return title, [_strip(x) for x in raw[edges[-1] + 1:q] if x.startswith(" │")]


def read(text: str | None) -> dict | None:
    """Pure: {source, why, question, options}, ha a pane alján engedélykérő ablak áll; különben None."""
    if not permission_dialog(text):
        return None
    lines = [_strip(x) for x in text.rstrip().split("\n")[-TAIL_LINES:]]
    q = max((i for i, x in enumerate(lines) if _QUESTION.search(x)), default=-1)
    if q < 0:
        return None
    options = []
    for x in lines[q + 1:]:
        m = _OPTION.match(x)
        if m:
            options.append(f"{m.group(1)}. {_clip(m.group(2).strip(), 80)}")
        elif options:
            break
    framed = _framed([x for x in text.rstrip().split("\n")[-TAIL_LINES:]], q)
    if framed is not None:
        title, reason = framed
        plugin = _PLUGIN.search(" ".join(reason))
        hook = next((x for x in reason if _HOOK.search(x)), "")
        why = _sentence([x for x in reason if x != hook and not _PLUGIN.fullmatch(x)])
        source = plugin.group(0) if plugin else _clip(hook or title or "a cím nem látszik", 120)
        return {"source": source, "why": why, "question": _clip(lines[q]), "options": options}
    s = q
    while s > 0 and lines[s - 1] and q - s < _HEAD_MAX:
        s -= 1
    head = lines[s:q]
    hi = next((i for i, x in enumerate(head) if _HOOK.search(x)), -1)
    plugin = _PLUGIN.search(" ".join(head))
    why = _sentence([x for x in head[hi + 1:] if not _PLUGIN.search(x)]) if hi >= 0 else ""
    source = (plugin.group(0) if plugin else "") or (_clip(head[hi]) if hi >= 0 else "") \
        or _clip(next((x for x in head if x), ""), 120)
    return {"source": source, "why": why, "question": _clip(lines[q]), "options": options}


def line(text: str | None) -> str | None:
    """Pure: a piros sor, vagy None."""
    d = read(text)
    if d is None:
        return None
    why = f" — {d['why']}" if d["why"] else ""
    return (f"engedélykérő ablak áll a pane-ben, az ágens nem dolgozik: {d['source']}{why} "
            f"({' · '.join(d['options'])}); a tulajdonos Telegramon válaszolhat: /igen vagy /nem")


def red_line(entry: dict, run=run_cmd) -> str | None:
    """A felügyelt ágens pane-jéből; nincs session / tmux / ablak = None (azt más jel méri)."""
    if not entry.get("session") or entry.get("supervision") == "none":
        return None
    return line(pane.capture(entry["session"], run))
