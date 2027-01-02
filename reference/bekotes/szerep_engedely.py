#!/usr/bin/env python3
"""The consent list: paths outside the working folder the USER approved (.mentat/engedelyek.json).

Written by the guard's PostToolUse hook, after a call the PreToolUse hook answered with "ask"
actually ran, i.e. after the USER approved it in Claude Code, and by szerep_kerelem.py, after the
USER's own message with its code. The agent cannot write it: the guard denies every
Edit/Write/Bash touch of the file.

    python3 .mentat/bin/bekotes/szerep_engedely.py lista     show the approved paths
"""
import datetime
import hashlib
import json
import os
import pathlib
import sys
for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: a pipe is the ANSI code page, not UTF-8
    getattr(_s, "reconfigure", lambda **k: None)(encoding="utf-8", errors="replace")

LIST = ".mentat/engedelyek.json"
ASKED = ".mentat/naplo/kerdezve.json"  # the calls answered with "ask" that have not run yet


def _read(root):
    try:
        data = json.loads((pathlib.Path(root) / LIST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    items = data.get("engedelyek") if isinstance(data, dict) else None
    return [e for e in items if isinstance(e, dict) and isinstance(e.get("ut"), str)] if isinstance(items, list) else []


def load(root):
    return _read(root)


def record(root, items, tool, sid=None, who="FELHASZNÁLÓ (Claude Code jóváhagyás)"):
    """items: [(path, op, folder_sweep)]; a folder sweep is kept for this session only. A folder that
    is no sweep (szerep_kerelem) is open with everything in it: "mappa"."""
    entries = _read(root)
    have = {(e["ut"], e.get("muvelet"), e.get("session")) for e in entries}
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    for path, op, sweep in items:
        key = (path, op, sid if sweep else None)
        if key not in have:
            have.add(key)
            e = {"ut": path, "muvelet": op, "session": key[2], "eszkoz": tool, "ido": now,
                 "ki": who}
            if not sweep and os.path.isdir(path):
                e["mappa"] = True
            try:  # the file's identity, not its spelling (case-sensitive disks, renames)
                st = os.stat(path)
                e.update(dev=st.st_dev, ino=st.st_ino)
            except OSError:
                pass
            entries.append(e)
    _write(root, entries)


def _call_id(data):
    """This one call: its id in its session; without one (an older Claude Code), the tool and its input."""
    last = ("tool_use_id",) if data.get("tool_use_id") else ("tool_name", "tool_input")
    keys = [data.get(k) for k in ("session_id",) + last]
    return hashlib.sha256(json.dumps(keys, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def _asked(root):
    try:
        got = json.loads((pathlib.Path(root) / ASKED).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [x for x in got if isinstance(x, str)] if isinstance(got, list) else []


def asked(root, data):
    """Remember that the USER is being asked about this call."""
    _write_asked(root, [*_asked(root), _call_id(data)][-200:])


def was_asked(root, data):
    """Was the USER asked about this very call? Good for one use."""
    ids, this = _asked(root), _call_id(data)
    if this not in ids:
        return False
    _write_asked(root, [x for x in ids if x != this])
    return True


def _write_asked(root, ids):
    path = pathlib.Path(root) / ASKED
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(json.dumps(ids).encode("utf-8"))


def forget(root, paths):
    """Drop every approval of these exact paths -> how many."""
    entries = _read(root)
    keep = [e for e in entries if e["ut"] not in paths]
    if len(keep) < len(entries):
        _write(root, keep)
    return len(entries) - len(keep)


def _write(root, entries):
    path = pathlib.Path(root) / LIST
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps({"engedelyek": entries}, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] != ["lista"]:
        print("használat: szerep_engedely.py lista", file=sys.stderr)
        return 2
    print("\n".join("%s  %s%s (%s)" % (e["ut"], e.get("muvelet"), " — csak ez a session" if e.get("session") else "",
                                         e.get("ido")) for e in _read(".")) or "(üres)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
