#!/usr/bin/env python3
"""Titok-kapu: PreToolUse hook, ami nem enged titkot a Claude-kontextusba (H5, 2026-10-29).

    titok_kapu.py --hook     JSON a stdin-en; tiltás esetén deny a stdout-on, különben semmi

Csak TILTHAT (és figyelmeztethet: `additionalContext`, titok_figy.py). Allow-t és ask-ot soha nem ad: a box headless, és egy engedélyező hook a
Claude Code saját engedélykérését is átugraná. Tilt, ha a hívás
- Read/Edit/Write/NotebookEdit-tel titokfájlt nyit (leltár: ~/.mentat/titkok/leltar.json,
  realpath vagy dev+inode; fájlnév-heurisztika; ~/.claude*/projects/ egésze, csak a saját projekt
  memory/*.md-je szabad),
- Grep-pel titokfájlban, átirat-mappában, ~/.config/<x>/-ben vagy a HOME egészében keres,
- Glob-bal kifejezetten titokfájlt nevez meg,
- Bash-ban olvas, másol, linkel vagy forrásként tölt be ilyet, vagy kiírja a környezetet
  (titok_olvas.py).
Titok-ügyben hibánál is tilt (onFailure: "block" mellett a saját kivételét is deny-ra fordítja).
Az ágens-határ (agens_hatar*.py) hibája viszont NEM zár ki minden ágenst minden eszközből: átenged,
és egy sort ír a ~/.mentat/titkok/hatar-hibak.log-ba (CISO Q5).
"""
import json
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bash_szavak  # noqa: E402
import titok_minta as M  # noqa: E402
import titok_figy  # noqa: E402
import titok_olvas  # noqa: E402
import titok_szuro  # noqa: E402
import titok_uzenet as U  # noqa: E402

FILE_TOOLS = {"Read": "file_path", "Edit": "file_path", "MultiEdit": "file_path", "Write": "file_path",
              "NotebookEdit": "notebook_path"}
deny = U.deny


def _titkok_dir():
    return os.path.join(M.home(), ".mentat", "titkok")


def _file_tool(tool, inp, cwd, lel):
    p = str(inp.get(FILE_TOOLS[tool]) or "")
    if not p:
        return None
    r = M.resolve(p, cwd)
    if tool != "Read" and r and (r == _titkok_dir() or r.startswith(_titkok_dir() + os.sep)):
        return "a titok-leltár és a jóváhagyások csak a `fleet secrets` eszközzel írhatók"
    why = M.secret(p, cwd, lel)
    return "%s: %s" % (why, os.path.basename(p)) if why else None


def decide(tool, inp, cwd, lel=None):
    lel = lel if lel is not None else M.Leltar.load()
    inp = inp if isinstance(inp, dict) else {}
    if tool in FILE_TOOLS:
        return _file_tool(tool, inp, cwd, lel)
    if tool == "Grep":
        return titok_szuro.grep(inp, cwd, lel)
    if tool == "Glob":
        return titok_szuro.glob(inp, cwd, lel)
    if tool == "Bash":
        return titok_olvas.bash(str(inp.get("command", "")), cwd, lel)
    return None


def hook(data):
    cwd, inp = data.get("cwd") or os.getcwd(), data.get("tool_input") or {}
    tool = bash_szavak.as_shell(data.get("tool_name", ""), inp)
    titok_figy.take()
    try:
        why = decide(tool, inp, cwd)
    except Exception as e:  # noqa: BLE001 - amit nem értünk, azt nem engedjük át
        return deny("a hívás nem elemezhető (%s), ezért nem dönthető el, nyit-e titkot" % type(e).__name__)
    warns = titok_figy.take()
    if why:
        return deny(why)
    why = _hatar(tool, inp, cwd)
    if why:
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                       "permissionDecisionReason": "Ágens-határ: %s. %s" % why}}
    return U.warn(warns)  # figyelmeztetés: additionalContext, engedély nélkül


def _hatar(tool, inp, cwd):
    """(ok, súgó) vagy None. Hibánál átenged és naplóz: egy hibás kiadás ne zárjon ki mindenkit."""
    try:
        import agens_hatar
        import agens_hatar_mod
        import hatar_jel
        merge = hatar_jel.aktiv()
        why = agens_hatar_mod.decide(tool, inp, cwd, merge) or agens_hatar.decide(tool, inp, cwd, merge)
        return (why, agens_hatar.HELP) if why else None
    except Exception as e:  # noqa: BLE001 - az ágens-határ hibája nem titok-ügy
        try:
            import hatar_jel
            hatar_jel.naplo("agens-hatar hiba, atengedve: %s %s" % (tool, type(e).__name__))
        except Exception:  # noqa: BLE001
            pass
        return None


def main(argv):
    if "--hook" not in argv:
        print(__doc__)
        return 2
    try:
        out = hook(json.loads(sys.stdin.read() or "{}"))
    except Exception as e:  # noqa: BLE001 - hibánál nem engedünk át
        out = deny("hiba (%s)" % type(e).__name__)
    if out:
        print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
