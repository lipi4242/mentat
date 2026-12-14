"""Az ágens agyfájljaiban leírt küldési recept — azt kell a titok-kapun átvinni, nem a csupasz hívást.

    recipes(entry, home) -> [(címke, parancs)]

Az essentials-próba eddig egy kitalált `node …/send.mjs --chat 1 -- x` hívást kérdezett meg a
kaputól. Az ágens viszont azt futtatja, ami az agyában áll: ha a recept előbb `. telegram.env`-vel
tölti be a tokent, a kapu épp ezt tiltja, és az ágens némán nem tud írni — a próba mégis zöld volt.

Agyfájl: a repó CLAUDE.md-je és AGENTS.md-je, és amit ezek `@út` sorral betöltenek (egy szint, a
repón belül). Recept: minden kódblokk, amelyben `send.mjs` szerepel; a megjegyzés-sorok nélkül, a
`<helyőrző>`-k helyén `1`-gyel, a `[… <helyőrző>]` opcionális részek nélkül. A kapu csak a
parancs szövegét elemzi: a próba semmit nem futtat, és üzenet sem megy ki.
"""
from __future__ import annotations
import re
from pathlib import Path

BRAIN = ("CLAUDE.md", "AGENTS.md")
FENCE = re.compile(r"^```[^\n]*\n(.*?)^```", re.M | re.S)
INCLUDE = re.compile(r"^@(\S+\.md)\s*$", re.M)
OPTIONAL = re.compile(r"\[[^\]\n]*<[^>\n]+>[^\]\n]*\]")
PLACEHOLDER = re.compile(r"<[^<>\s][^<>\n]*>")
MAX_BYTES = 400_000


def _read(p: Path) -> str:
    try:
        return p.read_text(errors="replace")[:MAX_BYTES]
    except OSError:
        return ""


def brain_files(wd: Path) -> list[Path]:
    out: list[Path] = []
    root = wd.resolve()
    for name in BRAIN:
        p = (wd / name).resolve()
        if p.is_file() and p not in out:
            out.append(p)
            for inc in INCLUDE.findall(_read(p)):
                q = (wd / inc).resolve()
                if q.is_file() and q.is_relative_to(root) and q not in out:
                    out.append(q)
    return out


def _clean(block: str) -> str:
    lines = [ln for ln in block.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    return PLACEHOLDER.sub("1", OPTIONAL.sub("", "\n".join(lines)))


def recipes(entry: dict, home: Path) -> list[tuple[str, str]]:
    from fleet import essentials_env as E
    wd = E.workdir(entry, home)
    out = []
    for p in brain_files(wd):
        for block in FENCE.findall(_read(p)):
            if "send.mjs" in block:
                cmd = _clean(block)
                if cmd and cmd not in [c for _, c in out]:
                    out.append((f"küldési recept ({p.name})", cmd))
    return out
