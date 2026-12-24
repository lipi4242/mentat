"""Csak-olvasó mód (#315): ha a szerep nem oldható fel (hiányzó szerepfájl, rossz pin, ismeretlen
MENTAT_ROLE), az always-on ágens ne némuljon el teljesen, de semmit se változtathasson.

Átmegy: Read, Grep, Glob a repón belül, és a SendMessage (hogy szólni tudjon). Az olvasásra a
legszigorúbb tiltás él: minden felvett szerep Read-szabálya (a szerepfájlból, vagy ha az hiányzik,
a szállított sablonból), a titok-globok a repóban és minden forrásban, a .git/, és a forrásokat
söprő Grep/Glob tiltása; Grep csak olyan mappán, amelyben nincs tiltott fájl. Minden más tiltott,
a Bash is: egy csak-olvasó Bash-osztályozó nem elég biztos ahhoz, hogy a hibaágon engedjen.
Ha egy felvett szerepnek se fájlja, se sablonja nincs, az olvasási korlátja ismeretlen: akkor
nincs csak-olvasó mód, minden tiltott. A tiltás oka mindig megnevezi a helyreállítást.
"""
import fnmatch
import os
import pathlib
import re

from fajlszuro import SECRET_GLOBS
from szerep_pin import brain_root, manifest
from szerep_rules import GuardError, match, parse_deny
from szerep_tiltott import grep_denied, read_rules, role_swept

HERE = pathlib.Path(__file__).resolve().parent
RECOVERY = "python3 -I .mentat/bin/mentat_cli.py role-files"
READERS = {"Read": "file_path", "Grep": "path", "Glob": "path"}
STRICT = "-"  # nem a fejlesztő: a titok-globok minden forrásra
NAME = re.compile(r"^[a-z][a-z0-9-]*$")
WALK_MAX = 5000  # egy Grep ennyi bejegyzésnél nagyobb mappát nem söpör át (hook-időkorlát)


def note(why):
    return ("A szerep nem oldható fel (%s): csak-olvasó mód — a repón belüli Read/Grep/Glob és a "
            "SendMessage megy, minden más tiltott (a Bash is). Helyreállítás a gazdának, a repó "
            "gyökerében: %s (hiányzó szerepfájl), vagy újraindítás érvényes MENTAT_ROLE-lal." % (why, RECOVERY))


def deny_out(reason):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


def strict_rules(root):
    """A Read-tiltások uniója; GuardError, ha egy felvett szerep olvasási korlátja ismeretlen."""
    import szerep_onkep
    brain = brain_root(root)
    roles = manifest(root).get("roles")
    installed = (roles.get("installed") if isinstance(roles, dict) else None) or []
    rules = read_rules(root, brain, STRICT) + ["Read(**/.git/**)"]
    rules += ["Read(%s)" % g for g in SECRET_GLOBS] + ["Read(**/%s)" % g for g in SECRET_GLOBS]
    for n in installed:
        own = pathlib.Path(root) / brain / "szerepek" / ("%s.md" % n)
        tpls = [HERE / "szerepek" / ("%s.%s.md" % (n, lg)) for lg in ("hu", "en")]
        src = own if own.is_file() else next((p for p in tpls if p.is_file()), None)
        if not (isinstance(n, str) and NAME.fullmatch(n)) or src is None:
            raise GuardError("a(z) %s szerepnek se szerepfájlja (%s), se szállított sablonja nincs, "
                             "ezért az olvasási korlátja sem ismert" % (n, own.relative_to(root)))
        text = szerep_onkep.fill(src.read_text(encoding="utf-8"), "", "", brain)
        rules += [r for r in parse_deny(text) if r.startswith("Read(")]
    return rules


def _inside(root, raw, base):
    p = pathlib.Path(str(raw)).expanduser()
    real = os.path.realpath(p if p.is_absolute() else pathlib.Path(base) / p)
    top = os.path.realpath(root)
    return real == top or real.startswith(top.rstrip(os.sep) + os.sep)


def _climbs(tool, inp):
    """Egy Glob-minta vagy Grep `glob`-szűrő, amely kimutat a mappából (abszolút út, ~, .., meghajtó)."""
    pats = [inp.get("pattern")] if tool == "Glob" else [inp.get("glob")] if tool == "Grep" else []
    return any(isinstance(p, str) and (p.startswith(("/", "~", "\\")) or re.match(r"^[A-Za-z]:", p) is not None
                                       or ".." in re.split(r"[\\/]", p)) for p in pats)


def _swept_forbidden(root, target, rules):
    """Egy Grep a mappa minden fájlját olvassa: van-e benne tiltott fájl (vagy túl nagy a mappa)."""
    if os.path.isfile(target):
        return None
    seen = 0
    for d, dirs, files in os.walk(target):
        for name in dirs + files:
            seen += 1
            path = os.path.join(d, name)
            if seen > WALK_MAX or name == ".git" or any(fnmatch.fnmatchcase(name, g) for g in SECRET_GLOBS) \
                    or any(match(r, "Read", {"file_path": path}, root, fold=True) for r in rules):
                return os.path.relpath(path, root) if seen <= WALK_MAX else "több mint %d bejegyzés" % WALK_MAX
        dirs[:] = [x for x in dirs if x != ".git"]
    return None


def decide(data, root, err):
    """None (átmegy), vagy a tiltás; `err` a feloldási hiba."""
    tool, inp = data.get("tool_name", ""), data.get("tool_input") or {}
    cwd = data.get("cwd") or str(root)
    try:
        rules = strict_rules(root)
    except (GuardError, OSError, ValueError, KeyError, TypeError) as e:
        return deny_out("A szerep nem oldható fel (%s), és csak-olvasó mód sincs: %s. Minden eszköz "
                        "tiltott. Helyreállítás a gazdának, a repó gyökerében: %s" % (err, e, RECOVERY))
    if tool == "SendMessage":
        return None
    raw = inp.get(READERS.get(tool, "-")) or cwd
    if tool not in READERS or not _inside(root, raw, cwd) or _climbs(tool, inp):
        return deny_out(note(err))
    if any(match(r, tool, inp, root, fold=True, cwd=cwd) for r in rules):
        return deny_out(note(err) + " Ezt az utat a legszigorúbb olvasási szabály is tiltja.")
    brain = brain_root(root)
    swept = grep_denied(root, brain, STRICT, tool, inp, cwd) or role_swept(root, brain, rules, tool, inp, cwd, match)
    if not swept and tool == "Grep":
        p = pathlib.Path(str(raw)).expanduser()
        swept = _swept_forbidden(root, os.path.realpath(p if p.is_absolute() else pathlib.Path(cwd) / p), rules)
    if swept:
        return deny_out(note(err) + " A keresés tiltott helyet söpörne át (%s); célzottan olvass (Read)." % swept)
    return None
