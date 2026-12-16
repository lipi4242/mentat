"""A todo box-konvenció egyetlen olvasója a flottában: ~/.config/todo/{env, handles, <handle>.token}.

Ugyanazok a szabályok, mint a motorban (anytime_todo/settings.py `_box`, `_read_token_file`) és a
hídban (bridge/lib/todo-config.mjs): az XDG_CONFIG_HOME/todo előnyt élvez, ha létezik; a `env` és a
`handles` sora `kulcs=érték` (elöl `export ` és idézőjel megengedett); a token 0600, egyetlen sor.
A token ÉRTÉKE sosem kerül üzenetbe, csak az útja.
"""
from __future__ import annotations
import os
import stat
from pathlib import Path


class TokenProblem(Exception):
    """A beállított token használhatatlan (hiányzik, másnak is olvasható, nem egy sor): a szöveg a teendőt is mondja."""


def cfg_dir(home: Path, environ=None) -> Path:
    env = os.environ if environ is None else environ
    xdg = env.get("XDG_CONFIG_HOME")
    d = Path(xdg) / "todo" if xdg else home / ".config" / "todo"
    return d if d.is_dir() else home / ".config" / "todo"


def value(path: Path, key: str) -> str | None:
    """`key=érték` egy fájlból (export előtag, idézőjelek lehúzva); None, ha nincs vagy üres."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in lines:
        k, sep, v = line.strip().removeprefix("export ").partition("=")
        if sep and k.strip() == key:
            return v.strip().strip("\"'") or None
    return None


def handle_of(agent: str, home: Path, environ=None) -> str:
    return value(cfg_dir(home, environ) / "handles", agent) or agent


def api(home: Path, environ=None) -> str | None:
    env = os.environ if environ is None else environ
    url = env.get("TODO_API") or value(cfg_dir(home, environ) / "env", "TODO_API")
    return url.rstrip("/") if url else None


def token_path(handle: str, home: Path, environ=None) -> Path:
    return cfg_dir(home, environ) / f"{handle}.token"


def token(handle: str, home: Path, environ=None) -> str | None:
    """A handle tokenje; None, ha nincs token-fájl. TokenProblem, ha van, de nem használható."""
    p = token_path(handle, home, environ)
    try:
        mode, text = p.stat().st_mode, p.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return None
    except OSError as e:
        raise TokenProblem(f"todo token nem olvasható: {p} ({e.strerror})") from None
    if mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise TokenProblem(f"todo token {p} másnak is olvasható: chmod 600 {p}")
    if not text or "\n" in text:
        raise TokenProblem(f"todo token {p}: pontosan egy token kell")
    return text
