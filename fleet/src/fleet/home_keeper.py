"""Ami a Home-ot a háttérben tartja: Macen a launchd, Linuxon a felhasználó systemd-je. Azonos alakú: file, text, start, stop, running."""
from __future__ import annotations
import os
from pathlib import Path
import plistlib
import time


class Launchd:
    def __init__(self, home: Path, run):
        self.dir, self.logs, self.run, self.at = home / "Library/LaunchAgents", home / "Library/Logs", run, "gui/%d" % os.getuid()

    def file(self, name: str) -> Path:
        return self.dir / ("mentat.%s.plist" % name)

    def text(self, name, command, env) -> bytes:
        log = str(self.logs / (name + ".log"))
        return plistlib.dumps({"Label": "mentat." + name, "ProgramArguments": command, "EnvironmentVariables": env, "RunAtLoad": True, "KeepAlive": True,
                               "ThrottleInterval": 10, "StandardOutPath": log, "StandardErrorPath": log, "ProcessType": "Background"})

    def start(self, name: str) -> bool:
        self.logs.mkdir(parents=True, exist_ok=True)
        for _ in range(20):  # a leállítás a háttérben fejeződik be; addig az indítás hibát ad
            if self.run("launchctl", "bootstrap", self.at, str(self.file(name))):
                return True
            time.sleep(0.5)
        return False

    def stop(self, name: str) -> None:
        self.run("launchctl", "bootout", self.at + "/mentat." + name)

    def running(self, name: str) -> bool:
        return self.run("launchctl", "print", self.at + "/mentat." + name)


class Systemd:
    def __init__(self, home: Path, run):
        self.dir, self.run = home / ".config/systemd/user", run

    def file(self, name: str) -> Path:
        return self.dir / (name + ".service")

    def text(self, name, command, env) -> bytes:
        def quoted(v: str) -> str:
            if any(ord(c) < 32 for c in v):
                raise ValueError("Az útvonalban vezérlőkarakter van.")
            return '"%s"' % v.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%")
        lines = ["[Unit]", "Description=" + name, "[Service]", *("Environment=" + quoted(k + "=" + v) for k, v in env.items()),
                 "ExecStart=" + " ".join(quoted(c).replace("$", "$$") for c in command), "Restart=always", "RestartSec=10", "[Install]", "WantedBy=default.target", ""]
        return "\n".join(lines).encode()

    def start(self, name: str) -> bool:
        return self.run("systemctl", "--user", "daemon-reload") and self.run("systemctl", "--user", "enable", name) and self.run("systemctl", "--user", "restart", name)

    def stop(self, name: str) -> None:
        self.run("systemctl", "--user", "disable", "--now", name)

    def running(self, name: str) -> bool:
        return self.run("systemctl", "--user", "is-active", "--quiet", name)
