"""A reconcile systemctl-hívásai, időkorláttal.

Egy beragadó `systemctl --user` (lógó D-Bus, haldokló user-manager) időkorlát nélkül
az egész reconcile-kört megakasztotta: a zárat tartotta, a következő timer-futások
kimaradtak, és egyik ágensre sem jutott ellenőrzés. Az időtúllépés ugyanúgy végződik,
mint egy bukott hívás: a `sysctl` nem-nulla kódot ad (124), az `unit_active` None-t
(„nem mérhető”, a reconcile ilyenkor nem nyúl az ágenshez).
"""
from __future__ import annotations
import subprocess

#: restart/stop/enable: a systemd a stopra alapból 90 s-ot vár (TimeoutStopSec), ezért több
ACTION_TIMEOUT_S = 150
#: is-active: azonnali válasz; ha ennyi alatt sincs, a systemd nem mérhető
QUERY_TIMEOUT_S = 20


def sysctl(*args: str) -> int:
    try:
        return subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True,
                              timeout=ACTION_TIMEOUT_S).returncode
    except subprocess.TimeoutExpired:
        return 124
    except OSError:
        return 1


def unit_active(unit: str) -> bool | None:
    try:
        r = subprocess.run(["systemctl", "--user", "is-active", unit], capture_output=True, text=True,
                           timeout=QUERY_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired):
        return None
    out = r.stdout.strip()
    if out in ("active", "activating", "reloading"):
        return True
    if out in ("inactive", "failed", "deactivating"):
        return False
    return None   # ismeretlen válasz: nem mérhető (nem „fut”, nem „áll”)
