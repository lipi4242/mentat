"""A reconcile ACT-köre utáni box-szintű utómunka: a box-upgrade kihagyott ágenseinek befejezése
(upgrade_retry), utána a kiadás-lemaradás riasztása (release_lag_alert). Egyik hibája sem
állíthatja meg a reconcile-t: naplósor lesz belőle."""
from __future__ import annotations
import time
from pathlib import Path


def _budget(now: float):
    from fleet import reconcile

    def may_restart(e: dict) -> bool:
        st = reconcile.load_state(e["agent"])
        return st is not reconcile.CORRUPT and not st.get("quarantined") and reconcile.budget_left(st, now) > 0

    def restarted(e: dict) -> None:
        st = reconcile.load_state(e["agent"])
        if st is not reconcile.CORRUPT:
            st.setdefault("restarts", []).append(now)
            reconcile.save_state(e["agent"], st)
    return may_restart, restarted


def sweep(now: float | None = None, home: Path | None = None) -> list[str]:
    try:
        return _sweep(now, home)
    except Exception as e:  # noqa: BLE001 — registry-, host-hiba: a reconcile menjen tovább
        return [f"box-utómunka: hiba ({type(e).__name__})"]


def _sweep(now: float | None, home: Path | None) -> list[str]:
    from fleet import alerts, reconcile, release_lag_alert, upgrade_retry
    from fleet.box_ctx import Ctx
    from fleet.registry import agents_for_host, load_agents, local_host
    now, home = now or time.time(), home or Path.home()
    lines: list[str] = []
    host = local_host()
    if host is None:
        return lines
    agents = agents_for_host(host, load_agents())
    env = reconcile._env_paths(agents[0]) if agents else None
    try:
        may_restart, restarted = _budget(now)
        upgrade_retry.retry(home, agents, now=now, log=lines.append,
                            make_ctx=lambda tag: Ctx(home=home, tag=tag, say=lines.append),
                            may_restart=may_restart, restarted=restarted,
                            notify=lambda k, t: alerts.alert(k, t, agent_env_file=env, now=now))
    except Exception as e:  # noqa: BLE001
        lines.append(f"frissítés-befejezés: hiba ({type(e).__name__}: {e})")
    try:
        release_lag_alert.run(host, home=home, now=now, log=lines.append, env=env)
    except Exception as e:  # noqa: BLE001
        lines.append(f"kiadás-lemaradás: hiba ({type(e).__name__})")
    return lines
