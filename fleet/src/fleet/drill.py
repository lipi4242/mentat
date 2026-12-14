"""`fleet drill` — szándékos, visszaállítható elrontás a központi flotta-check élő próbájához.

Csak eldobható próbaágensen: az ágensnek `~/.config/<ágens>/DRILL` jelölője kell legyen (a próba
kihelyezésekor kézzel készül), és nem lehet flotta-menedzser (managers.json). Alapból dry-run;
`--apply` után nyugta a `~/.config/fleet/drill/<id>.json`-ban, a visszaállítás `fleet drill restore <id>`.

Forgatókönyvek:
  send    (ágens)  a híd send.mjs-e félre (send.mjs.drill-<id>) → a képesség-próba „küldés” sora piros
                   → incidens → a menedzser `bridge-install`-lal javít. A restore, ha a menedzser már
                   javított, csak takarít; különben visszateszi.
  repair  (box)    a javító-zár könyvtára (state/repair) írásvédett → a box javító-próbája piros →
                   a box menedzsere alkalmatlan → üres lánc → azonnali e-mail. Csak `--box`-szal.
                   Élő ágens funkciójához nem nyúl: csak a javító végrehajtót tiltja le.
"""
from __future__ import annotations
import json
import os
import stat
import time
from pathlib import Path

SCENARIOS = ("send", "repair")


class DrillRefused(Exception):
    pass


def managed_agents() -> set[str]:
    """A managers.json ágensei (a menedzsert soha nem rontjuk el); nem olvasható = senki."""
    try:
        from fleet import managers_file
        return {m.get("agent") for m in managers_file.load().get("managers", []) if m.get("agent")}
    except Exception:  # noqa: BLE001
        return set()


def _dir(home: Path) -> Path:
    return home / ".config" / "fleet" / "drill"


def _guard(scenario: str, agent: str | None, home: Path, box_ok: bool) -> None:
    if scenario not in SCENARIOS:
        raise DrillRefused(f"ismeretlen forgatókönyv: {scenario} ({', '.join(SCENARIOS)})")
    if scenario == "repair":
        if not box_ok:
            raise DrillRefused("a repair box-szintű: csak --box-szal (a box javító végrehajtóját tiltja le)")
        return
    if not agent or not (home / ".config" / agent / "DRILL").is_file():
        raise DrillRefused(f"{agent}: nincs ~/.config/{agent}/DRILL jelölő — csak eldobható próbaágenst rontok el")
    if agent in managed_agents():
        raise DrillRefused(f"{agent} flotta-menedzser: soha nem rontom el")


def _plan(scenario: str, agent: str | None, home: Path, did: str) -> dict:
    if scenario == "send":
        src = home / ".config" / agent / "sub-etha" / "send.mjs"
        if not src.is_file():
            raise DrillRefused(f"{agent}: nincs telepített send.mjs — nincs mit elrontani")
        return {"path": str(src), "moved_to": str(src.with_name(f"send.mjs.drill-{did}")),
                "says": f"{src} → send.mjs.drill-{did}; várt: a képesség-próba „küldés” sora piros"}
    p = home / ".config" / "fleet" / "state" / "repair"
    p.mkdir(parents=True, exist_ok=True)
    return {"path": str(p), "mode": stat.S_IMODE(p.stat().st_mode),
            "says": f"{p} írásvédett (w bitek elvéve); várt: a box javító-próbája piros, a menedzser alkalmatlan"}


def brk(scenario: str, agent: str | None, *, home: Path, apply: bool = False, box_ok: bool = False,
        now: float | None = None) -> dict:
    _guard(scenario, agent, home, box_ok)
    now = time.time() if now is None else now
    did = time.strftime("%Y%m%d-%H%M%S", time.localtime(now)) + f"-{scenario}"
    undo = _plan(scenario, agent, home, did)
    out = {"id": did, "scenario": scenario, "target": agent or "box", "at": now, "undo": undo,
           "applied": False, "restore_cmd": f"fleet drill restore {did}"}
    if not apply:
        return out
    if scenario == "send":
        os.rename(undo["path"], undo["moved_to"])
    else:
        os.chmod(undo["path"], undo["mode"] & ~0o222)   # csak az írást veszi el, mást nem tágít
    out["applied"] = True
    d = _dir(home)
    d.mkdir(parents=True, exist_ok=True)
    out["receipt"] = str(d / f"{did}.json")
    Path(out["receipt"]).write_text(json.dumps(out, ensure_ascii=False, indent=2))
    return out


def active(home: Path) -> list[dict]:
    out = []
    for p in sorted(_dir(home).glob("*.json")) if _dir(home).is_dir() else []:
        try:
            d = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if d.get("applied") and not d.get("restored_at"):
            out.append(d)
    return out


def restore(did: str, *, home: Path, now: float | None = None) -> dict:
    p = _dir(home) / f"{did}.json"
    try:
        d = json.loads(p.read_text())
    except (OSError, ValueError):
        raise DrillRefused(f"nincs ilyen próba: {did}") from None
    if d.get("restored_at"):
        return {"id": did, "result": "already-restored"}
    u = d["undo"]
    if d["scenario"] == "send":
        moved, orig = Path(u["moved_to"]), Path(u["path"])
        if orig.exists():
            moved.unlink(missing_ok=True)
            result = "already-repaired"          # a menedzser (bridge-install) már visszatette
        else:
            os.rename(moved, orig)
            result = "restored"
    else:
        os.chmod(u["path"], int(u["mode"]))
        result = "restored"
    d.update(restored_at=time.time() if now is None else now, result=result)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2))
    return {"id": did, "result": result}
