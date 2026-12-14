"""Egy systemd-unit EFFEKTÍV ExecStart-ja (a unit + drop-injei), és az abban `.`-tal betöltött fájlok.

    effective_exec_start(paths) -> str | None   a fájlok sorrendjében; az üres `ExecStart=` töröl
    sourced_files(cmd, home) -> [Path]          a parancssor `. FÁJL` / `source FÁJL` célpontjai

Miért: egy drop-in az ExecStart-ot is lecserélheti (11-07, átmeneti javítás: a bot-tokent a
tmux-shell maga tölti be `. telegram.env`-vel). A próba, ami csak a renderelt unit
`EnvironmentFile=` sorait nézte, ilyenkor hamis pirosat adott, és a terepen `--force` kellett.
A drop-inek sorrendje a systemd-é: a unit, aztán a `<unit>.d/*.conf` névsorban.
"""
from __future__ import annotations
import re
from pathlib import Path

SOURCE = re.compile(r"""(?:^|[;&|(]|\bthen\b|\bdo\b|\belse\b)\s*(?:\.|source)\s+(["']?)([^\s;"'&|)]+)\1""")


def _logical_lines(text: str) -> list[str]:
    out, cur = [], ""
    for raw in text.splitlines():
        if raw.rstrip().endswith("\\"):
            cur += raw.rstrip()[:-1] + " "
            continue
        out.append(cur + raw)
        cur = ""
    return out + ([cur] if cur else [])


def effective_exec_start(paths: list[Path]) -> str | None:
    cmds: list[str] = []
    for p in paths:
        try:
            text = p.read_text(errors="replace")
        except OSError:
            continue
        section = None
        for line in _logical_lines(text):
            s = line.strip()
            if s.startswith("[") and s.endswith("]"):
                section = s
            elif section == "[Service]" and s.startswith("ExecStart="):
                val = s[len("ExecStart="):].strip()
                cmds = cmds + [val] if val else []   # üres érték: a korábbiak törlése (systemd)
    return "\n".join(cmds) or None


def sourced_files(cmd: str | None, home: Path) -> list[Path]:
    out: list[Path] = []
    for m in SOURCE.finditer(cmd or ""):
        raw = m.group(2)
        for a, b in (("%h", str(home)), ("${HOME}", str(home)), ("$HOME", str(home))):
            raw = raw.replace(a, b)
        if raw.startswith("~/"):
            raw = str(home) + raw[1:]
        p = Path(raw)
        if p.is_absolute() and p not in out:
            out.append(p)
    return out
