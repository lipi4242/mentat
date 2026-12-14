"""A `fleet box-upgrade` által kihagyott (épp dolgozó) ágensek befejezése a reconcile-ból.

A box-upgrade dolgozó ágenst nem indít újra (`skipped-busy`). Eddig semmi nem próbálta újra: az
ágens a régi unit alatt maradt, miközben az új checkout szkriptjei futottak. Most:

  * a box-upgrade ágens-lépése a kihagyottakat a `state/upgrade-pending.json`-ba írja
    ({tag, agents: {név: mióta}}); a sikeresen frissített vagy teendő nélküli ágens lekerül;
  * a reconcile teljes köre (ACT módban) körönként LEGFELJEBB EGY ágenst befejez, ha az tétlen
    (a box-upgrade ugyanazzal a mércével: 600 mp-nél régebbi transzkript), nincs karbantartási
    zárja, és a hívó szerint belefér a restart-keretbe (`may_restart`). A munka ugyanaz, mint a
    box-upgrade-ben (`box_agents.upgrade_agent`): zár → install az új checkout CLI-jével (a saját
    postcheckjével) → zár fel;
  * boxonként kikapcsolható: `~/.config/fleet/upgrade-retry-off` (üres fájl).

Siker: csak naplósor (a Telegram ne teljen meg). Bukás: egy riasztás, és az ágens lekerül a
sorról — ember nézze meg; a lemaradás-riasztás (release_lag_alert) addig is tud róla.
"""
from __future__ import annotations
import json
import os
from pathlib import Path


def pending_path(home: Path) -> Path:
    return home / ".config" / "fleet" / "state" / "upgrade-pending.json"


def off_path(home: Path) -> Path:
    return home / ".config" / "fleet" / "upgrade-retry-off"


def load(home: Path) -> dict:
    try:
        raw = json.loads(pending_path(home).read_text())
    except (OSError, ValueError):
        return {}
    ok = isinstance(raw, dict) and isinstance(raw.get("agents"), dict) and isinstance(raw.get("tag"), str)
    return raw if ok else {}


def _save(home: Path, p: dict) -> None:
    path = pending_path(home)
    if not p.get("agents"):
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(p, indent=2))
    os.replace(tmp, path)


def record(ctx) -> None:
    """A box-upgrade ágens-lépésének végén: a kihagyottak fel, a kész/teendő nélküliek le."""
    p = load(ctx.home)
    if p.get("tag") != ctx.tag:
        p = {"tag": ctx.tag, "agents": {}}
    for r in ctx.agents:
        if r["result"] in ("ok", "noop"):
            p["agents"].pop(r["agent"], None)
        elif r["result"] == "skipped-busy":
            p["agents"].setdefault(r["agent"], ctx.now())
    _save(ctx.home, p)


def retry(home: Path, agents: list[dict], *, now: float, log, make_ctx, may_restart, restarted, notify) -> None:
    """agents: a box registry-bejegyzései; make_ctx(tag) → box_ctx.Ctx; may_restart(e) → bool
    (keret, karantén); restarted(e): a keret könyvelése; notify(kulcs, szöveg): riasztás."""
    from fleet import box_agents, maintenance
    from fleet.box_agent_plan import busy
    from fleet.registry import is_dormant
    p = load(home)
    if not p:
        return
    if off_path(home).exists():
        log(f"frissítés-befejezés: kikapcsolva ezen a boxon — vár: {', '.join(sorted(p['agents']))}")
        return
    by_name = {e["agent"]: e for e in agents}
    ctx = make_ctx(p["tag"])
    from fleet.box_ctx import git_try
    if git_try(ctx, ctx.src, "describe", "--tags", "--exact-match") != p["tag"]:
        log(f"frissítés-befejezés: a checkout már nem a(z) {p['tag']}-en áll — a sor törölve "
            f"({', '.join(sorted(p['agents']))}); új box-upgrade kell")
        _save(home, {})
        return
    for name in sorted(p["agents"], key=lambda n: p["agents"][n]):
        e = by_name.get(name)
        if e is None or is_dormant(e):
            p["agents"].pop(name)
            log(f"{name}: kikerült a frissítési sorból (nincs a boxon vagy alszik)")
            continue
        if busy(ctx, e) or maintenance.is_locked(name) or not may_restart(e):
            continue
        res = box_agents.upgrade_agent(ctx, e)
        if res["result"] == "skipped-busy":
            continue
        p["agents"].pop(name)
        if res["result"] == "failed":
            log(f"{name}: a kihagyott frissítés ({p['tag']}) bukott — {res.get('error')}")
            notify(f"upgrade-retry:{p['tag']}:{name}",
                   f"⚠️ {name}: a box-upgrade ({p['tag']}) kihagyott lépése tétlen ablakban sem sikerült "
                   f"({res.get('error')}). Teendő: fleet box-upgrade --to {p['tag']} --only {name}")
        else:
            if res.get("unit_changed") or res.get("bridge_drift"):
                restarted(e)
            log(f"{name}: a kihagyott frissítés ({p['tag']}) befejezve" +
                (f" ({', '.join(res['did'])})" if res["did"] else " (nem volt teendő)"))
        break                                     # körönként legfeljebb egy ágens
    _save(home, p)
