"""A `fleet` parancssor közös apróságai: kiírás, registry-bejegyzés, súgó-ellenőrzés.

    _print(obj)              dict/list JSON-ként, más szövegként
    _entry_or_die(name)      a registry-bejegyzés, vagy exit 2
    COMMON                   a sok parancsban azonos jelentésű kapcsolók súgója (fill() írja be)
    fill(parser)             az üres súgójú, COMMON-ban szereplő argumentumok súgója
    missing(parser) -> list  a súgó nélküli parancsok és argumentumok ("fleet map audit --pm")
"""
from __future__ import annotations
import argparse
import json
import sys

from fleet import registry as reg

COMMON = {"--json": "JSON kimenet (géppel olvasható)",
          "agent": "az ágens neve (ahogy a registryben áll)",
          "--dry-run": "csak megmutatja, mit tenne; semmit nem ír"}


def _print(obj) -> None:
    if isinstance(obj, (dict, list)):
        print(json.dumps(obj, ensure_ascii=False, indent=2))
    else:
        print(obj)


def _entry_or_die(name: str) -> dict:
    e = reg.get_agent(name)
    if e is None:
        print(f"nincs ilyen ágens a registryben: {name}", file=sys.stderr)
        raise SystemExit(2)
    return e


def _key(a: argparse.Action) -> str:
    return next((o for o in a.option_strings if o.startswith("--")), None) or a.dest


def _walk(p: argparse.ArgumentParser, path: tuple[str, ...]):
    for a in p._actions:
        if isinstance(a, argparse._SubParsersAction):
            helps = {c.dest: c.help for c in a._choices_actions}
            for name, q in a.choices.items():
                yield path + (name,), None, helps.get(name), q
                yield from _walk(q, path + (name,))
        elif not isinstance(a, (argparse._HelpAction, argparse._VersionAction)):
            yield path, a, a.help, None


def fill(p: argparse.ArgumentParser) -> None:
    for _, a, text, _ in _walk(p, ()):
        if a is not None and not text and _key(a) in COMMON:
            a.help = COMMON[_key(a)]


def missing(p: argparse.ArgumentParser) -> list[str]:
    out = []
    for path, a, text, _ in _walk(p, ("fleet",)):
        if not (text or "").strip() and text is not argparse.SUPPRESS:
            out.append(" ".join(path) + ("" if a is None else " " + _key(a)))
    return out
