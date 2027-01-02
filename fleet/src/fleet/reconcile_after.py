"""Ami a reconcile teljes, cselekvő köre UTÁN fut: képességfa (naponta), a box-upgrade kihagyott
ágenseinek befejezése és a kiadás-lemaradás riasztása, az alapfunkció-próba.

Külön modul, mert két belépő hívja: a `fleet reconcile` (cli.cmd_reconcile, ezt futtatja a timer) és a
`python -m fleet.reconcile`. 0.9.3-ig csak a második hívta, így a timeren ezek közül egyik sem futott.
Egyik lépés hibája sem állíthatja meg a többit."""
from __future__ import annotations


def run(rep: dict, *, whole: bool) -> None:
    """whole: teljes kör (nem --fast, nem egyetlen ágensre kért)."""
    if rep["mode"] != "ACT" or not whole:
        return
    try:  # the capability tree, once a day; it never disturbs the reconcile
        from fleet import capabilities
        if capabilities.collect_if_due():
            print("képességfa: begyűjtve")
    except Exception as e:  # noqa: BLE001
        print("képességfa: a begyűjtés hibája (%s)" % type(e).__name__)
    from fleet import box_followup   # a kihagyott frissítés befejezése + a lemaradás-riasztás
    for line in box_followup.sweep():
        print(line)
    try:  # 11-07: alapfunkció-próba ágensenként, jelentés a központi flotta-ellenőrzésnek
        from fleet import kepesseg_riaszt
        for line in kepesseg_riaszt.sweep():
            print(line)
    except Exception as e:  # noqa: BLE001
        print("képesség-próba: hiba (%s)" % type(e).__name__)
