#!/usr/bin/env python3
"""Lasting access to a place outside the agent's folder, on the USER's own reply (their channel too).

    szerep_kerelem.py ker PATH … [--ir] [--miert "<why>"]   print what to ask the USER, with a 4-digit code
    szerep_kerelem.py ad ID                                  after their reply with the code: it is open
    szerep_kerelem.py vissza PATH …                          close it again (on the USER's word)

A headless agent (Telegram, an always-on box) has no approval window. `ad` counts only when a USER
message recorded AFTER the request (szerep_prompt.py) holds the code; a code works once, for a day.
A folder opens with everything in it, reading only unless --ir (then reading and writing). Never: a
home folder or what is above it, a shared temp folder, or a folder of settings and keys (~/.ssh,
~/.config, ~/.claude …): there only a file, by name. Secrets, sending and deletes stay gated inside
an open folder too. Exit: 0 ok, 1 not (yet), 2 usage.
"""
import argparse
import hashlib
import json
import os
import pathlib
import re
import secrets
import sys
import time
for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: a pipe is the ANSI code page, not UTF-8
    getattr(_s, "reconfigure", lambda **k: None)(encoding="utf-8", errors="replace")

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import szerep_engedely as engedely  # noqa: E402
import szerep_kint as kint  # noqa: E402
from szerep_szoveg import lang  # noqa: E402

STATE = os.path.join(".mentat", "state", "access")
SAID = os.path.join(".mentat", "state", "user-said")
FRESH_HOURS, MOST = 24, 12
SYSTEM = {"/etc", "/private/etc"}
YES = set("ok oké oke okay okey okés oksi igen ja jaja aha jó jo rendben van mehet persze legyen köszi köszönöm a az itt kód kérlek "
          "nyisd meg engedélyezem jóváhagyom szia szuper yes yep sure fine please thanks go ahead code the is all right alright "
          "that s sounds good approved do it my reply hi".split())
T = {"hu": {"ask": "Ezekhez kérek tartós hozzáférést a saját mappámon kívül:", "olvas": "olvasás és az ottani parancsok futtatása",
            "ir": "olvasás és írás", "mappa": "az egész mappa", "why": "Miért", "reply": "Ha rendben van, válaszolj ezzel: %s"},
     "en": {"ask": "I am asking for lasting access to these places outside my own folder:", "olvas": "reading, and running the commands there",
            "ir": "reading and writing", "mappa": "the whole folder", "why": "Why", "reply": "If that is all right, reply with: %s"}}


def refused(path):
    """Why this place cannot be opened, or None."""
    if kint.is_root(path):
        return "a home, a shared temp or a config folder is never opened whole"
    rel = os.path.relpath(kint.exact(path), kint.exact("~"))
    if rel.startswith(".") and not rel.startswith("..") and not os.path.isfile(kint.exact(path)):
        return "a hidden folder in the home (settings, keys, memories) is opened only file by file"
    if not os.path.isdir(kint.exact(path)):
        return None
    if rel.split(os.sep)[0].lower() == "library" and not (len(pathlib.Path(rel).parts) > 2 and
                                                           pathlib.Path(rel).parts[1].lower() in ("cloudstorage", "mobile documents")):
        return "the Library folder (keys, app data) is opened only file by file; a cloud drive's own folder can be"
    if len(pathlib.Path(kint.exact(path)).parts) < 3 or any(kint.under(kint.exact(path), kint.exact(s)) for s in SYSTEM):
        return "a system folder is opened only file by file"
    return None


def code_of(r):
    """The 4 digits stand for exactly these places and this right: a changed request has another code."""
    body = json.dumps([r["items"], r["muvelet"], r["at"], r["so"]], sort_keys=True)
    return "%04d" % (int(hashlib.sha256(body.encode("utf-8")).hexdigest(), 16) % 10000)


def request(root, paths, op, why):
    places = list(dict.fromkeys(kint.exact(os.path.join(str(root), os.path.expanduser(p))) for p in paths))
    bad = [(p, refused(p)) for p in places if refused(p)]
    if bad or len(places) > MOST:
        print("\n".join("REFUSED %s — %s" % b for b in bad) or "REFUSED more than %d places in one request" % MOST)
        return 1
    rid, items = secrets.token_hex(3), [{"ut": p, "mappa": os.path.isdir(p)} for p in places]
    r = {"items": items, "muvelet": op, "at": time.time(), "so": secrets.token_hex(8)}
    out = pathlib.Path(root, STATE, rid + ".json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(json.dumps(r).encode("utf-8"))
    t = T[lang(root)]
    print("Send this to the USER on their channel, word for word:\n\n" + t["ask"])
    print("\n".join("- %s%s: %s" % (i["ut"], " (%s)" % t["mappa"] if i["mappa"] else "", t[op]) for i in items))
    print(("%s: %s\n" % (t["why"], why) if why else "") + t["reply"] % code_of(r))
    print("\nThen wait for the reply; after it: python3 .mentat/bin/bekotes/szerep_kerelem.py ad %s" % rid)
    return 0


def said_after(root, code, since):
    """A USER message after the request that is the code, alone or with a plain yes ("no, not 6020" is none)."""
    for f in pathlib.Path(root, SAID).glob("*.jsonl"):
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                e = json.loads(line)
                if float(e.get("at") or 0) > since:
                    text = str(e.get("text") or "").lower()
                    words = re.findall(r"\w+", text)
                    if code in words and "?" not in text and all(w in YES or re.fullmatch(r"\d{4}", w) for w in words):
                        return True
            except (ValueError, TypeError, AttributeError):
                continue
    return False


def grant(root, rid):
    path = pathlib.Path(root, STATE, re.sub(r"[^0-9a-f]", "", rid) + ".json")
    try:
        r = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print("NOT OPEN: no such request (a used one is gone); ask again with `ker`")
        return 1
    if time.time() - r["at"] > FRESH_HOURS * 3600 or not said_after(root, code_of(r), r["at"]):
        print("NOT OPEN: no USER reply that is just the code (or the code and a yes) since the request, or it is older than "
              "%d hours. If they wrote more, ask them for the code alone" % FRESH_HOURS)
        return 1
    if any(refused(i["ut"]) or os.path.isdir(i["ut"]) != i["mappa"] for i in r["items"]):
        print("NOT OPEN: a place changed since the question (a file or nothing became a folder, or the reverse); ask again")
        return 1
    ops = ("olvas", "ir") if r["muvelet"] == "ir" else ("olvas",)
    engedely.record(root, [(i["ut"], op, False) for i in r["items"] for op in ops], "szerep_kerelem",
                    who="FELHASZNÁLÓ (kód a saját üzenetében)")
    path.unlink()
    print("OPEN: " + ", ".join(i["ut"] for i in r["items"]))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="szerep_kerelem.py")
    p.add_argument("cmd", choices=["ker", "ad", "vissza"])
    p.add_argument("what", nargs="+")
    p.add_argument("--repo", default=".")
    p.add_argument("--ir", action="store_true")
    p.add_argument("--miert", default="")
    a = p.parse_args(argv)
    if a.cmd == "ker":
        return request(a.repo, a.what, "ir" if a.ir else "olvas", a.miert.strip())
    if a.cmd == "ad":
        return grant(a.repo, a.what[0])
    n = engedely.forget(a.repo, {kint.exact(os.path.join(a.repo, os.path.expanduser(x))) for x in a.what})
    print("CLOSED %d" % n if n else "nothing was open at that path (see szerep_engedely.py lista)")
    return 0 if n else 1


if __name__ == "__main__":
    sys.exit(main())
