"""Fail-closed: egy ismert boxon az üres vagy olvashatatlan registry nem „minden ágens zöld".

    problem() -> str | None   a piros sor, ha a host ismert, de a registry nem ad rá ágenst

Az essentials-próba a registry ágenseit méri. Régen a registry hiánya vagy hibája üres listát adott,
és az üres lista nem-blokkoló volt: épp egy titok-kapu telepítésekor vagy egy új leltárnál, amikor a
próbának meg kellene állítania a változást, átengedte. Nem ismert gépen (pl. egy fejlesztői Mac,
FLEET_HOST és ~/.config/fleet/host nélkül) nincs mit számon kérni: ott marad az üres lista.
"""
from __future__ import annotations


def problem() -> str | None:
    """Ismert hoston (FLEET_HOST / ~/.config/fleet/host / boxes.json) üres vagy olvashatatlan registry."""
    from fleet.registry import agents_for_host, local_host
    try:
        host = local_host()
    except Exception:  # noqa: BLE001 - a box nem azonosítható: nem ismert host, nincs mit számon kérni
        return None
    if not host:
        return None
    try:
        if agents_for_host(host):
            return None
        why = "üres (egy ágens sincs erre a hostra)"
    except Exception as e:  # noqa: BLE001
        why = f"olvashatatlan ({type(e).__name__})"
    return (f"a registry ezen a boxon ({host}) {why}: az essentials-próba egy ágenst sem tud mérni, "
            "ezért piros (fail-closed) — `fleet validate`, `fleet roster`")
