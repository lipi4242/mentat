"""Amit a gazda a telefonján kap, ha egy ágenssel baj van. Az első mondat: mi nem működik, vagy mi a lépés.

A lépés mindig egy mondat, amit a gazda egy munkamenetének ír be: parancsot nem kell futtatnia.
A mérés részletei (409, RC, postcheck, pid) a naplóban vannak, nem itt.
"""
from __future__ import annotations

ASK = "Írd be egy munkamenetednek a saját gépeden: „%s”"
LOW = ASK.replace("Írd", "írd")


def budget(a: str, n: int) -> str:
    return (f"🔴 {a} áll. Egy óra alatt {n} újraindítás után is leállt, többször nem próbálom. "
            + ASK % f"Nézd meg, miért áll {a}: fleet doctor {a}")


def bridge(a: str, n: int) -> str:
    return (f"🔴 {a} nem kapja meg a Telegram-üzeneteidet, a kapcsolat {n} újraindítása sem segített. "
            "Valószínűleg egy másik gépen is fut, és az veszi át őket. "
            + ASK % f"Keresd meg, hol fut még {a}, és állítsd le ott: fleet doctor {a}")


def remote(a: str) -> str:
    return (f"⚠️ {a} fut, de a Claude alkalmazásból most nem éred el. Egy újraindítás rendbe teszi. "
            + ASK % f"Indítsd újra {a} ágenst, ha épp nem dolgozik: fleet doctor {a} --fix")


def memory(a: str, mb: int, limit: int) -> str:
    return (f"⚠️ {a} sok memóriát használ: {mb} MB, a jelzés határa {limit} MB. Most még fut. Ha lassú vagy le-leáll, "
            + LOW % f"Indítsd újra {a} ágenst, ha épp nem dolgozik: fleet doctor {a} --fix")


def silence(a: str, hours: int, minutes: int) -> str:
    return (f"⚠️ {a} {hours} órája nem végzi az ütemezett munkáját, pedig {minutes} percenként kellene. A programja fut. "
            + ASK % f"Nézd meg, miért hallgat {a}: fleet doctor {a}")


def quarantine(a: str, n: int) -> str:
    return (f"🔴 {a} {n} újraindítás után sem jött rendbe, ezért nem nyúlok hozzá, amíg valaki meg nem nézi. "
            + ASK % f"Nézd meg, mi a baja {a} ágensnek, javítsd ki, utána: fleet unquarantine {a}")


def twice(a: str, home: str, here: str) -> str:
    return (f"⚠️ {a} két gépen is fut, ezért duplán válaszolhat. Itt kellene futnia: {home}. Itt is fut: {here}. "
            + ASK % f"Állítsd le {a} fölösleges példányát ezen a gépen: {here}")


def behind(host: str, days: int, tag: str | None, waiting: list[str]) -> str:
    parts = [f"📦 Régi Mentat fut ezen a gépen: {host}, {days} napja."]
    if not waiting:
        return " ".join(parts + ["A javítások addig nem érnek oda. " + ASK % (f"Frissítsd a Mentatot ezen a gépen: {host}" + (f", parancs: fleet box-upgrade --to {tag}" if tag else ""))])
    names = ", ".join(waiting)
    parts.append(f"A frissítés ezeknél még hátravan, mert épp dolgoztak: {names}. Magától befejeződik, amint ráérnek. Ha újra szólok, ")
    cmd = f"fleet box-upgrade --to {tag} " + " ".join(f"--only {n}" for n in waiting)
    return " ".join(parts).rstrip() + " " + LOW % f"Fejezd be a frissítést ezen a gépen: {host}, parancs: {cmd}"


def current(host: str) -> str:
    return f"✅ {host}: minden ágens az új Mentaton fut. Nincs vele dolgod."


def upgrade_failed(a: str, tag: str) -> str:
    return (f"⚠️ {a} frissítése nem fejeződött be, másodszorra sem. "
            + ASK % f"Nézd meg, miért nem frissült {a}: fleet box-upgrade --to {tag} --only {a}")


def rolled_back(a: str) -> str:
    return (f"⚠️ {a} telepítése nem sikerült, ezért visszatettem a korábbi beállítását. "
            + ASK % f"Nézd meg, miért nem sikerült {a} telepítése, és jól fut-e most: fleet doctor {a}")


def bad_settings(host: str, names: list[str], files: list[str]) -> str:
    who, which = ", ".join(names), ", ".join(files) or "a beállításfájl"
    return (f"⚠️ Hibás egy beállításfájl ezen a gépen: {host} ({which}). Amíg nincs kijavítva, az új beállítás nem él itt: {who}. "
            + ASK % f"Javítsd ki a hibás beállításfájlt ezen a gépen: {host}, fájl: {which}, ezek használják: {who}")
