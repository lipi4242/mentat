"""A todo bizalmi lista a boxon: ki hozhat létre olyan tételt, amit az ágens el is végez.

A lista helye: `~/.config/todo/trusted`, „handle=p_a,p_b” soronként — a `handles` mellett, mert a
`mentat-todo` innen adja át ANYTIME_TODO_TRUSTED-ként a CLI-nek (fleet/bin/mentat-todo). A box
ágenseinek többségének nincs mentat.json-ja, így a motor `components.engine.todo_trusted`-je nem
élt; a lista nélkül bárki tétele elvégzendőként jutott el az ágenshez.

  check(agents, home)        → ágensenként: handle, lista, forrás, állapot, próba (csak olvas)
  set_list(handle, [...], home, apply=False)   → dry-run; apply: mentés, írás, próba, nyugta

A próba a motor SAJÁT kódjával mér (anytime_todo.due.trusted_creators + trust.from_stranger,
ugyanaz, amivel a `mentat-todo list` vödrökbe sorol): egy idegen létrehozó tétele `screened`
(az untrusted vödörbe kerül), vagy `not-screened` (elvégzendőként jutna el).
"""
from __future__ import annotations
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from fleet import REPO_ROOT, todo_box

PRINCIPAL = re.compile(r"^[A-Za-z0-9._-]+$")
STRANGER = "p_trust-probe-stranger"
_PROBE = ("import sys\nfrom anytime_todo import due\nfrom anytime_engine import trust\n"
          "t = due.trusted_creators(sys.argv[1])\n"
          "print('screened' if trust.from_stranger({'id': 'probe', 'created_by': sys.argv[2]}, t) else 'not-screened')\n")


cfg_dir = todo_box.cfg_dir


def _lines(p: Path) -> list[str]:
    try:
        return p.read_text().splitlines()
    except OSError:
        return []


_value = todo_box.value
handle_of = todo_box.handle_of


def _engine_src() -> Path | None:
    for d in (REPO_ROOT.parent / "engine" / "src", REPO_ROOT.parent / "engine" / "release" / "src"):
        if (d / "anytime_todo").is_dir():
            return d
    return None


def probe(handle: str, listed: str | None, root: Path) -> str:
    """'screened' | 'not-screened' | 'error: …' — a wrapper környezetével (lista: env; különben a repó)."""
    src = _engine_src()
    if src is None:
        return "error: nincs anytime_todo a checkoutban"
    env = {k: v for k, v in os.environ.items() if k != "ANYTIME_TODO_TRUSTED"}
    env.update(PYTHONPATH=str(src), ANYTIME_REPO_ROOT=str(root))
    if listed is not None:
        env["ANYTIME_TODO_TRUSTED"] = listed
    try:
        r = subprocess.run([sys.executable, "-P", "-c", _PROBE, handle, STRANGER], capture_output=True,
                           text=True, env=env, cwd=str(root) if root.is_dir() else None, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"error: {type(e).__name__}"
    out = (r.stdout or "").strip()
    return out if r.returncode == 0 and out in ("screened", "not-screened") else f"error: {(r.stderr or '').strip()[-160:]}"


def _manifest_list(workdir: Path) -> str | None:
    try:
        doc = json.loads((workdir / "mentat.json").read_text())
        lst = ((doc.get("components") or {}).get("engine") or {}).get("todo_trusted")
    except (OSError, ValueError, AttributeError):
        return None
    return ",".join(map(str, lst)) if isinstance(lst, list) else None


def check(agents: list[dict], *, home: Path) -> list[dict]:
    out = []
    for e in agents:
        if e.get("status") == "dormant":
            continue
        a, h = e["agent"], handle_of(e["agent"], home)
        wd = Path(str(e.get("workdir") or "").replace("%h", str(home)))
        row = {"agent": a, "handle": h}
        if not (cfg_dir(home) / f"{h}.token").exists():
            out.append({**row, "status": "no-todo", "list": None, "source": None, "probe": None})
            continue
        box = _value(cfg_dir(home) / "trusted", h)
        listed, source = (box, "box") if box else (_manifest_list(wd), "mentat.json")
        members = [x for x in (listed or "").split(",") if x and x not in (h, f"p_{h}")]
        status = "missing" if listed is None else ("self-only" if not members else "ok")
        res = probe(h, box, wd if wd.is_dir() else home)
        if status == "ok" and res != "screened":
            status = "not-screened"
        out.append({**row, "status": status, "list": listed, "source": source if listed else None, "probe": res})
    return out


def warnings_for(e: dict, home: Path | None = None) -> list[str]:
    """A `fleet doctor` sora: van todo-bekötés, de nincs lista, tehát bárki tétele megbízhatónak számít."""
    home = home or Path.home()
    h = handle_of(e["agent"], home)
    if not (cfg_dir(home) / f"{h}.token").exists() or _value(cfg_dir(home) / "trusted", h):
        return []
    if e.get("workdir") and _manifest_list(Path(str(e["workdir"]).replace("%h", str(home)))) is not None:
        return []
    return [f"nincs megadva, kinek a teendőit végezheti el ({h}): most bárkiét elvégzi, aki a táblára írhat; "
            f"javítás: fleet todo-trust set {h} --trust <te>,<menedzser>"]


def set_list(handle: str, principals: list[str], *, home: Path, apply: bool = False,
             now: float | None = None) -> dict:
    for x in [handle, *principals]:
        if not PRINCIPAL.match(x or ""):
            raise ValueError(f"érvénytelen azonosító: {x!r} (csak betű, szám, . _ -)")
    path = cfg_dir(home) / "trusted"
    before = _value(path, handle)
    after = ",".join(dict.fromkeys([handle, *principals]))
    out = {"file": str(path), "handle": handle, "before": before, "after": after, "applied": False}
    if not apply:
        return out
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(now or time.time()))
    existed = path.exists()
    if existed:
        out["backup"] = str(path.with_name(f"trusted.bak-{stamp}-{handle}"))
        shutil.copy2(path, out["backup"])
    lines = [ln for ln in _lines(path) if not ln.startswith(handle + "=")] + [f"{handle}={after}"]
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".trusted.{os.getpid()}.tmp")
    tmp.write_text("\n".join(lines) + "\n")
    os.replace(tmp, path)
    out["rollback"] = f"cp -p {out['backup']} {path}" if existed else f"rm {path}"
    out.update(applied=True, probe=probe(handle, after, home), at=time.time())
    rdir = home / ".config" / "fleet" / "receipts"
    rdir.mkdir(parents=True, exist_ok=True)
    out["receipt"] = str(rdir / f"todo-trust-{stamp}-{handle}.json")
    Path(out["receipt"]).write_text(json.dumps(out, ensure_ascii=False, indent=2))
    return out
