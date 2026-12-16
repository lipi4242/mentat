"""`fleet bridge install|rollback|status` — a Telegram-híd parancsai (a cli.py-ból mozgatva, bridge.py mellé)."""
from __future__ import annotations

from fleet import registry as reg
from fleet.cli_util import _entry_or_die, _print


def cmd_bridge_install(a) -> int:
    from fleet.bridge import install_bridge
    _print(install_bridge(_entry_or_die(a.agent)))
    return 0


def cmd_bridge_rollback(a) -> int:
    from fleet.bridge import rollback_bridge
    try:
        r = rollback_bridge(_entry_or_die(a.agent))
    except RuntimeError as e:
        print(f"hiba: {e}")
        return 1
    _print(r)
    if r["start_rc"] != 0:
        print(f"FIGYELEM: a {r['unit']} start nem sikerult (rc={r['start_rc']}) — a hid NEM fut!")
        return 1
    return 0


def cmd_bridge_status(_a) -> int:
    from fleet.bridge import bridge_status
    host = reg.local_host()
    for r in bridge_status(reg.agents_for_host(host)):
        flag = "DRIFT" if r["drift"] else "ok"
        print(f"{r['agent']:24} telepítve={r['installed'] or '-':8} repó={r['current']:8} {flag}")
        if r["changed"]:
            more = " ..." if len(r["changed"]) > 5 else ""
            print(f"  eltér: {', '.join(r['changed'][:5])}{more}")
    return 0


def add_parser(sub) -> None:
    b = sub.add_parser("bridge", help="Telegram-híd"); bs = b.add_subparsers(dest="sub", required=True)
    x = bs.add_parser("install", help="a híd telepítése (vagy frissítése) az ágens mellé")
    x.add_argument("agent"); x.set_defaults(fn=cmd_bridge_install)
    x = bs.add_parser("rollback", help="vissza az előző híd-változatra, és a híd újraindítása")
    x.add_argument("agent"); x.set_defaults(fn=cmd_bridge_rollback)
    bs.add_parser("status", help="a box hídjai: telepített és repóbeli változat, eltérés (DRIFT)") \
        .set_defaults(fn=cmd_bridge_status)
