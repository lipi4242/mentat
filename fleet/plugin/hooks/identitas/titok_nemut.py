"""Mi NEM olvasott út egy parancs szavai közt (titok_olvas.py használja, 12-27).

    program_args(name, args)  sed-nél és awk-nál az első szó program, nem fájl: kiveszi, ha fájlt nem nyithat
    env_cmd(args)             az `env -u X A=1 parancs …` parancsa, az env kapcsolói nélkül
    gh_file(args)             a gh melyik szava lehet helyi fájl; az alparancs és az API-út nem az
    bare_runtime(path, cwd)   az út egésze futásidejű érték (`$F`)
    env_test(toks, k)         `env | grep -q …`: a környezetből csak igen/nem vagy darabszám jön ki

Mind valódi ágens-lépéseken mért téves tiltásból lett. Kétes alaknál a szó út marad: a kapu nézi.
"""
import os
import re

from titok_minta import _static, _stores

#: Egyetlen sed-parancs: helyettesítés, vagy p/d/q/= opcionális címekkel. A `w`, `r`, `e`, a `;` és a blokk
#: kimarad: azok fájlt nyithatnak vagy parancsot futtathatnak.
_CIM = r"(?:\d+|\$|/(?:\\.|[^/\\\n])*/)"
SED = re.compile(r"(?:%s(?:,%s)?)?!?(?:[pdq=]|s([/|#,:@!%%])(?:\\.|(?!\1)[^\\\n])*\1(?:\\.|(?!\1)[^\\\n])*\1[gpIi0-9]*)"
                 % (_CIM, _CIM))
#: Az awk-program fájlt a getline-nal, parancsot a system-mel és a `|`-pal nyit; ARGV-vel átírhatja a fájllistát.
AWK_IO = re.compile(r"getline|system|\||ARG[VC]|@")


def _script_args(args, value, elsewhere):
    """Az első nem kapcsoló szó indexe, vagy None, ha a program máshol van (-f, -e)."""
    skip = False
    for i, a in enumerate(args):
        if skip:
            skip = False
        elif re.match(elsewhere, a):
            return None
        elif a in value:
            skip = True
        elif a and not a.startswith("-"):
            return i
    return None


def program_args(name, args):
    if name in ("sed", "gsed"):
        # a `-e szkript` külön szóban áll: az első nem kapcsoló szó így is szkript
        i = _script_args(args, (), r"--(file|expression)|-[nErsuz]*(f|e.)")
        ok = i is not None and SED.fullmatch(args[i])
    elif name in ("awk", "gawk", "mawk"):
        i = _script_args(args, ("-F", "-v", "--field-separator", "--assign"), r"--(file|exec|include|load|source)|-[fEeil]")
        ok = i is not None and not AWK_IO.search(args[i])
    else:
        return args
    return args[:i] + args[i + 1:] if ok else args


def env_cmd(args):
    i = 0
    while i < len(args):
        if args[i] in ("-u", "--unset"):
            i += 2
        elif args[i] in ("-i", "-", "--ignore-environment", "-0", "--") or re.match(r"--unset=|-u.|\w+=", args[i]):
            i += 1
        else:
            break
    return args[i:]


def gh_file(args):
    """Fájlt a gh csak kapcsolóból (`--input x`, `-F body=@x`, `--body-file x`) olvas, vagy ha feltölt."""
    if args[:1] not in (["api"], ["pr"], ["issue"], ["run"], ["repo"], ["label"], ["auth"], ["search"], ["workflow"]):
        return args
    return [a for i, a in enumerate(args) if "@" in a or a.startswith(("--input=", "--body-file=")) or
            i and args[i - 1] in ("--input", "--body-file", "-F", "--template", "-T")]


BARE = re.compile(r"\$\w+|\$\{\w+\}|\$\([^()]*\)|`[^`]*`")  # puszta `$F`, `${F}`, `$(…)`


def in_store(d):
    return any(d == x or d.startswith(x + os.sep) for x in _stores())


def bare_runtime(path, cwd):
    """Az út egésze futásidejű érték (`$F`, `$(…)/x`), statikus előtag nélkül."""
    return _static(path, cwd).replace("${HOME}", "~").replace("$HOME", "~")[:1] in ("$", "`")


QUIET = re.compile(r"-[EFiwxv]*[qc][EFiwxvqc]*|--quiet|--silent|--count")


def env_test(toks, k):
    """`toks[k]` a cső az `env | grep -q '^X='`-ben: a teljes kiírást egy grep nyeli el, ami csak igen/nem-et
    vagy darabszámot ad. Csak a csupasz alak (átirányítás, kapcsoló nélkül), és a csendes kapcsoló az első:
    a `grep -e -q` mintát keres és kiír. A nevek listája nem ilyen: a többsoros érték sorai a `cut`-on átjönnek."""
    if toks[k:k + 1] != ["|"] or toks[k - 1:k] not in (["env"], ["printenv"]):
        return False
    alone = k == 1 or re.fullmatch(r"[;&|()]+", toks[k - 2])
    return bool(alone and toks[k + 1:k + 2] == ["grep"] and QUIET.fullmatch((toks[k + 2:k + 3] or [""])[0]))
