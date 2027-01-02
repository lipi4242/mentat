"""wintask — the Windows schedule: a per-user Task Scheduler task that ticks hourly while the
user is signed in, and once after the PC wakes or starts if a tick was missed
(StartWhenAvailable). No administrator rights and no stored password.

A task cannot carry environment variables, so its settings lie next to the state in
`data/state/<unit>.task.json`, and the task runs `pythonw -m anytime_engine.wintask <that file>`:
that starts the tick without a console window, and what the tick and its executor print goes to
the tick's log. The tick takes its own lock.

schedule.py calls this when the platform is win32. Every schtasks call goes through RUNNER, so a
test never registers a real task.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Callable, Sequence
from xml.sax.saxutils import escape

from . import config

RUNNER: Callable[[Sequence[str]], int] = lambda cmd: subprocess.run(list(cmd)).returncode
FOLDER = "Mentat"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)   # the executor's children inherit it

_XML = """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Mentat engine hourly tick ({unit})</Description></RegistrationInfo>
  <Triggers><TimeTrigger>
    <Repetition><Interval>PT1H</Interval><StopAtDurationEnd>false</StopAtDurationEnd></Repetition>
    <StartBoundary>2026-01-01T00:00:00</StartBoundary><Enabled>true</Enabled>
  </TimeTrigger></Triggers>
  <Principals><Principal id="Author">
    <LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel>
  </Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <ExecutionTimeLimit>PT1H</ExecutionTimeLimit>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author"><Exec>
    <Command>{python}</Command>
    <Arguments>{arguments}</Arguments>
    <WorkingDirectory>{root}</WorkingDirectory>
  </Exec></Actions>
</Task>
"""


def folder(unit_dir: str | None) -> Path:
    return Path(unit_dir) if unit_dir else config.repo_root().resolve() / "data" / "state"


def task(unit: str) -> str:
    return f"{FOLDER}\\{unit}"


def _pythonw() -> str:
    quiet = Path(sys.executable).with_name("pythonw.exe")
    return str(quiet) if quiet.is_file() else sys.executable


def render(unit: str, where: Path, root: Path, argv: list[str], env: dict[str, str]) -> dict[str, str]:
    """{filename: content}: the task and the settings it runs with. `argv`: the whole tick command."""
    conf = where / f"{unit}.task.json"
    xml = _XML.format(unit=escape(unit), python=escape(_pythonw()), root=escape(str(root)),
                      arguments=escape(subprocess.list2cmdline(["-m", "anytime_engine.wintask", str(conf)])))
    settings = {"root": str(root), "argv": argv, "env": env}
    return {f"{unit}.xml": xml, conf.name: json.dumps(settings, indent=2, ensure_ascii=False) + "\n"}


def units(name: str, trigger: str, plugins: str, exec_cmd: str | None, unit_dir: str | None) -> dict[str, str]:
    from . import schedule
    root = config.repo_root().resolve()
    return render(schedule.unit_name(name, trigger), folder(unit_dir), root,
                  schedule._tick_argv(trigger, exec_cmd, lock=True), schedule._env(root, plugins))


def read(path: Path) -> str:
    return path.read_text(encoding="utf-16" if path.suffix == ".xml" else "utf-8")


def run(args, unit: str, root: Path, rendered: dict[str, str]) -> int:
    """schedule.main on Windows: print the task (dry run) or install it."""
    if args.trigger != "hourly":
        print("refusing: on Windows only the hourly trigger is scheduled", file=sys.stderr)
        return 2
    where = folder(args.unit_dir)
    create = ["schtasks", "/Create", "/TN", task(unit), "/XML", str(where / f"{unit}.xml"), "/F"]
    if not args.install:
        for name, body in rendered.items():
            print(f"# --- {where / name}\n{body}")
        print("# then:\n" + subprocess.list2cmdline(create))
        return 0
    where.mkdir(parents=True, exist_ok=True)
    for name, body in rendered.items():          # schtasks reads the XML as UTF-16 only
        (where / name).write_text(body, encoding="utf-16" if name.endswith(".xml") else "utf-8")
        print(f"wrote {where / name}")
    if args.no_enable:
        return 0
    rc = RUNNER(create)
    if rc != 0:
        print(f"schtasks /Create failed ({rc}): the files are written, nothing is scheduled", file=sys.stderr)
        return 1
    print(f'enabled {unit} — check: schtasks /Query /TN "{task(unit)}" /V /FO LIST')
    return 0


def uninstall(unit: str, where: Path) -> int:
    """Delete the task and its files; a task that is not there is already gone."""
    RUNNER(["schtasks", "/Delete", "/TN", task(unit), "/F"])
    gone = [p for p in (where / f"{unit}.xml", where / f"{unit}.task.json") if p.exists()]
    for path in gone:
        path.unlink()
        print(f"removed {path}")
    if not gone:
        print(f"nothing to remove: {task(unit)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """What the task runs: one tick with the recorded settings, its output into the log."""
    conf = json.loads(Path((sys.argv[1:] if argv is None else argv)[0]).read_text(encoding="utf-8"))
    log = Path(conf["root"]) / "data" / "logs" / "anytime-tick.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "ab") as out:
        return subprocess.run(conf["argv"], cwd=conf["root"], stdin=subprocess.DEVNULL, stdout=out, stderr=out,
                              env={**os.environ, "PYTHONUTF8": "1", **conf["env"]}, creationflags=NO_WINDOW).returncode


if __name__ == "__main__":
    raise SystemExit(main())
