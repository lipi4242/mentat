"""Nyitva van-e még a közös munka egy résztvevője, akkor is, ha épp nem ír a táblára.

A koordinátor minden parancsnál feljegyzi, melyik folyamatból jött. Ha az a folyamat él, a résztvevő nyitva van;
ez nem bizonyít előrehaladást, ezért külön mező (`open`), és a jelentett állapotot nem írja át.
"""
import sqlite3


def mark(db, view: dict) -> dict:
    try:
        from fleet import pair_process
    except ImportError:  # régebbi koordinátor: nincs feljegyzés, nem állítunk semmit
        return view
    rows = pair_process.table()
    for s in view["sessions"]:
        try:
            process = pair_process.recorded(db, s["id"]) if rows else None
        except sqlite3.Error:  # a feljegyzés hiánya nem viheti el a táblát
            return view
        if process:
            s["open"] = pair_process.alive(rows, process)
            s["pid"] = process["pid"] if s["open"] else None
    return view
