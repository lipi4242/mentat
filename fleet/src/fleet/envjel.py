"""Lát-e a futó ágens felügyelet nélküli jelet a környezetében (nemakad, CISO 10-24).

A nem-akadó jóváhagyás hookja (security/eszkozok/identitas/nemakad.py) a `FLEET_AGENT`,
`THUFIR_AGENT` vagy `MENTAT_HEADLESS` változóból tudja, hogy a boxon senki nem hagyhat jóvá.
A sablonos unit exportálja, egy kézzel írt unit (`unit_source: file`) nem feltétlenül:
ott egy engedélykérés örökre megállíthatja az ágenst. Ezt mutatja a doctor.

Csak a változók NEVÉT olvassuk a /proc/<pid>/environ-ból, az értéket soha (token lehet benne).
"""
from __future__ import annotations
from pathlib import Path

JELEK = ("FLEET_AGENT", "THUFIR_AGENT", "MENTAT_HEADLESS")


def env_names(raw: bytes) -> set[str]:
    """Pure: a NUL-elválasztott environ-ból csak a nevek (nem üres értékűek)."""
    out = set()
    for item in raw.split(b"\0"):
        name, eq, value = item.partition(b"=")
        if eq and value:
            out.add(name.decode("utf-8", "replace"))
    return out


def verdict(names: set[str] | None) -> tuple[str | None, str | None]:
    """Pure: (probléma, nem-mérhető) — legfeljebb az egyik nem None."""
    if names is None:
        return None, "a claude-processz környezete nem olvasható (/proc/<pid>/environ)"
    if names & set(JELEK):
        return None, None
    return ("a claude-processz környezetében nincs FLEET_AGENT/THUFIR_AGENT/MENTAT_HEADLESS — "
            "a nem-akadó hook kérdező módban marad, egy engedélykérés örökre megállíthatja "
            "(kézi unit? tedd az env-fájlba: MENTAT_HEADLESS=1)"), None


def read_names(pid: int | None, proc: Path = Path("/proc")) -> set[str] | None:
    if not pid:
        return None
    try:
        return env_names((proc / str(int(pid)) / "environ").read_bytes())
    except (OSError, ValueError):
        return None


def check(pid: int | None, proc: Path = Path("/proc")) -> tuple[str | None, str | None]:
    return verdict(read_names(pid, proc))


#: Ami minden ágens környezetében ott lehet. Csak titok-jellegű nevet vizsgálunk (SECRET_FIELD), tehát a
#: SHELL/USER/PWD-féle zaj nem jelez; a CLAUDE_* (pl. az OAuth-token) és a saját jelek engedettek.
ENGEDETT = ("HOME", "PATH", "LANG", "TERM", "XDG_", "DBUS_", "CLAUDE_", "FLEET_AGENT", "MENTAT_", "TMUX")


def foreign(names: set[str], own: set[str]) -> list[str]:
    """Pure: a titok-jellegű nevek, amelyek nincsenek az ágens saját env-fájljaiban és nem engedettek."""
    from fleet.titok_formatum import SECRET_FIELD
    return sorted(n for n in names if SECRET_FIELD.search(n) and n not in own
                  and not n.startswith(ENGEDETT))


def foreign_line(entry: dict, home: Path, pid: int | None, proc: Path = Path("/proc")) -> str | None:
    """Piros doctor-sor, ha a futó ágens környezetében más ágens titkának látszó NÉV van (osztott
    tmux-szerver szivárgás). Csak nevek; érték soha. None: tiszta vagy nem mérhető."""
    from fleet import essentials_env as EE
    names = read_names(pid, proc)
    files = EE.unit_env_files(entry, home) if names is not None and entry.get("unit") else None
    if files is None:
        return None
    own = set().union(*(EE.key_names(f) for f in files), *(EE.key_names(f) for f in
                      sorted((home / ".config" / entry["agent"]).glob("*.env"))))
    bad = foreign(names, own)
    return (f"a futó környezetben idegen titok-jellegű változók (nincsenek az ágens env-fájljaiban): "
            f"{', '.join(bad)} — osztott tmux-szerver szivárgás (csak nevek)") if bad else None
