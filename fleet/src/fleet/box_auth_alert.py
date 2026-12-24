"""A box-szintű login-ítélet riasztásai a teljes reconcile-kör végén: fiókonként EGY üzenet.

Kulcsok (alerts.py dedupja, a gyógyulás törli őket):
  auth-box:<box>:<fiók>:expired:<epizód>    — az epizód a lejárat első észlelése; a következő körök
                                              ugyanazt a kulcsot adják (6 óránként ismétel)
  auth-box:<box>:<fiók>:expiring:<lejárat>  — előrejelzés, naponta egyszer; új login = új lejárat
  auth-box:<box>:<fiók>:healed:<epizód>     — a lejárt állapot után az első ok: egyszer

Az előző állapot a `state/auth-box.json`-ban él (csak ACT módban íródik). Az `unknown` nem írja
felül a lejárt epizódot: egy mérhetetlen kör után is kimegy a gyógyulás-üzenet.
"""
from __future__ import annotations
import json
import os
from datetime import datetime
from pathlib import Path

from fleet import alerts, box_auth

DAY = 86400.0


def _fmt(t: float | None) -> str:
    return datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M") if t else "?"


def _load(p: Path) -> dict:
    try:
        raw = json.loads(p.read_text())
        return raw if isinstance(raw, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(p: Path, st: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=2))
    os.replace(tmp, p)


#: ágens → mikor láttuk ELŐSZÖR a pane-ben a login-sort (a `~` fióknévben nem lehet)
PANE_SEEN = "~pane_seen"


def _stamp_pane(pairs: list[tuple[dict, dict]], seen: dict, now: float) -> None:
    """A pane-ből jövő lejárt-jelnek nincs ideje: az első észlelés lesz a `since_s`. Felső becslés
    (a sor ennél nem később jelent meg), ezért a box_auth csak akkor tekinti meghaladottnak, ha a
    credential EZ UTÁN íródott újra — a tévedés iránya: inkább még egyszer riaszt."""
    for e, m in pairs:
        a = (m.get("signals") or {}).get("auth") or {}
        d = a.get("data") or {}
        if a.get("state") == "expired" and d.get("source") == "pane" and not d.get("since_s"):
            a["data"] = {**d, "since_s": seen.setdefault(e["agent"], now)}
        else:
            seen.pop(e["agent"], None)


def text(host: str, acc: str, names: list[str], v: dict, now: float) -> str:
    """TEENDŐ-üzenet: az első mondat a lépés, utána mi áll miatta. Az ok (`why`) a naplóban van."""
    who, stand = ", ".join(names), "állnak" if len(names) > 1 else "áll"
    where = f"(gép: {host}, fiók: {acc})"
    how = f"Írd be egy munkamenetednek a saját gépeden: fleet login {names[0]}. Ad egy linket, a kapott kódot is ott kéri."
    if v["state"] == "expired":
        since = f" {_fmt(v['since_s'])} óta" if v.get("since_s") else ""
        return (f"🔑 Lépj be újra a Claude-ba {where}. Lejárt a belépés, ezért{since} {stand}: {who}. "
                f"{how} Egy belépés mindet rendbe teszi, az újraindítás nem segít.")
    if v["state"] == "expiring":
        days = max(0.0, (v["expires_s"] - now) / DAY)
        return (f"⏳ Lépj be újra a Claude-ba {where}. A belépés {_fmt(v['expires_s'])}-kor lejár "
                f"(~{days:.1f} nap múlva). Utána leállna: {who}. {how}")
    return f"✅ Rendben a belépés {where}. Újra dolgozhat: {who}. Nincs vele dolgod."


def run(host: str, pairs: list[tuple[dict, dict]], *, log, **kw) -> None:
    """pairs: [(entry, measure)] a kör ágenseiből; env_of(entry) → a riasztó híd env-fájljai.
    A hibája nem állíthatja meg a reconcile-kört: naplósor lesz belőle."""
    try:
        _run(host, pairs, log=log, **kw)
    except Exception as ex:  # noqa: BLE001
        log(f"auth: a box-szintű login-ítélet nem mérhető ({type(ex).__name__})")


def _run(host: str, pairs: list[tuple[dict, dict]], *, acting: bool, log, now: float, state_dir: Path,
         env_of, home: Path | None = None) -> None:
    if not pairs or not host:
        return
    path = state_dir / "auth-box.json"
    st = _load(path)
    by_name = {e["agent"]: e for e, _ in pairs}
    _stamp_pane(pairs, st.setdefault(PANE_SEEN, {}), now)
    for acc, (names, v) in box_auth.by_account(pairs, home or Path.home(), now).items():
        exp = f", lejár {_fmt(v['expires_s'])}" if v.get("expires_s") else ""
        log(f"auth[{acc}]: {v['state']}{exp}" + (f" — {v['why']}" if v["why"] else ""))
        if not acting:
            continue
        prev = st.get(acc) or {}
        base, env = f"auth-box:{host}:{acc}", env_of(by_name[names[0]])
        if v["state"] == "expired":
            ep = prev["episode"] if prev.get("state") == "expired" else now
            if ep == now:
                alerts.clear(f"{base}:healed:")   # új epizód: az előző gyógyulás-kulcsa már nem kell
            st[acc] = {"state": "expired", "episode": ep}
            log(f"auth[{acc}]: riasztás [{alerts.alert(f'{base}:expired:{int(ep)}', text(host, acc, names, v, now), agent_env_file=env)}]")
        elif v["state"] in ("ok", "expiring"):
            if prev.get("state") == "expired":
                res = alerts.alert(f"{base}:healed:{int(prev['episode'])}", text(host, acc, names, {"state": "ok"}, now),
                                   agent_env_file=env)
                log(f"auth[{acc}]: gyógyulás [{res}]")
                alerts.clear(f"{base}:expired:")
            st[acc] = {"state": v["state"]}
            if v["state"] == "expiring":
                res = alerts.alert(f"{base}:expiring:{int(v['expires_s'])}", text(host, acc, names, v, now),
                                   agent_env_file=env, repeat_s=DAY)
                log(f"auth[{acc}]: előrejelzés [{res}]")
            else:
                alerts.clear(f"{base}:expiring:")
    if acting:
        _save(path, st)
