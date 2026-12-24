"""#315: a szerep-őr telepítési hibái, amelyek egy always-on ágenst csak-olvasó módba tesznek.

    problems(repo) -> [problem]

Két eset, mindkettő csak akkor, ha a szerep-őr be van kötve (.claude/settings.json PreToolUse
szerep_guard.py): (1) a checkoutból hiányzik a .mentat/bin/bekotes/szerep_guard.py — a .mentat/
gitignore-os, egy másik checkoutban futott és onnan mergelt frissítés vagy egy friss klón nem
hozza; (2) a mentat.json egy felvett szerepének nincs szerepfájlja (<agy-gyökér>/szerepek/<név>.md).
Minden sor megmondja az egylépéses helyreállítást. Csak olvas, semmit nem ír.
"""
from __future__ import annotations
import json
from pathlib import Path

TOOLS = "a checkout gyökerében: `mkdir -p .mentat && cp -R <a frissítést futtató checkout>/.mentat/bin .mentat/bin`, " \
        "vagy az UPGRADE 2. lépésének letöltő parancsa (plan nélkül)"
ROLE_FILES = "`python3 -I .mentat/bin/mentat_cli.py role-files` a checkout gyökerében"


def _json(path: Path):
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def _wired(repo: Path) -> bool:
    s = _json(repo / ".claude" / "settings.json") or {}
    hooks = s.get("hooks") if isinstance(s.get("hooks"), dict) else {}
    return "szerep_guard.py" in json.dumps(hooks.get("PreToolUse") or [])


def problems(repo: Path) -> list[str]:
    repo = Path(repo)
    if not _wired(repo):
        return []
    out = []
    if not (repo / ".mentat" / "bin" / "bekotes" / "szerep_guard.py").is_file():
        out.append("szerep-őr bekötve, de a .mentat/bin hiányzik ebből a checkoutból: az ágens csak-olvasó "
                   "módban áll; helyreállítás " + TOOLS)
    m = _json(repo / "mentat.json") or {}
    roles = m.get("roles") if isinstance(m.get("roles"), dict) else {}
    brain = ((m.get("components") or {}).get("brain") or {}).get("root") or "."
    installed = roles.get("installed") if isinstance(roles.get("installed"), list) else []
    miss = [n for n in installed if isinstance(n, str)
            and not (repo / str(brain) / "szerepek" / (n + ".md")).is_file()]
    if miss:
        out.append("szerepfájl hiányzik (%s): az ágens csak-olvasó módban áll; helyreállítás %s"
                   % (", ".join("%s/szerepek/%s.md" % (brain, n) for n in miss), ROLE_FILES))
    return out
