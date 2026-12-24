"""Egy gép szondája: mekkora a gép, mire képes, és mely állandó ágensek futnak rajta. Csak olvas, csak a szabványkönyvtárat használja.

A Home ezt a fájlt a gazda ssh-kapcsolatán, a szabványos bemeneten adja át (`python3 -I -`), ezért a szerverre nem kell
telepíteni semmit. A saját gépen ugyanezeket a függvényeket hívja. Kimegy: név, mappanév, repó neve, állapot, idő, modellnév. Teljes út, beszélgetés, környezeti változó nem.
"""
import concurrent.futures
import glob
import json
import os
import platform
import re
import shutil
import subprocess

TOOLS = ("claude", "codex", "pi", "opencode", "docker", "node", "git")
_MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/@\[\]-]{0,80}")
_REMOTE = re.compile(r"(?:[a-z+]+://(?:[^@/]+@)?([A-Za-z0-9][\w.-]*)(?::\d+)?/|(?:[^@/:]+@)?([A-Za-z0-9][\w.-]*):)(\w[\w.-]*(?:/[\w.-]+?)+?)(?:\.git)?/?")


def run(*cmd, cwd=None, env=None, timeout=15):
    clean = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        r = subprocess.run(cmd, cwd=cwd, env=dict(clean, LC_ALL="C", TZ="UTC", **(env or {})), stdin=subprocess.DEVNULL,
                           capture_output=True, encoding="utf-8", errors="replace", timeout=timeout)
        return r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def repo(cwd):
    """Ugyanannak a repónak minden munkapéldánya egy repó; git nélkül a mappa maga. A `root` és a `common` helyben marad."""
    found = run("git", "rev-parse", "--path-format=absolute", "--show-toplevel", "--git-common-dir", cwd=cwd).splitlines() if os.path.isdir(cwd) else []
    top, common = found if len(found) == 2 else (cwd, None)
    root = os.path.dirname(common) if common and os.path.basename(common) == ".git" else top  # almodulnál a közös mappa máshol van
    # a távoli címben belépési adat is állhat: csak a gép és a „gazda/repó” megy tovább
    m = _REMOTE.fullmatch(run("git", "remote", "get-url", "origin", cwd=root).strip()) if common else None
    host, path = (m.group(1) or m.group(2), m.group(3)) if m else (None, None)
    hub = host and (host == "github.com" or "." not in host and host.startswith("github"))  # az ssh-beállításban adott becenév is az
    return {"root": root, "common": common, "name": path.split("/")[-1] if m else os.path.basename(root) or root, "slug": path if hub else None,
            "id": path if hub else m and host + "/" + path, "brain": brain(root), "git": bool(common)}


def brain(root):
    """Van-e Mentat-agya: a telepítő jele, vagy a régebbi agyak alakja."""
    return any(all(os.path.isfile(os.path.join(root, p)) for p in need) for need in (["mentat.json"], ["AGENTS.md", "docs/_meta.md"]))


def last_model(path, tail=262144):
    """Az utolsó válasz modellje, vagy None. Az eszközhívás bemenetében álló modellnév nem az. Más nem kerül ki a naplóból."""
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - tail))
            lines = f.read().splitlines()
    except OSError:
        return None
    for ln in reversed(lines):
        try:
            d = json.loads(ln) if b'"model"' in ln else {}
            name = (d.get("message") or d.get("payload") or {}).get("model")
        except (ValueError, AttributeError):
            continue
        if isinstance(name, str) and _MODEL.fullmatch(name):
            return name
    return last_model(path, 4194304) if tail < 4194304 else None  # nagy eszközkimenet után messzebb áll


def claude_model(config, sid):
    logs = glob.glob(os.path.join(glob.escape(config), "projects", "*", glob.escape(sid) + ".jsonl"))
    return last_model(logs[0]) if logs else None


def machine():
    gb, system = 1024 ** 3, platform.system()
    if system == "Darwin":
        memory, name = int(run("sysctl", "-n", "hw.memsize").strip() or 0), "macOS " + platform.mac_ver()[0]
    elif system == "Windows":
        from fleet.home_windows import memory as total  # szerverre nem jut el ez az ág: ott csak ez az egy fájl fut
        memory, name = total(), "Windows " + platform.release()
    else:
        memory, name = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"), run("sh", "-c", ". /etc/os-release && echo \"$PRETTY_NAME\"").strip() or "Linux"
    disk = shutil.disk_usage(os.path.expanduser("~"))
    path = os.pathsep.join([os.environ.get("PATH", ""), os.path.expanduser("~/.local/bin"), "/opt/homebrew/bin", "/usr/local/bin"])
    return {"host": platform.node().split(".")[0], "os": name, "cores": os.cpu_count(), "memory": round(memory / gb, 1) or None,
            "disk": round(disk.total / gb), "free": round(disk.free / gb, 1), "tools": [t for t in TOOLS if shutil.which(t, path=path)]}


def alive(pid, start):  # a 22. mező az indulási idő; az újra kiosztott pid nem a régi munkamenet
    try:
        with open("/proc/%s/stat" % pid) as f:
            return f.read().rpartition(")")[2].split()[19] == str(start)
    except (OSError, IndexError):
        return False


def _called(pid):
    """A --remote-control név: ezen a néven ismeri a flotta az ágenst."""
    try:
        with open("/proc/%s/cmdline" % pid, "rb") as f:
            args = f.read().decode("utf-8", "replace").split("\0")
        return args[args.index("--remote-control") + 1]
    except (OSError, ValueError, IndexError):
        return None


def sessions():
    rows = []
    for f in glob.glob(os.path.expanduser("~/.claude*/sessions/*.json")):
        pid = os.path.basename(f)[:-5]
        if not pid.isdigit():  # a mappában kapcsolódási kulcsok is állnak
            continue
        try:
            with open(f) as h:
                d = json.load(h)
            if not alive(pid, d["procStart"]):
                continue
            where, config = repo(d["cwd"]), os.path.dirname(os.path.dirname(f))
            rows.append({"id": d["sessionId"], "called": _called(pid), "status": d.get("status"), "since": d.get("statusUpdatedAt"),
                         "title": d.get("name") if d.get("nameSource") in ("user", "auto") else None, "model": claude_model(config, d["sessionId"]),
                         "repo": {k: where[k] for k in ("name", "slug", "id", "brain", "git")}})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return rows


def who(tool, agent):
    """Az ágens neve és képe a közös teendőlistából; ahol nincs bekötve, ott marad a monogram."""
    try:
        d = json.loads(run(tool, "me", env={"FLEET_AGENT": agent}))
        face = d.get("avatar") or ""
        return {"id": d["id"], "avatar": face if face.startswith("data:image/") and len(face) < 80000 else None}
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def main():
    tools = os.path.expanduser("~/src/mentat/fleet/bin/")
    try:
        roster = json.loads(run(tools + "fleet", "roster", "--json", timeout=30)) if os.path.exists(tools + "fleet") else []
    except ValueError:  # ahol nincs flotta, ott nulla ágens van; ahol a listája nem olvasható, ott nem tudjuk
        roster = None
    here = [r["agent"] for r in roster or [] if r.get("here") and r.get("status") == "active"]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        people = dict(zip(here, pool.map(lambda a: who(tools + "mentat-todo", a), here)))
    keep = ("agent", "status", "rc_name", "model", "here", "process", "host", "telegram_bot")
    print(json.dumps({"schema": 1, "machine": machine(), "sessions": sessions(), "people": people,
                      "roster": None if roster is None else [{k: r.get(k) for k in keep} for r in roster]}))


if __name__ == "__main__":
    main()
