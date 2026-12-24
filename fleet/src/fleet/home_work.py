"""Melyik munkacsomagon dolgozik ez a munkamenet: az ágens egy paranccsal megmondja, a Home a nevéhez köti.
Abban a mappában futtasd, ahol a munka folyik: a Home azt a repót írja a csomaghoz.

    python3 -m fleet.home_work on BOLT-12 [--lead]     ezen dolgozom (--lead: én vezetem)
    python3 -m fleet.home_work off                    már nem

Gépen belüli jelzés, a backlogot nem módosítja. A bejegyzés a harness folyamatához tartozik, és vele együtt évül el.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re

from fleet.home_box import repo
from fleet.home_live import processes, _run

HARNESS = {"claude", "codex", "pi", "opencode"}
ITEM = re.compile(r"[A-Z][A-Z0-9]{0,9}-\d{1,7}")


def folder(home: Path) -> Path:
    return home / ".mentat/work"


def owner(pid: int, table: str) -> int | None:
    """A hívó folyamat legközelebbi szülője, amely egy ismert harness."""
    rows = {}
    for ln in table.splitlines():
        part = ln.split(None, 2)
        if len(part) == 3 and part[0].isdigit() and part[1].isdigit():
            rows[int(part[0])] = int(part[1]), os.path.basename(part[2].strip())
    for _ in range(50):
        parent, name = rows.get(pid, (0, ""))
        if name in HARNESS:
            return pid
        pid = parent
    return None


def declared(home: Path, alive: dict[int, str]) -> dict[int, dict]:
    """folyamat → {"item", "lead", "repo"}; csak amíg ugyanaz a folyamat él."""
    out = {}
    for f in folder(home).glob("*.json"):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            if f.stem.isdigit() and d["schema"] == 1 and alive.get(int(f.stem)) == d["start"] and ITEM.fullmatch(d["item"]):
                out[int(f.stem)] = {"item": d["item"], "lead": d.get("lead") is True, "repo": d.get("repo") if isinstance(d.get("repo"), str) else None}
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return out


def main(argv=None, home: Path | None = None, pid: int | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="op", required=True)
    on = sub.add_parser("on")
    on.add_argument("item")
    on.add_argument("--lead", action="store_true")
    sub.add_parser("off")
    a = parser.parse_args(argv)
    if a.op == "on" and not ITEM.fullmatch(a.item):
        parser.error("a tétel kulcsa kell, például BOLT-12")
    pid = pid or owner(os.getpid(), _run("ps", "-Ao", "pid=,ppid=,comm=") or "")
    start = processes().get(pid) if pid else None
    if not start:
        parser.exit(3, "Nem látom, melyik munkamenetből futok, ezért nem jegyeztem fel semmit.\n")
    file = folder(home or Path.home()) / f"{pid}.json"
    if a.op == "off":
        file.unlink(missing_ok=True)
        return 0
    file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    new = file.with_suffix(".uj")
    new.write_text(json.dumps({"schema": 1, "start": start, "item": a.item, "lead": a.lead, "repo": repo(os.getcwd())["slug"]}), encoding="utf-8")
    new.replace(file)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
