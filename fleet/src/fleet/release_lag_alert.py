"""Kiadás-lemaradás riasztása boxonként EGY üzenettel (a reconcile ACT-köre után).

A lemaradás (release_lag.check: a checkout régebbi a legújabb publikus tagnél), vagy a box-upgrade
által kihagyott és azóta sem befejezett ágens (upgrade_retry) eddig csak a doctorban és a központi
jelentés egy mezőjében látszott. Itt:

  * az első észlelés ideje a `state/release-lag-alert.json`-ba kerül; a riasztás csak
    ALERT_AFTER_S (alapból 24 óra, FLEET_RELEASE_LAG_ALERT_H) után megy ki — egy friss kiadás
    utáni pár órás lemaradás nem üzemzavar;
  * kulcs: `release-lag:<box>:<epizód>:lag`, ismétlés REPEAT_S-enként (3 nap); egy újabb kiadás
    ugyanabban az epizódban NEM új üzenet, csak a következő ismétlés szövegében látszik;
  * gyógyuláskor (naprakész, nincs várakozó ágens) egy üzenet — de csak, ha előtte riasztott;
  * a „nem mérhető" kör (hálózat, tag nélküli checkout) se nem gyógyít, se nem indítja újra az órát.
"""
from __future__ import annotations
import json
import os
from pathlib import Path

from fleet import alerts, release_lag, upgrade_retry

ALERT_AFTER_S = float(os.environ.get("FLEET_RELEASE_LAG_ALERT_H", "24")) * 3600
REPEAT_S = 3 * 86400


def _path(home: Path) -> Path:
    return home / ".config" / "fleet" / "state" / "release-lag-alert.json"


def _load(home: Path) -> dict:
    try:
        raw = json.loads(_path(home).read_text())
        return raw if isinstance(raw, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(home: Path, st: dict | None) -> None:
    p = _path(home)
    if not st:
        p.unlink(missing_ok=True)
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(st))


def _text(host: str, since: float, now: float, warn: str | None, pend: dict) -> str:
    parts = [f"📦 {host} box: {max(1, int((now - since) // 86400))} napja lemaradásban."]
    if warn:
        parts.append(warn[0].upper() + warn[1:] + ".")
    if pend.get("agents"):
        names = ", ".join(sorted(pend["agents"]))
        parts.append(f"A frissítéskor dolgozott, még a régi uniton fut: {names} — a reconcile tétlen "
                     f"ablakban befejezi; ha nem megy: fleet box-upgrade --to {pend['tag']} "
                     + " ".join(f"--only {n}" for n in sorted(pend["agents"])) + ".")
    return " ".join(parts)


def run(host: str, *, home: Path, now: float, log, env, check=release_lag.check) -> None:
    """env: a riasztó híd env-fájljai (None: fájl + stderr, mint az alerts.py tartaléka)."""
    warn, unknown, _fact = check(home, now=now)
    pend = upgrade_retry.load(home)
    st = _load(home)
    oldest = min(pend.get("agents", {}).values(), default=None)
    waiting = oldest is not None and now - oldest >= ALERT_AFTER_S
    if not warn and not pend and not unknown:
        if st.get("alerted"):
            alerts.clear(f"release-lag:{host}:")
            res = alerts.alert(f"release-lag:{host}:{int(st['since'])}:healed",
                               f"✅ {host} box: a kiadás naprakész, minden ágens az új kódon fut.", agent_env_file=env, now=now)
            log(f"kiadás-lemaradás: megszűnt, gyógyulás-üzenet [{res}]")
        _save(home, None)
        return
    if not warn and not waiting:
        if st:
            log("kiadás-lemaradás: most nem mérhető vagy csak friss várakozó ágens — az óra fut tovább")
        return
    since = min(x for x in (st.get("since"), oldest, now) if x is not None)
    st["since"] = since
    if now - since < ALERT_AFTER_S:
        log(f"kiadás-lemaradás: {int((now - since) // 3600)} órája — riasztás {int(ALERT_AFTER_S // 3600)} óra után")
        _save(home, st)
        return
    res = alerts.alert(f"release-lag:{host}:{int(since)}:lag", _text(host, since, now, warn, pend),
                       agent_env_file=env, repeat_s=REPEAT_S, now=now)
    st["alerted"] = True
    _save(home, st)
    log(f"kiadás-lemaradás: riasztás [{res}]")
