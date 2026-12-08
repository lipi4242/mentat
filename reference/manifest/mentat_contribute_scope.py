"""Which files of this machine a fix PR may carry: {local path: (public path, base text)}, each
anchored to the release, never to a guess. Everything else in the repo is never read.

brain_tools(): .mentat/bin/<dest> named by the install's release.json `files` (dest -> sha256);
the public path from the base tree's initialization.md curl step (mentat_verify.listing), the base
copy only with exactly that sha256. engine(): the vendored engine (mentat.json engine.path) and its
packs, only when the base engine has the VERSION stamp's version; a file the base lacks is the
USER's. checkout(): a server clone of the public repo, tracked files against the tag. changed()
-> the owned files that differ. No symlink, symlinked parent, hard link or listed ../ is followed.
"""
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.append(str(HERE))  # at the END: with `python3 -I` a planted module here cannot shadow the stdlib
import mentat_verify as verify  # noqa: E402

PACKS = ("anytime_calendar", "anytime_cases", "anytime_todo", "anytime_bekotes")
SKIP = {"__pycache__", ".pytest_cache"}
SYNC_WRITTEN = {"VERSION", "VENDORED.md", ".sync-source.json"}  # the sync writes them, not the release
ISOLATED_GIT = dict(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")


class ScopeError(Exception):
    pass


def _sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def _inside(path, root):
    """The real path stays under the real root: no symlinked parent, no ../ in a listed name."""
    real, top = os.path.realpath(path), os.path.realpath(root)
    return real.startswith(top + os.sep) and not os.path.islink(path)


def _text(path, local=False):
    p = pathlib.Path(path)
    if p.is_symlink() or not p.is_file() or (local and p.stat().st_nlink > 1):
        raise ScopeError("%s is not a regular file (a link is never followed)" % p.name)
    data = p.read_bytes()
    if b"\0" in data:
        raise ScopeError("%s is binary: a fix PR carries text only" % p.name)
    return data.decode("utf-8")


def _json(path):
    try:
        return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def brain_tools(repo, tools, base):
    files = _json(pathlib.Path(tools) / "release.json").get("files") or {}
    srcs = {}
    for doc in verify.DOCS:
        if (base / doc).is_file():
            srcs.update(verify.listing((base / doc).read_text(encoding="utf-8")))
    out = {}
    for dest, want in files.items():
        src, local = srcs.get(dest), repo / ".mentat/bin" / dest
        if not src or not (base / src).is_file() or _sha(base / src) != want:
            continue  # the base is not this release's copy of the file: never a diff against a guess
        if local.exists() and _inside(local, repo / ".mentat/bin"):
            out[str(local)] = (src, _text(base / src))
    return out


def _version_of(init):
    m = re.search(r'__version__ = "([^"]+)"', init.read_text(encoding="utf-8")) if init.is_file() else None
    return m.group(1) if m else None


def engine(repo, base):
    path = ((_json(repo / "mentat.json").get("components") or {}).get("engine") or {}).get("path") or "anytime_engine"
    core = repo / path
    if not _inside(core / "VERSION", repo):
        return {}
    stamp = (core / "VERSION").read_text(encoding="utf-8") if (core / "VERSION").is_file() else ""
    have = re.search(r"(?m)^version=(\S+)", stamp)
    if not have or have.group(1) != _version_of(base / "engine/src/anytime_engine/__init__.py"):
        return {}
    out = {}
    for local_pkg, pkg in [(core, "anytime_engine")] + [(repo / p, p) for p in PACKS]:
        src_pkg = base / "engine/src" / pkg
        if not local_pkg.is_dir() or local_pkg.is_symlink() or not src_pkg.is_dir():
            continue
        for p in sorted(local_pkg.rglob("*")):
            rel = p.relative_to(local_pkg)
            if p.is_dir() or SKIP.intersection(rel.parts) or p.suffix == ".pyc" or p.name in SYNC_WRITTEN \
                    or not _inside(p, local_pkg):
                continue
            src = src_pkg / rel
            out[str(p)] = ("engine/src/%s/%s" % (pkg, rel.as_posix()), _text(src) if src.is_file() else None)
    return out


def _git(checkout, *args):
    r = subprocess.run(["git", "-C", str(checkout), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
                       env=dict(os.environ, **ISOLATED_GIT))
    if r.returncode != 0:
        raise ScopeError("git %s failed in the checkout" % args[0])
    return r.stdout


def checkout(path, tag):
    path = pathlib.Path(path).resolve()
    names = [n for n in _git(path, "diff", "--no-ext-diff", "--no-textconv", "--name-only", "-z", tag, "--").split("\0") if n]
    tracked = set(n for n in _git(path, "ls-tree", "-r", "--name-only", "-z", tag).split("\0") if n)
    out = {}
    for n in names:
        out[str(path / n)] = (n, _git(path, "show", "--no-textconv", "%s:%s" % (tag, n)) if n in tracked else None)
    return out


def changed(entries, picked=None):
    """[(local, public, base text, new text)]. A picked file must be an owned one that the release has,
    else ScopeError; unpicked, a file the release does not have is left out (it is never sent)."""
    real = {os.path.realpath(k): k for k in entries}
    keys = list(entries)
    if picked:
        keys = []
        for f in picked:
            if pathlib.Path(f).is_symlink() or os.path.realpath(f) not in real:
                raise ScopeError("%s is not a file Mentat ships here: a fix PR carries Mentat's own files only"
                                 % pathlib.Path(f).name)
            keys.append(real[os.path.realpath(f)])
    out = []
    for k in keys:
        public, base_text = entries[k]
        if base_text is None and not picked:
            continue
        if base_text is None:
            raise ScopeError("%s is not in the release: a new file is the USER's, never part of a fix PR"
                             % pathlib.Path(k).name)
        new = _text(k, local=True)
        if new != base_text:
            out.append((k, public, base_text, new))
    return out
