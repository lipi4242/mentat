#!/usr/bin/env python3
"""Rehearsal: which of this agent's own recent steps would the guard stop? Nothing is run or written.

    szerep_proba.py [--sessions 3] [--repo .]

Reads the tool calls of the agent's last sessions (its own transcripts) and asks the guard about each:
the same checks as a live call, without the log. Prints counts and places, never a command's text.
Places outside the folder come with the one request that opens them (szerep_kerelem.py): an agent
that already works gets one question to its USER after an upgrade, not a refusal a day later.
Claude Code's memory folder (~/.claude/projects/*/memory) cannot be read after an upgrade, whatever the
USER answers (szerep_hook.NATIVE_DENY): its notes are counted, to be copied to the agent's notes before.
"""
import argparse
import collections
import glob
import json
import os
import pathlib
import re
import shlex
import sys
for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: a pipe is the ANSI code page, not UTF-8
    getattr(_s, "reconfigure", lambda **k: None)(encoding="utf-8", errors="replace")

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import szerep_kapu as kapu  # noqa: E402
import szerep_kint as kint  # noqa: E402
from szerep_engedely import load  # noqa: E402
from szerep_kerelem import refused  # noqa: E402
from szerep_szoveg import kind  # noqa: E402

TEMP = tuple(p + "/" for p in kint.SHARED[:2])
OWN_TEMP = re.compile(r"/claude-\d+/s/\d+/scratchpad(/|$)")  # a past session's own scratch: open for it when it ran
BRIDGE = re.compile(r"/\.config/[^/]+/sub-etha/")  # a fleet agent's own one is open (szerep_kint, .claude/fleet.json)
MOST_CALLS = 3000
PARTLY = ": a part of it is open already; ask for more only if the work needs it"


def own(root, *what):
    """The files Claude Code keeps for this folder: transcripts, or the memory notes."""
    base = os.path.expanduser(os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude")
    slugs = {re.sub(r"[^A-Za-z0-9]", "-", f) for f in kint.forms(root)}
    return sorted((f for s in slugs for f in glob.glob(os.path.join(base, "projects", s, *what))), key=os.path.getmtime)


def calls(root, sessions):
    """[(session id, cwd, tool, input)], each different call once, newest sessions."""
    files = own(root, "*.jsonl")
    out, seen = [], set()
    for f in files[-sessions:]:
        with open(f, encoding="utf-8", errors="replace") as h:
            for line in h:
                if '"tool_use"' not in line:
                    continue
                try:
                    d = json.loads(line)
                    parts = [c for c in d["message"]["content"] if c.get("type") == "tool_use" and isinstance(c.get("input"), dict)]
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
                for c in parts:
                    key = json.dumps([c.get("name"), c["input"]], sort_keys=True)
                    if key not in seen:
                        seen.add(key)
                        out.append((os.path.basename(f)[:-6], d.get("cwd") or str(root), str(c.get("name")), c["input"]))
    return out[-MOST_CALLS:]


def opened(root):  # the places the USER opened for good
    return [pathlib.Path(kint.exact(e["ut"])) for e in load(root) if not e.get("session")]


def partly(spot, given):  # the USER chose a narrower place in it: the whole is not asked for again
    return any(pathlib.Path(spot) in g.parents for g in given)


def place(path, given=()):
    """What to ask for: the repo the path is in, else its own folder, else the file."""
    p = pathlib.Path(kint.exact(path))
    for d in (p, *p.parents):
        if (d / ".git").exists() and not refused(str(d)) and not partly(d, given):
            return str(d)
    folder = p if p.is_dir() else p.parent
    return str(p) if refused(str(folder)) else str(folder)


def temporary(path):
    return (kint.exact(path) + "/").startswith(TEMP)


def closed(path):
    """A memory note Claude Code itself refuses to read (NATIVE_DENY): no request opens it."""
    home = re.escape(os.path.expanduser("~/.claude").replace(os.sep, "/"))
    return bool(re.match(home + r"/projects/[^/]+/memory(/|$)", str(path).replace(os.sep, "/")))


def rehearse(root, todo):
    """(stopped calls, kind -> count, place -> [count, writes?], calls with only paths nobody can open)"""
    stopped, kinds, places, loose = 0, collections.Counter(), {}, 0
    given = opened(root)
    for sid, cwd, tool, inp in todo:
        try:
            k = kapu.dangerous(root, tool, inp, cwd)
            out = [(p, op) for p, op, ok in kint.outside(root, tool, inp, cwd, sid) if not ok and not OWN_TEMP.search(p)]
            memory = any(op == "olvas" and closed(p) for p, op in kint.paths(tool, inp, cwd))
        except Exception:  # noqa: BLE001 (one odd old call must not end the rehearsal)
            continue
        stopped += bool(k or out or memory)
        kinds.update(k)
        asked = {(place(p, given) if os.path.lexists(p) else kint.exact(p), op) for p, op in out if not (temporary(p) or closed(p) or refused(p))}
        for spot, op in asked:
            got = places.setdefault(spot, [0, False])
            got[0], got[1] = got[0] + 1, got[1] or op == "ir"
        loose += bool(out and not asked)
    gone = [s for s in places if not os.path.lexists(s)]  # mistyped, or another computer's: nothing here to open
    return stopped, kinds, {s: v for s, v in places.items() if s not in gone}, loose + sum(places[s][0] for s in gone)


def main(argv=None):
    p = argparse.ArgumentParser(prog="szerep_proba.py")
    p.add_argument("--sessions", type=int, default=3)
    p.add_argument("--repo", default=".")
    a = p.parse_args(argv)
    root = pathlib.Path(a.repo).resolve()
    todo = calls(root, max(1, a.sessions))
    stopped, kinds, places, loose = rehearse(root, todo)
    print("REHEARSAL %d calls from the last sessions, %d would be stopped" % (len(todo), stopped))
    for k, n in kinds.most_common():
        print("STEP %d× %s" % (n, kind(root, k)))
    given = opened(root)
    bridge = [places.pop(s)[0] for s in list(places) if BRIDGE.search(s)]
    if bridge:
        print("BRIDGE %d× its Telegram bridge: .claude/fleet.json is missing or names another agent; without "
              "`fleet join` it cannot answer once the guard is in" % sum(bridge))
    for spot, (n, ir) in sorted(places.items(), key=lambda x: -x[1][0]):
        print("PLACE %d× %s (%s)%s" % (n, spot, "ir" if ir else "olvas", PARTLY if partly(spot, given) else ""))
    notes = [f for f in own(root, "memory", "*.md") if closed(f)]
    if notes:
        print("MEMORY %d notes in %s: cannot be read once the guard is in" % (len(notes), os.path.dirname(notes[0])))
    if loose:
        print("OTHER %d× only a temporary, missing or never-opened path (nothing to ask for)" % loose)
    for ir in (False, True):
        ask = [s for s, (_, w) in sorted(places.items()) if w == ir and not partly(s, given)]
        if ask:
            print("ASK python3 .mentat/bin/bekotes/szerep_kerelem.py ker %s%s --miert \"<why, in the USER's language>\""
                  % (" ".join(shlex.quote(s) for s in ask), " --ir" if ir else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
