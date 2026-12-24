#!/usr/bin/env python3
"""Which optional parts are worth offering to this USER now, from what is on this computer.

    python3 -I .mentat/bin/mentat_offers.py --lang hu|en [--first] [--repo .]
    python3 -I .mentat/bin/mentat_offers.py --no home,google.calendar     # the USER said no

    OFFER <part>  <what it gives>       fits this computer and is not on: ask (optional-parts.md)
    ON    <part>  <what it gives>       on: bring it to this release (optional-parts.md)

--first (a first install) offers only what is useful on day one. A no is kept in
.mentat/offers.json and the part is not offered again; no answer, or "later", is asked at the next
upgrade. Nothing is switched on here. A fleet agent on a server gets no offer: its owner decides.
"""
import argparse
import json
import os
import pathlib
import shutil
import sys
for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: a pipe is the ANSI code page, not UTF-8
    getattr(_s, "reconfigure", lambda **k: None)(encoding="utf-8", errors="replace")

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mentat_caps_index as idx  # noqa: E402
import mentat_caps_probe as probe  # noqa: E402

PROGRAMS = ("claude", "codex", "pi", "opencode")
FIRST = ("home", "guard.harness")
REFRESH = ("home", "guard.harness", "board")  # their files come from the Mentat copy, not from this folder


def _count(names, which):
    return sum(bool(which(n)) for n in names)


def fits(part, on, windows, which):
    """Only what can work here, and only when there is something for it to do."""
    if part == "guard.harness":
        return not windows and _count(("pi", "opencode"), which) > 0  # there they would block every call
    if part == "board":
        return _count(PROGRAMS, which) > 1
    if part == "engine.schedule":
        return on("engine.core") and not windows
    return True


PARTS = ("home", "guard.harness", "board", "engine.core", "engine.schedule", "admin", "google.calendar")


def refused(root):
    try:
        got = json.loads((root / ".mentat" / "offers.json").read_text(encoding="utf-8"))["no"]
        return {p for p in got if p in PARTS}
    except (OSError, ValueError, KeyError, TypeError):
        return set()


def refuse(root, parts):
    path = root / ".mentat" / "offers.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps({"no": sorted(refused(root) | set(parts))}) + "\n").encode("utf-8"))


def lines(root, lang, first=False, windows=os.name == "nt", which=shutil.which):
    entries = idx.catalog()
    prober, caps = probe.Prober(root, entries), {e["id"]: e for e in entries}

    def on(part):
        return prober.state(part)["availability"] in ("on", "degraded")
    if on("fleet"):
        return ["NONE  a fleet agent on a server: its owner decides there"]
    no, out = refused(root), []
    for part in PARTS:
        if on(part):
            word = "ON   " if part in REFRESH else None
        else:
            word = "OFFER" if part not in no and (part in FIRST or not first) and fits(part, on, windows, which) else None
        if word:
            out.append("%s %s  %s" % (word, part, caps[part].get("user_summary", caps[part]["summary"])[lang]))
    return out or ["NONE  nothing to offer"]


def main(argv=None):
    p = argparse.ArgumentParser(prog="mentat_offers.py")
    p.add_argument("--lang", choices=["hu", "en"], default="en")
    p.add_argument("--first", action="store_true")
    p.add_argument("--no", metavar="PART[,PART]", type=lambda s: [x.strip() for x in s.split(",")])
    p.add_argument("--repo", default=".")
    a = p.parse_args(argv)
    root = pathlib.Path(a.repo).resolve()
    if a.no:
        unknown = [x for x in a.no if x not in PARTS]
        if unknown:
            p.error("not a part: %s (one of %s)" % (", ".join(unknown), ", ".join(PARTS)))
        refuse(root, a.no)
        print("kept: not offered again: " + ", ".join(sorted(refused(root))))
        return 0
    print("\n".join(lines(root, a.lang, a.first)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
