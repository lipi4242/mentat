"""The product blocks of AGENTS.md at an upgrade: refresh the ones there, add the missing, check the result.

Text between `<!-- mentat:managed:start ID -->` and `<!-- mentat:managed:end ID -->` belongs to
the product (the file itself says so); everything outside the markers is the USER's and is
never touched. refreshed(text, lang, base) -> (new text, [changed ids]) replaces each complete
block with this release's template; a block with a missing or doubled marker is left alone and
reported, the missing blocks are appended by mentat_scaffold (append_blocks).
"""
import os
import pathlib
import re
import shutil
import subprocess
import sys

from mentat_scaffold_check import rooted

HERE = pathlib.Path(__file__).resolve().parent


def template_blocks(lang, base, root=None):
    tpl = (HERE / ("scaffold-agents.%s.md" % lang)).read_text(encoding="utf-8")
    base = base if base.endswith("/") else base + "/"
    out = {}
    for m in re.finditer(r"<!-- mentat:managed:start ([a-z-]+) -->.*?<!-- mentat:managed:end \1 -->", tpl, re.S):
        out[m.group(1)] = rooted(m.group(0), lang, root).replace("{BASE}", base).replace("{LANG}", lang)
    return out


def refreshed(text, lang, base, root=None):
    """(text, changed, broken): broken = ids whose markers are not exactly one start + one end."""
    changed, broken = [], []
    for bid, block in template_blocks(lang, base, root).items():
        start, end = "<!-- mentat:managed:start %s -->" % bid, "<!-- mentat:managed:end %s -->" % bid
        n_start, n_end = text.count(start), text.count(end)
        if n_start == n_end == 0:
            continue
        if n_start != 1 or n_end != 1 or text.index(start) > text.index(end):
            broken.append(bid)
            continue
        a, b = text.index(start), text.index(end) + len(end)
        if text[a:b] != block:
            text = text[:a] + block + text[b:]
            changed.append(bid)
    return text, changed, broken


def ahead(root):
    """What the safety guard would stop of the agent's own recent steps: known before the USER's yes."""
    tool = next((d / "szerep_proba.py" for d in (HERE / "bekotes", HERE.parent / "bekotes")
                 if (d / "szerep_proba.py").is_file()), None)
    try:
        r = tool and subprocess.run([sys.executable, "-I", str(tool), "--repo", str(root)], capture_output=True,
                                    text=True, timeout=120, encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        r = None
    if not r or r.returncode:
        return ["GUARD the rehearsal did not run: ask it after the upgrade (szerep_proba.py)"]
    return ["GUARD " + x for x in r.stdout.splitlines() if not x.startswith("ASK ")]  # asked for once it is in


GONE = re.compile(r"MISSING (?!managed block)")  # a half block is in the plan already ("fix it by hand")


def check(root, lang, a):
    r = subprocess.run([sys.executable, str(HERE / "mentat_scaffold.py"), "--lang", lang, "--repo", str(root),
                        "--check"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = r.stdout.strip().splitlines() or ["?"]
    out = ["CHECK skeleton: " + next((x for x in lines if GONE.match(x)), lines[-1])]
    import mentat_init_os
    tz = mentat_init_os.ensure_tzdata(lang)  # Windows only: an older install never got it
    out += [tz] if tz else []
    if a.prove_question and shutil.which("claude"):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        p = subprocess.run(["claude", "-p", a.prove_question], cwd=root, env=env, capture_output=True, text=True,
                           timeout=180, encoding="utf-8", errors="replace")
        miss = [w for w in a.prove_expect if w.lower() not in p.stdout.lower()]
        out.append("CHECK fresh session: %s" % ("remembers %s" % ", ".join(a.prove_expect) if not miss and
                                                 p.returncode == 0 else "did NOT answer with %s" % ", ".join(miss)))
    return out
