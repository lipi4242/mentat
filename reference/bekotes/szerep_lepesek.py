"""The agent's own recent steps, from the transcripts Claude Code keeps for its folder (szerep_proba.py reads them)."""
import glob
import json
import os
import re

import szerep_kint as kint

MOST_CALLS = 3000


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
