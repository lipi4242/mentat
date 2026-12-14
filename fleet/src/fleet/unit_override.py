"""Kézi drop-in, ami felülírja a unit ExecStart-ját — a fleet által renderelt launcher ilyenkor nem hat.

A `fleet install` a unitot és a `10-session-gate.conf`-ot írja; a `<unit>.d/` többi fájlját nem
ismeri. Ha egy kézi drop-in `ExecStart=`-ot tartalmaz (systemd: az üres sor törli, a következő
felváltja), a futó parancs a drop-iné: a sablon minden javítása (token-forrás, env-sorrend,
modellváltó) hatástalan, miközben a box-upgrade „unit változik → install + újraindítás”-t ír és
újraindít. 2026-12-09: az onokert-release-agent `20-telegram-env.conf`-ja ilyen.

    exec_overrides(unit, unit_dir) -> [fájlnév]       csak olvas
    warnings_for(entry, unit_dir) -> [sor]            a doctor és a box-upgrade terve mondja ki
"""
from __future__ import annotations
from pathlib import Path

GATE = "10-session-gate.conf"


def _unit_dir() -> Path:
    from fleet.install import UNIT_DIR
    return Path(UNIT_DIR)


def exec_overrides(unit: str, unit_dir: Path | None = None) -> list[str]:
    d = Path(unit_dir or _unit_dir()) / f"{unit}.d"
    out = []
    for p in sorted(d.glob("*.conf")) if d.is_dir() else []:
        if p.name == GATE:
            continue
        try:
            lines = p.read_text().splitlines()
        except OSError:
            continue
        if any(ln.strip().startswith("ExecStart=") for ln in lines):
            out.append(p.name)
    return out


def warnings_for(entry: dict, unit_dir: Path | None = None) -> list[str]:
    if not entry.get("unit"):
        return []
    return [f"a {name} drop-in felülírja a unit ExecStart-ját: a fleet által renderelt launcher (és a sablon "
            f"javításai) nem hat, amíg ott van — ha a registry már leírja (env_files), mentsd el és töröld, "
            f"utána `fleet install {entry['agent']}`" for name in exec_overrides(entry["unit"], unit_dir)]
