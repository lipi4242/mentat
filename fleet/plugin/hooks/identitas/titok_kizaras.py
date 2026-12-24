"""A parancs saját kizárásai a titok-kapuban (titok_olvas.py és titok_minta.py-ból kiválasztva, 12-17):
amit a parancs kihagy, azt nem olvassa, ezért annak a találata nem tilt (11-07).

    _excludes(name, args)    grep --exclude(-dir) / find -not -name|-path, -prune → kizárás-jelölések
    _find_roots(args)        a find olvasott gyökerei
    _skipped(x, skip, dir)   egy (gyökérhez képest relatív) út kimarad-e
"""
import os
import re


def _skipped(x, skip, is_dir=False):
    """`x` (a keresés gyökeréhez képest relatív út) kimarad-e. `X`: X nevű mappa bárhol (alatta minden),
    `=X`: X nevű fájl bárhol, `./X`: pontosan ez a fájl, `./X/`: ami alatta van (titok_olvas._excludes)."""
    for k in skip or ():
        if k.startswith("./"):
            a = k[2:]
            if (x.startswith(a) if a.endswith("/") else (x == a and not is_dir)):
                return True
        elif k.startswith("="):
            if not is_dir and os.path.basename(x) == k[1:]:
                return True
        elif k in x.split(os.sep)[:-1] or (is_dir and os.path.basename(x) == k):
            return True
    return False


def _excludes(name, args):
    """A parancs saját kizárásai (csak sima név, glob nem): amit kihagy, azt nem olvassa, ezért annak
    a találata nem tilt (11-07). Jelölés a titok_minta._skipped szerint: `X` = X nevű mappa bárhol
    (grep --exclude-dir, find -name X -prune), `=X` = X nevű FÁJL bárhol (grep --exclude, find -not
    -name), `./X` = pontosan ez az út, `./X/` = ami alatta van (find -path)."""
    if name == "find":
        return _find_excludes(args)
    if name not in ("grep", "egrep", "fgrep", "zgrep", "rg"):
        return ()
    out = set()
    args = args[:args.index("--")] if "--" in args else args  # utána fájlnév, nem kizárás
    for i, a in enumerate(args):
        if a.startswith(("--exclude-dir=", "--exclude=")):
            out.add(("" if a.startswith("--exclude-dir=") else "=") + a.split("=", 1)[1].strip("/"))
        elif a in ("--exclude-dir", "--exclude") and i + 1 < len(args):
            out.add(("" if a == "--exclude-dir" else "=") + args[i + 1].strip("/"))
    return tuple(x for x in out if x.strip("=") and not re.search(r"[*?\[/]", x))


def _find_excludes(args):
    """find: a tagadott (`-not`/`!`, páratlanszor) `-name X` → `=X`, `-path ./X` → `./X`,
    `-path ./X/*` → `./X/`; a kifejezés elején álló `-path ./X -prune -o …` → `./X` + `./X/`,
    `-name X -prune -o …` → `X`. VAGY, zárójel és az első akció UTÁNI rész mellett nincs kizárás
    (`-not -path ./.env -o -exec cat {} +`, `-print -not -name X` X-et is olvassa/kiírja)."""
    expr = args[next((i for i, a in enumerate(args) if a[:1] in ("-", "!", "(")), len(args)):]
    root = _find_roots(args) == ["."]
    out = set()
    depth = any(a in ("-depth", "-d", "-delete") for a in args)  # -depth mellett a -prune hatástalan
    if not depth and expr[:1] in (["-path"], ["-wholename"], ["-name"]) and expr[2:4] in (["-prune", "-o"],
                                                                                          ["-prune", "-or"]):
        rest = expr[4:]
        if any(a.startswith(("-exec", "-ok", "-print", "-fprint", "-ls", "-fls")) for a in rest):
            out.update(_find_tok(expr[0], expr[1], root, prune=True))  # akció nélkül az implicit -print
        expr = rest                                                       # a prune-olt utat is kiírja
    if any(a in ("-o", "-or", ",", "(", ")", "\\(", "\\)") for a in expr):
        return tuple(out)
    act = next((i for i, a in enumerate(expr) if a.startswith(("-exec", "-ok", "-print", "-fprint", "-ls",
                                                               "-delete", "-fls"))), len(expr))
    expr = expr[:act]
    for i, a in enumerate(expr[:-1]):
        neg = 0
        while neg < i and expr[i - 1 - neg] in ("-not", "!"):
            neg += 1
        if a in ("-path", "-wholename", "-name") and neg % 2:
            out.update(_find_tok(a, expr[i + 1], root))
    return tuple(out)


def _find_tok(pred, raw, root, prune=False):
    if pred == "-name":
        return () if re.search(r"[*?\[/]", raw) or not raw else ((raw,) if prune else ("=" + raw,))
    if not (root and raw.startswith("./")):
        return ()  # a -path az egész útra illeszt: csak a `.` gyökér alatti `./X` értelmezhető
    below = raw.endswith("/*")
    if not below and (raw.endswith("/") or "//" in raw):
        return ()  # `-path ./X/` a ./X-re nem illik: ne vegyük kizárásnak
    v = re.sub(r"/\*$", "", raw[2:])
    if v != v.strip("/"):
        return ()
    if not v or re.search(r"[*?\[]", v):
        return ()
    if prune:  # `-path ./X/* -prune`: X maga kiíródik, csak ami alatta van, az nem
        return ("./" + v + "/",) if below else ("./" + v, "./" + v + "/")
    return ("./" + v + "/",) if below else ("./" + v,)


def _find_roots(args):
    """A find olvasott gyökerei: az első kifejezés-elem (-x, !, () előtti szavak; alapból `.`)."""
    roots = []
    for a in args:
        if a[:1] in ("-", "!", "("):
            break
        roots.append(a)
    return roots or ["."]
