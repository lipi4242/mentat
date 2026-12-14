"""A bukott `fleet install` visszaállítása — MINDEN kivételre ugyanaz az út.

Élesben: egy hiányos registry-bejegyzés KeyError-ja a régi, csak
StepFailed/OSError/ValueError-t fogó ágon kívül szállt el, és a félig írt
unit-fájlok a helyükön maradtak. Ezért a hívó `BaseException`-t fog, és ez a
függvény:
- a kivétel típusát is kiírja, ha nem a várt StepFailed;
- a diagnosztikát (journal, login, `claude -p`) csak Ctrl-C nélkül futtatja,
  és ha az maga bukik, a visszaállítás attól még lefut;
- a futó ágenshez csak akkor nyúl, ha mi állítottuk le.
"""
from __future__ import annotations

from fleet.txn import StepFailed, Txn


def describe(e: BaseException) -> str:
    if isinstance(e, StepFailed):
        return str(e)
    kind = f"váratlan hiba ({type(e).__name__})"
    return f"{kind}: {e}" if str(e) else kind


def undo_failed_install(res: dict, e: BaseException, t: Txn, entry: dict, *, run, was_active: bool,
                        did_restart: bool, diagnose) -> None:
    unit = entry["unit"]
    res["status"] = "failed"
    res["problems"].append(describe(e))
    if isinstance(e, Exception):   # Ctrl-C-nél nem várunk 45 s-ot egy `claude -p`-re
        try:
            problems, journal = diagnose()
            res["problems"] += problems
            res["journal"] = journal
        except Exception as d:   # noqa: BLE001 — diagnosztika-hiba ne vigye el a visszaállítást
            res["notes"].append(f"a diagnosztika nem futott le ({type(d).__name__}): {d}")
    res["notes"] += t.rollback()
    if was_active and not did_restart:
        # 11-07: egy hiányzó kézi unit-forrás (még írás előtt) a futó ágenst
        # feleslegesen újraindította, ~70 s híd nélkül. A régi processz itt
        # érintetlen; a visszaállított fájlokhoz elég a daemon-reload.
        run(["systemctl", "--user", "daemon-reload"])
        res["notes"].append("semmi nem indult újra: a futó ágens érintetlen")
    elif was_active:
        back = run(["systemctl", "--user", "restart", unit])
        res["notes"].append("az előző unit visszaállítva és újraindítva"
                            if back.returncode == 0 else
                            f"az előző unit visszaállítva, de az újraindítás bukott (kód {back.returncode})")
    else:
        run(["systemctl", "--user", "stop", unit])
        res["notes"].append("visszaállítva: az ágens nem fut (előtte sem futott)")
