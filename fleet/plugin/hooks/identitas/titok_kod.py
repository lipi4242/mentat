"""A titok-kapu kód- és környezet-szabályai (titok_olvas.py használja).

    code(text, cwd, lel)   értelmezőnek adott kód (-c, -e, heredoc): környezet-kiírás, vagy titokra
                           mutató szövegliterál (út, vagy kulcsfájl-név mint ".env")
    envdump(name, args)    a parancs kiírja-e a környezetet: bare env, printenv, set, export -p,
                           ps e/eww, systemctl … show-environment; vagy egy program a tokenjét (gh auth token)
    search_args(name, args)  grep/rg/ag-nál a keresett MINTA nem út: kiveszi, a -f/--file fájlját meghagyja
"""
import re

from titok_kodlit import code  # noqa: F401  (a titok_olvas innen importálja; 12-17-ig itt élt)

PROC = re.compile(r"/proc/[^\s'\"]*/environ")


def envdump(name, args):
    if name == "env":
        rest, skip = [], False
        for a in args:
            if skip:
                skip = False
            elif a in ("-u", "--unset", "-C", "--chdir", "-S"):
                skip = True
            elif not (a.startswith("-") or re.match(r"^\w+=", a)):
                rest.append(a)
        return None if rest else "környezet kiírása (env)"
    if name == "printenv" or (name == "set" and not args) or (name in ("export", "declare", "typeset") and
                                                            (all(re.fullmatch(r"-[pxg]+", a) for a in args) or
                                                             any(re.fullmatch(r"-\w*p\w*", a) for a in args))):
        return "környezet kiírása (%s)" % name
    if name == "ps" and _ps_env(args):
        return "környezet kiírása (ps e / ps -E)"
    if name in ("systemctl", "launchctl", "tmux") and any("environment" in a.lower() for a in args) or \
            name == "launchctl" and args[:1] in (["getenv"], ["export"]):
        return "környezet kiírása (%s)" % name
    if name == "systemctl" and "show" in args and not any(re.match(r"-p|--property", a) for a in args):
        return "környezet kiírása (systemctl show; `-p ActiveState` mehet)"
    if name == "docker" and "inspect" in args and not any(re.match(r"-f|--format", a) for a in args) or \
            name == "docker" and "inspect" in args and ".Env" in " ".join(args):
        return "környezet kiírása (docker inspect; `--format '{{.State.Status}}'` mehet)"
    return "a token kiírása (%s %s)" % (name, args[0]) if _prints_token(name, args) else None


def _prints_token(name, args):
    words = [a for a in args if not a.startswith("-")]
    return (name == "gh" and words[:2] in (["auth", "token"], ["auth", "git-credential"]) or
            name == "gh" and words[:2] == ["auth", "status"] and bool({"-t", "--show-token"} & set(args)) or
            name == "git" and words[:2] == ["credential", "fill"] or
            name == "security" and words[:1] in (["find-generic-password"], ["find-internet-password"], ["dump-keychain"]) and
            any(re.fullmatch(r"-[gw]+|-d", a) for a in args))


#: `T=$(gh auth token)`: változóba kerül, nem a kimenetre (a változó kiírását a titok_valtozo nézi).
CAPTURED = re.compile(r"(?<![\w-])(\w+=)(\"?)\$\(\s*gh auth token\s*\)\2")


#: ps: a kapcsoló UTÁNI szó érték (formátum, pid-, user-lista), nem BSD-csoport. 11-09: a
#: `ps -eo pid,etimes,args` a `pid,etimes,args` „e"-je miatt `ps e`-nek látszott.
PS_DASH_VALUE = set("oOpqtuUgGCsk")
PS_BSD_VALUE = set("oOpUtk")
PS_LONG_VALUE = {"--format", "--sort", "--pid", "--ppid", "--quick-pid", "--sid", "--user", "--User", "--group",
                 "--Group", "--tty", "--cols", "--columns", "--rows", "--lines", "--width"}


def _ps_env(args):
    """Kiírja-e a ps a környezetet: BSD `e` (`ps e`, `ps auxe`, `ps eww`), macOS `-E`, vagy env-mező a
    formátumban. A `-e` (minden processz) és az értékek (`-o pid,etimes`) szabadok."""
    value = False
    for a in args:
        if value:
            value = False
            if "env" in a.lower():
                return True
        elif a.startswith("--"):
            if "env" in a.lower():
                return True
            value = a in PS_LONG_VALUE
        elif a.startswith("-"):
            for i, c in enumerate(a[1:]):
                if c == "E":
                    return True
                if c in PS_DASH_VALUE:
                    rest = a[i + 2:]
                    if "env" in rest.lower():
                        return True
                    value = not rest
                    break
        elif "e" in a:  # BSD-csoport: az `e` bárhol benne (`axoe` is) tilt
            return True
        else:
            k = next((i for i, c in enumerate(a) if c in PS_BSD_VALUE), None)
            value = k is not None and not a[k + 1:]
    return False


SEARCHERS = {"grep", "egrep", "fgrep", "zgrep", "rg", "ag"}
VALUE_OPTS = {"-m", "-A", "-B", "-C", "-d", "-D", "-g", "-t", "-T", "-j", "-M", "--max-count", "--context",
              "--after-context", "--before-context", "--glob", "--iglob", "--type", "--type-not", "--max-depth",
              "--exclude", "--exclude-dir", "--include", "--exclude-from"}


def search_args(name, args):
    """A keresőparancs argumentumai a minta nélkül: a minta szöveg, nem fájl (a `"lease_token": *"…"`
    a mezőnevet keresi, kulcsfájlt nem nyit; Kata, 2026-10-31). A -f/--file fájlja olvasás, az marad."""
    if name not in SEARCHERS:
        return args
    out, pos, explicit, skip, value, dashdash = [], [], False, False, False, False
    for a in args:
        if skip:
            skip = False
        elif value:
            value = False
            out.append(a)
        elif not dashdash and a == "--":
            dashdash = True
        elif not dashdash and a.startswith("-") and a != "-":
            short = not a.startswith("--")
            if a in ("-e", "--regexp"):
                explicit = skip = True
                continue
            if a.startswith("--regexp=") or (short and a.startswith("-e")):
                explicit = True
                continue
            if a in ("-f", "--file") or a.startswith("--file=") or (short and a.startswith("-f")):
                explicit = True
            value = a in VALUE_OPTS
            out.append(a)
        else:
            pos.append(a)
    pos = pos if explicit else pos[1:]
    return out + (["--"] if dashdash and pos else []) + pos  # a `--` utáni szó fájl, nem kapcsoló
