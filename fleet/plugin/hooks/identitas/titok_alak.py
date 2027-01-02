"""Argumentumalakok, amikből a shell vagy a program másik utat olvas, mint ami a szóban áll (titok_olvas.py).

    read(name, args, hit, run)   ok-szöveg | None: `.env{,}`, `curl -F f=@út` / `-T út` / `-d @út`, `git show HEAD:út`,
                                 `git config -f út`, `date -f`, `file -f`, `wc --files0-from`; a `trap` és a helyi
                                 `ssh` parancsa. hit(út) a kapu döntése egy útról, run(parancs) egy parancsról
    one(d)                       a `cd` célja: egyetlen találatú minta a mappája, több találat None
    joined(text)                 a sor végi `\\` utáni sortörés nélkül, ahogy a shell is egybeolvassa
"""
import glob
import os
import re

from titok_szuro import _braces, no_globs

CURL_FILE = {"-T": "", "--upload-file": "", "-K": "", "--config": "", "-F": "@<", "--form": "@<", "-d": "@", "--data": "@",
             "--data-ascii": "@", "--data-binary": "@", "--data-urlencode": "@", "--json": "@", "-b": "", "--cookie": "",
             "-H": "@", "--header": "@", "-E": "", "--cert": "", "--key": ""}
LIST_FILE = {"date": ("-f", "--file"), "file": ("-f", "--files-from"), "wc": ("--files0-from",)}
GIT_BLOB = {"show", "cat-file", "diff", "archive", "grep", "blame", "log"}
LOCAL = {"localhost", "127.0.0.1", "::1"}
SSH_VALUE = set("bcDEeFIiJLlmOopQRSWw")


def _values(args, flags):
    """A kapcsoló értéke külön szóban, `=`-lel vagy egybeírva (`-T.env`)."""
    for i, a in enumerate(args):
        for f in flags:
            if a == f and i + 1 < len(args):
                yield f, args[i + 1]
            elif a.startswith(f + "=") or len(f) == 2 and f != "--" and a.startswith(f) and len(a) > 2:
                yield f, a[len(f):].lstrip("=")


def _apart(args):
    """A curl összevont rövid kapcsolói közül az, amelyiknek értéke van: `-sF x` -> `-F`, `x`."""
    for a in args:
        m = re.match(r"^-([a-zA-Z#]{2,})", a)
        k = next((i for i, c in enumerate(m.group(1)) if c in "AbcCdDeEFHKmoPQrtTuUwxXyYz"), None) if m else None
        yield from (["-" + a[1 + k:]] if k is not None else [a])


def _curl(args):
    args = list(_apart(args))
    for flag, v in _values(args, CURL_FILE):
        marks = CURL_FILE[flag]
        if not marks:
            if flag not in ("-b", "--cookie") or "=" not in v:   # `-b név=érték` nem fájl
                yield v
            continue
        m = re.search(r"(?:^|=)[%s]([^;,]+)" % marks, v) or flag == "--data-urlencode" and re.search(r"^\w*@(.+)", v)
        if m:
            yield m.group(1)


def _git(args):
    while args[:1] and args[0].startswith("-"):
        args = args[2:] if args[0] in ("-C", "-c") else args[1:]
    if args[:1] == ["config"]:
        yield from (v for _, v in _values(args, ("-f", "--file")))
    elif args[:1] and args[0] in GIT_BLOB:
        for a in args[1:]:
            m = re.match(r"^(?!-)[^:\s]*:(?:\./)?([^:]+)$", a)
            if m:
                yield m.group(1)


def _ssh(args):
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if len(args[i]) == 2 and args[i][1] in SSH_VALUE else 1
    host = args[i].rsplit("@", 1)[-1] if i < len(args) else ""
    return " ".join(args[i + 1:]) if host in LOCAL else ""


def read(name, args, hit, run):
    paths = []
    if name == "curl":
        paths = _curl(args)
    elif name == "git":
        paths = _git(args)
    elif name in LIST_FILE:
        paths = (v for _, v in _values(args, LIST_FILE[name]))
    elif name == "trap" and args:
        return run(next((a for a in args if a != "--"), ""))
    elif name == "ssh":
        return run(_ssh(args))
    elif name not in ("echo", "printf", "ls", "touch", "mkdir", "chmod"):
        paths = (x for a in no_globs(name, args) if re.search(r"^(?!!|--exclude|--include)[^\"\s]*\{[^{}\"\s]*,[^{}\"\s]*\}[^\"\s]*$", a)
                 for x in _braces(a))
    for p in paths:
        why = hit(p)
        if why:
            return "%s: %s" % (why, os.path.basename(p))
    return None


def one(d):
    if d is None or not re.search(r"[*?\[]", d) or os.path.isdir(d):
        return d
    hits = [x for x in glob.glob(d)[:50] if os.path.isdir(x)]
    return os.path.realpath(hits[0]) if len(hits) == 1 else None


def joined(text):
    return re.sub(r"(?<!\\)((?:\\\\)*)\\ ; ", r"\1", text)
