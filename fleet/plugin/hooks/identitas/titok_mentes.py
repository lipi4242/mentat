"""A leltár `nem_titok` sorai a kapu szemével (12-17): egy név szerint gyanús, de bizonyítottan nem
titkos fájl (pl. egy csak dátumot tartalmazó napi jelzőfájl) olvasható.

    parse(rows)        a leltár `nem_titok` soraiból {realpath: (dev, ino, méret, ctime_ns)}
    free(entries, p)   a `p` pontosan az a fájl-e, amit a leltár nem-titoknak vett fel

A sort a `fleet secrets scan` írja, csak a repó PR-ral átnézett `nem-titok.txt`-je alapján, és csak
akkor, ha a fájl tartalma ott és akkor nem titok-alakú (fleet/src/fleet/titok_jelolt.py). A kapu
tartalmat most sem olvas: a fájlt a dev+inode, a méret és a ctime azonosítja — bármely írás (a
helyben, azonos méretben ráírt kulcs is) a ctime-ot átállítja, és az az ágens kezéből nem
visszaállítható (Codex 12-17). Átírás után újra kell a `fleet secrets scan`, ami a tartalmat újra
ellenőrzi. Symlink, nem szabályos fájl, 4 KiB fölött, vagy erős kulcsfájl-név (.env, *.pem, id_*,
credentials) esetén a jelölés nem él.
"""
import os
import stat

MAX_SIZE = 4096


def parse(rows):
    out = {}
    for r in rows or ():
        if isinstance(r, dict) and isinstance(r.get("path"), str) and None not in (r.get("dev"), r.get("ino"),
                                                                                       r.get("size"), r.get("ctime_ns")):
            out[r["path"]] = (r["dev"], r["ino"], r["size"], r["ctime_ns"])
    return out


def free(entries, p, strong):
    """`strong(név)`: erős kulcsfájl-név-e (titok_minta.STRONG) — azt jelölés sem szabadíthatja fel."""
    if not entries or p not in entries or strong(os.path.basename(p)):
        return False
    try:
        st = os.lstat(p)
    except OSError:
        return False
    return stat.S_ISREG(st.st_mode) and st.st_size <= MAX_SIZE and (st.st_dev, st.st_ino, st.st_size, st.st_ctime_ns) == entries[p]
