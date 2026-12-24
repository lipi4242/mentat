"""A titok-kapu figyelmeztetései (12-17): ami gyanús, de biztosan nem nyit titkot, az nem tiltás.

    add(msg)   egy figyelmeztetés a mostani hívásra
    take()     az eddigiek, és törli őket (a hook minden hívás elején és végén ezt hívja)

A figyelmeztetés NEM engedély: a hook ilyenkor sem ad allow-t, csak `additionalContext`-et, így a
Claude Code saját engedélykérése ugyanúgy lefut. Külön csatorna, nem a tiltás-ok szövege: egy
figyelmeztetés soha nem válhat véletlenül tiltássá, és egy tiltás sem figyelmeztetéssé.
"""
_MSGS = []


def add(msg):
    if msg not in _MSGS:
        _MSGS.append(msg)


def take():
    out = list(_MSGS)
    del _MSGS[:]
    return out
