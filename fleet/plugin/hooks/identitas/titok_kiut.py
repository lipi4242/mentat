"""A rekurzív keresés tiltásának kiútja: a PONTOS parancs, ami a titkot kihagyja, és átmegy (12-17).

    grep_form(words, check) -> a kizárásokkal bővített parancs szövege, vagy None

A régi üzenet egyszerre csak EGY találatot nevezett meg (`--exclude=.env`); a javított parancs a
következőn akadt el, és az ágens kerülőutat keresett. Itt a kapu maga ismétli a vizsgálatot a
bővülő kizárás-listával, amíg át nem megy; amit csak a kizárás nem old meg (átirat, túl nagy
mappa, symlink), arra nincs javaslat. A `check(extra)` a hívó saját ellenőrzése (titok_olvas),
így a javaslat pontosan azt a szabályt teljesíti, amit a kapu a következő hívásnál néz.
"""
import os
import re
import shlex

GREPS = {"grep", "egrep", "fgrep", "zgrep"}
HIT = re.compile(r"\(mappa: ([^)]+)\)|a mappában \(([^)]+)\)")
MAX_ROUNDS = 25


def _q(w):
    """Shell-idézés; a `~/` kifejtése marad. Kifejtést (`$`, `` ` ``) a javaslat SOHA nem tartalmaz:
    az eredeti idézés nem ismert, és egy `"${X:?$TOKEN}"` kiírná a kulcsot (Codex 12-17)."""
    if w.startswith("~/") and shlex.quote(w[2:]) == w[2:]:
        return w
    return shlex.quote(w)


def grep_form(words, roots, check):
    """`words`: az eredeti grep-parancs szavai; `roots`: a keresett mappák (abszolút);
    `check(extra)`: ok-szöveg vagy None az `extra` kizárásokkal (titok_minta._skipped jelölés)."""
    if not words or os.path.basename(words[0]) not in GREPS or any(re.search(r"[$`]", w) for w in words):
        return None
    extra, flags = [], []
    for _ in range(MAX_ROUNDS):
        why = check(tuple(extra))
        if not why:
            return " ".join(_q(w) for w in [words[0]] + flags + list(words[1:]))
        m = HIT.search(why)
        x = m and (m.group(1) or m.group(2))
        if not x or "/" in x or re.search(r"[*?\[]", x) or x in extra or "=" + x in extra:
            return None
        if any(r and os.path.isdir(os.path.join(r, x)) and not os.path.islink(os.path.join(r, x)) for r in roots):
            extra.append(x)
            flags.append("--exclude-dir=" + x)
        else:
            extra.append("=" + x)
            flags.append("--exclude=" + x)
    return None
