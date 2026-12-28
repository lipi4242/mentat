#!/usr/bin/env python3
"""What is new since the version this agent had: the upgrade's report starts from this list.

    python3 -I .mentat/bin/mentat_news.py --from 0.7.0 --lang hu|en [--full] [--repo .]

Source: capability-log.json (the release's own list). Three groups, newest release first:
FOR YOU (something the USER notices), BEHIND THE SCENES (what helps the agent work well), and
NOT ON HERE (it belongs to a part that is not switched on in this folder or on this computer).
The newest release comes with its summaries, older ones as titles; --full gives every summary.
Reads only; the text is for the agent, which retells the interesting part in plain words.
"""
import argparse
import json
import pathlib
import re
import sys
for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: a pipe is the ANSI code page, not UTF-8
    getattr(_s, "reconfigure", lambda **k: None)(encoding="utf-8", errors="replace")

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mentat_caps_index as idx  # noqa: E402
import mentat_caps_probe as probe  # noqa: E402

GROUPS = ("user", "agent", "off")
HEAD = {"hu": {"user": "NEKED SZÓL", "agent": "A HÁTTÉRBEN SEGÍT", "off": "ITT NINCS BEKAPCSOLVA"},
        "en": {"user": "FOR YOU", "agent": "BEHIND THE SCENES", "off": "NOT ON HERE"}}


def log():
    # downloaded after the upgrade (the guard keeps .mentat/bin closed by then), beside the tool, release tree
    for p in (HERE.parent / "state" / "capability-log.json", HERE / "capability-log.json", HERE.parent.parent / "capability-log.json"):
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))["releases"]
    raise SystemExit("MENTAT-NEWS HIBA: no capability-log.json in .mentat/state: download it (optional-parts.md, part 1)")


def key(version):
    """0.8.3 -> (0, 8, 3); anything that is not a version ("pre-0.5", "?") is older than all of them."""
    return tuple(map(int, version.split("."))) if re.fullmatch(r"\d+(\.\d+)*", version) else ()


def group(change, caps, prober):
    """A part counts as on when the probe saw it, also if one of its prerequisites is missing."""
    mine = [caps[c["id"]] for c in change["capabilities"] if c["id"] in caps]
    here = [e for e in mine if "doc" in e["probe"] or prober.state(e["id"])["availability"] in ("on", "degraded")]
    if mine and not here:
        return "off"
    return "user" if any(e["audience"] == "user" for e in here) else "agent"


def news(releases, since, to, caps, prober):
    """[(version, change, group)], newest release first."""
    span = sorted((r for r in releases if key(since) < key(r["version"]) <= key(to)),
                  key=lambda r: key(r["version"]), reverse=True)
    return [(r["version"], c, group(c, caps, prober)) for r in span for c in r["changes"]]


def render(rows, since, to, lang, full):
    out = ["NEWS %s -> %s: %d" % (since, to, len(rows))]
    for g in GROUPS:
        mine = [(v, c) for v, c, where in rows if where == g]
        out += ["", HEAD[lang][g]] if mine else []
        for v, c in mine:
            more = " " + c["summary"][lang] if full or v == rows[0][0] else ""
            out.append("- %s: %s.%s" % (v, c["title"][lang], more))
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser(prog="mentat_news.py")
    p.add_argument("--from", dest="since", required=True, help="the version before the upgrade")
    p.add_argument("--lang", choices=["hu", "en"], default="en")
    p.add_argument("--full", action="store_true")
    p.add_argument("--repo", default=".")
    a = p.parse_args(argv)
    entries, to = idx.catalog(), idx.version()
    releases = log()
    if to not in [r["version"] for r in releases]:  # left here by an earlier upgrade
        raise SystemExit("MENTAT-NEWS HIBA: capability-log.json is older than %s: download it again (optional-parts.md, part 1)" % to)
    rows = news(releases, a.since, to, {e["id"]: e for e in entries}, probe.Prober(a.repo, entries))
    print(render(rows, a.since, to, a.lang, a.full))
    return 0


if __name__ == "__main__":
    sys.exit(main())
