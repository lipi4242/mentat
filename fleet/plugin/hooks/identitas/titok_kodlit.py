"""Értelmezőnek adott kód (-c, -e, heredoc) a titok-kapu szemével (titok_kod.py-ból kiválasztva, 12-17).

    code(text, cwd, lel, bases)   környezet-kiírás, vagy titokra mutató szövegliterál (út, vagy
                                  kulcsfájl-név mint ".env"); a csak név szerint gyanús, nem létező
                                  út fájlt nem nyitó kódban figyelmeztetés (titok_figy), nem tiltás
"""
import os
import re

import titok_figy
from titok_minta import GLOB, name_hit, resolve, secret
from vedett_ut import STRINGS

#: Azonosító alakú literál (`owner_token`, `api_key`): mezőnév vagy változónév, nem fájlnév — csak akkor
#: tilt, ha ilyen nevű fájl tényleg ott van a cwd-ben (élő hiba, 2026-11-07: a heartbeat `owner_token` mezője).
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

ENVDUMP = re.compile(r"/proc/[^\s'\"]*/environ|\bprint\(\s*(dict\()?os\.environ\s*\)?\)|"
                     r"json\.dumps\(\s*(dict\()?os\.environ|JSON\.stringify\(\s*process\.env\s*\)|"
                     r"console\.log\(\s*process\.env\s*\)|os\.environ\.items\(\)")

#: A kód fájlt nyithat, másolhat, kicsomagolhat, letölthet vagy futtathat: ilyenkor egy most még
#: nem létező út is létrejöhet és olvasódhat. Szándékosan bő (a `thread` is illik): kétes esetben tilt.
IO = re.compile(r"open|read|load|extract|unpack|copy|move|rename|link|system|popen|subprocess|spawn|exec|eval|"
                r"shutil|retrieve|request|fetch|write|socket|fs\.|getattr|__|compile|expand|glob|walk|chdir|"
                r"input|path|file|stream|dir|cat|tail|head|send|mmap|codecs|io\.|import\s*\(|require", re.I)
#: Csak a SZÓ szerint gyanús név (…secret…, …token…) lehet figyelmeztetés; az erős név (.env, *.pem,
#: id_*, credentials) mindig tilt (Codex 12-17: `fileinput.input('data/.env')` egy chdir után).
NAME_ONLY = ("kulcsfájl-gyanús név",)


def _absent(lit, cwd, bases):
    """Az út egyik lehetséges mappából (a hook cwd-je és minden `cd`-cél) sem létezik."""
    for b in [cwd] + list(bases or ()):
        p = resolve(lit, b)
        if p is None or os.path.lexists(p):
            return False
    return True


def code(text, cwd, lel, bases=None):
    """Értelmezőnek adott kód: környezet-kiírás, vagy titokra mutató szövegliterál. Egy csak NÉV
    szerint gyanús, nem létező út, ha a kód fájlt sem nyit, csak figyelmeztet (12-17: egy osztályozó
    függvénynek átadott `fleet/secrets.json` szöveg, vagy egy naplósor szövege)."""
    m = ENVDUMP.search(text)
    if m:
        return "környezet kiírása (%s)" % m.group(0)
    for m in STRINGS.finditer(text):
        lit = next(g for g in m.groups() if g is not None)
        if "\n" in lit or not lit.strip():
            continue
        if "/" in lit or lit.startswith("~"):
            why = secret(lit, cwd, lel)
            if why in NAME_ONLY and not GLOB.search(lit) and not IO.search(text) and _absent(lit, cwd, bases):
                titok_figy.add("a kódban egy %s szerepel szövegként (%s); a fájl nem létezik, és a kód nem nyit "
                               "fájlt, ezért átengedve. Ha olvasni akarod, a kapu tiltani fogja." % (why, lit))
                continue
            if why:
                return "%s a kódban: %s" % (why, lit)
        elif name_hit(os.path.basename(lit)):
            # Azonosító (`owner_token`) vagy szóközös szabad szöveg („a Linear app-token kivezetése”):
            # mezőnév vagy mondat, nem fájlnév — csak akkor tilt, ha ilyen nevű fájl tényleg van.
            if (IDENT.match(lit) or any(c.isspace() for c in lit)) and \
                    not os.path.lexists(os.path.join(cwd or ".", lit)):
                continue
            return "kulcsfájl-név a kódban: %s" % lit
    return None
