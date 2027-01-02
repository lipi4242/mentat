"""A Grep/Glob eszköz és az `rg -g` keresése a titok-kapuban: hol keres, és a fájlszűrője mit enged be.

    grep(inp, cwd, lel) · glob(inp, cwd, lel)   az eszközök hívása -> ok-szöveg | None
    filtered(szuro, mappa, lel)                 a szűrő beenged-e kulcsfájlt a mappa alatt
    rg(name, args, cwds, lel), no_globs(…)      a parancssori `rg`, ha a szűrője/kapcsolója kulcsfájlt is olvas

A ripgrepben a fájlszűrő erősebb a .gitignore-nál és a rejtett fájlok kihagyásánál: a `*.env` vagy a
`.env*` szűrő a repó .env-jét is beolvassa, ezért a szűrőt a mappa valódi kulcsfájljaira illesztjük.
"""
import fnmatch
import os
import re

import titok_minta as M

CODE = re.compile(r"\*\.(%s)" % "|".join(x[1:] for x in sorted(M.CODE_EXT - {".txt", ".lock"})))
SAMPLES = (".env", ".env.local", "x.env", "x.pem", "x.key", "id_rsa", "credentials.json")
OPENS = "a keresés kulcsfájlt is beolvasna (szűkebb mappával vagy szűrővel, pl. `*.py`, mehet)"
SKIP_DIRS = (".git", "node_modules", "__pycache__", ".venv")


def _braces(g):
    """`*.{env,pem}` -> `*.env`, `*.pem` (egymásba ágyazva is, legfeljebb 64 alak)."""
    done, todo = [], [g]
    while todo and len(done) + len(todo) <= 64:
        x = todo.pop()
        m = re.search(r"\{([^{}]*)\}", x)
        (todo if m else done).extend([x[:m.start()] + v + x[m.end():] for v in m.group(1).split(",")] if m else [x])
    return done + todo


def _split(flt):
    """A szűrő egyes mintái: szóköz vagy kapcsos zárójelen kívüli vessző választja el őket."""
    out, depth = [""], 0
    for c in flt:
        depth += (c == "{") - (c == "}" and depth > 0)
        if c.isspace() or c == "," and not depth:
            out.append("")
        else:
            out[-1] += c
    return [x for x in out if x]


def _fits(rel, g):
    """Illik-e a (mappához képesti) út a szűrőre; `/` nélkül a fájlnévre szól, mint a ripgrepben."""
    g = g.lstrip("/")
    return fnmatch.fnmatch(rel, g.replace("**/", "*")) if "/" in g else fnmatch.fnmatch(os.path.basename(rel), g)


def filtered(flt, root, lel):
    globs = [x for w in _split(flt) if w[0] != "!" for x in _braces(w)]
    for g in globs:
        base = os.path.basename(g)
        if base and not M.GLOB.search(base) and M.name_hit(base):
            return "kulcsfájl-név a szűrőben: %s" % base
    globs = [g for g in globs if not CODE.fullmatch(os.path.basename(g))]  # `*.py`: kulcsfájl nem lehet
    return _keys_under(root, lel, lambda rel: any(_fits(rel, g) for g in globs)) if globs else None


def _keys_under(root, lel, read):
    """Az első kulcsfájl a mappa alatt, amit a keresés olvasna (`read(rel)`)."""
    n = 0
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        n += len(files) + len(dirs)
        if n > M.WALK_BUDGET:  # túl nagy fa: a szokásos kulcsfájl-nevekkel dönt
            hit = next((s for s in SAMPLES if read(s)), None)
            return "%s: %s" % (OPENS, hit) if hit else None
        for f in files:
            p = os.path.join(d, f)
            if (M.STRONG.match(f) and M.name_hit(f) or p in lel.paths) and read(os.path.relpath(p, root)) \
                    and not lel.free(os.path.realpath(p)):
                return "%s: %s" % (OPENS, f)
    return None


def _rg_globs(args):  # -> (a -g/--glob/--iglob mintái, a többi argumentum)
    globs, rest, value = [], [], False
    for i, a in enumerate(args):
        m = re.match(r"(--i?glob=|-g)(.+)", a, re.S)
        if "--" in args[:i]:
            rest.append(a)
        elif value or m:
            globs.append(a if value else m.group(2))
            value = False
        elif a in ("-g", "--glob", "--iglob"):
            value = True
        else:
            rest.append(a)
    return globs, rest


def no_globs(name, args):
    """A szűrő minta, nem olvasott út (`rg -g '!*.env' X`): az út-vizsgálat nélküle megy, az `rg` nézi."""
    return _rg_globs(args)[1] if name == "rg" else args


def rg(name, args, cwds, lel):
    """`rg -g '*.env' X` és `rg -uu X` út nélkül is a munkamappát olvassa, a .env-vel együtt."""
    if name != "rg":
        return None
    globs, args = _rg_globs(args)
    opts = args[:(args + ["--"]).index("--")]
    wide, skip = [g for g in globs if g[:1] != "!"], [x for g in globs if g[:1] == "!" for x in _braces(g[1:])]
    every = sum(a.count("u") for a in opts if re.fullmatch(r"-[a-zA-Z.]+", a)) + opts.count("--unrestricted") \
        + 2 * ("--no-ignore" in opts) > 1   # csak ez olvas .gitignore-olt fájlt is, a --hidden magában nem
    paths = [os.path.join(c, a) for c in cwds if c for a in args if os.path.lexists(os.path.join(c, a))]
    for r in [x for x in paths if os.path.isdir(x)] if paths else cwds:
        why = next(filter(None, (filtered(g, r, lel) for g in wide)), None) or \
            (_keys_under(r, lel, lambda rel: not any(_fits(rel, g) for g in skip)) if every and not wide else None)
        if why:
            return why
    return None


def grep(inp, cwd, lel):
    p = str(inp.get("path") or cwd or os.getcwd())
    r = M.resolve(p, cwd)
    if r is None:
        return None
    why = filtered(str(inp.get("glob") or ""), r, lel)
    if why:
        return why
    if os.path.isfile(r) or not os.path.exists(r):
        why = M.secret(p, cwd, lel)
        return "%s: %s" % (why, os.path.basename(p)) if why else None
    home = M.home()
    if r == home or home.startswith(r.rstrip(os.sep) + os.sep):
        return "a teljes HOME-ban keresne (benne a kulcsok és az átiratok)"
    if M.own_memory(r, cwd):  # a saját projekt auto-memóriája (11-08); a symlinkjeit a _tree nézi
        return M._tree(r, lel, (), cwd)
    if M.in_transcripts(r, cwd) or M.holds_transcripts(r):
        return "átiratokat tartalmazó mappa"
    if any(r == x or x.startswith(r.rstrip(os.sep) + os.sep) for x in
           (os.path.join(home, d) for d in (".config", ".ssh", ".mentat"))):
        return "titok-mappa: %s" % r
    if os.path.dirname(r) == os.path.join(home, ".config"):  # egy program saját mappája: ugyanaz a
        return M._tree(r, lel, (), cwd)                      # vizsgálat, mint a `grep -r`-nél
    if M.secret_root(r) or M.lel_under_root(lel, r):
        return "titok-mappa: %s" % r
    return None


def glob(inp, cwd, lel):
    pat = str(inp.get("pattern") or "")
    base = os.path.basename(pat)
    if base and not M.GLOB.search(base) and M.name_hit(base):
        return "kulcsfájl-név a mintában: %s" % base
    full = os.path.join(str(inp.get("path") or cwd or ""), pat)
    return "leltárban (glob)" if M.glob_hit(lel.paths, M.resolve(full, cwd) or "") else None
