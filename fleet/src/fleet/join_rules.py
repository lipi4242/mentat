"""A `.claude/rules/fleet.md` szabályfájl: sablon, hash, és a helyére tétele.

A join és az upgrade ugyanazt az utat járja: helyben szerkesztett fájlt (a hash
nem a manifesté) nem írunk felül, az új változat `.new` mellé kerül, és ilyenkor
a manifest verziója sem léphet — különben a `.claude/fleet.json` olyan verziót
állítana, ami nincs a helyén.
"""
from __future__ import annotations
import hashlib
from pathlib import Path

from fleet import __version__, TEMPLATES_DIR
from fleet.txn import Txn


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _place_rules(t: Txn, path: Path, new: str, rules_sha: str | None) -> bool:
    """True: az új szabályfájl a helyére került. False: helyben szerkesztett (a hash
    nem a manifesté), ezért `.new` mellé ment — ekkor a verzió NEM léphet."""
    current = path.read_text() if path.exists() else ""
    if current and current != new and _sha(current) != rules_sha:
        t.write(path.with_suffix(".md.new"), new)
        return False
    t.write(path, new)
    return True


KEPT = ("helyi módosítás — az új verzió fleet.md.new-ként mellé került; "
        "fésüld össze kézzel, töröld a .new-t, és futtasd újra az upgrade-et")


def render_rules(agent: str, *, template: str | None = None) -> str:
    text = template if template is not None else (TEMPLATES_DIR / "rules" / "fleet.md.tmpl").read_text()
    return text.replace("@@AGENT@@", agent).replace("@@FLEET_VERSION@@", __version__)
