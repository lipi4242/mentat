"""A gépen használt Claude-fiókok, és hogy melyik van belépve; a hivatalos `claude auth status` mondja meg. Csak olvas."""
from __future__ import annotations
import json
import os
from pathlib import Path
import re
import subprocess

ACCOUNT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
#: ezek egy másik fiókra vagy fizetős kulcsra vinnék a belépést; CLAUDECODE: a Home ágensből is indulhat
_DROP = ("CLAUDE_CONFIG_DIR", "CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN",
         "ANTHROPIC_BASE_URL", "CLAUDE_API_KEY", "CLAUDECODE")


class Accounts:
    def __init__(self, home: Path, claude: str | None):
        self.home, self.claude = home, claude

    def accounts(self) -> list[str]:
        """Csak a gépen már használt fiókmappák; a felületről új mappa nem hozható létre."""
        found = ["shared"] if (self.home / ".claude").is_dir() else []
        for p in sorted(self.home.glob(".claude-*")):
            name = p.name[len(".claude-"):]
            if ACCOUNT.fullmatch(name) and name != "shared" and p.is_dir() and (p / ".claude.json").is_file():
                found.append(name)
        return found

    def _env(self, account: str) -> dict:
        env = {k: v for k, v in os.environ.items() if k not in _DROP}
        env["HOME"] = str(self.home)
        if account != "shared":
            env["CLAUDE_CONFIG_DIR"] = str(self.home / (".claude-" + account))
        return env

    def _status(self, account: str) -> dict:
        try:
            r = subprocess.run([self.claude, "auth", "status"], env=self._env(account), stdin=subprocess.DEVNULL,
                               capture_output=True, encoding="utf-8", errors="replace", timeout=20)
            raw = json.loads(r.stdout)
            state = {True: "ok", False: "out"}.get(raw.get("loggedIn"), "unknown")
        except (OSError, ValueError, TypeError, AttributeError, subprocess.TimeoutExpired):
            return {"state": "unknown", "email": None, "expires_at": None}
        text = {k: raw.get(k) if isinstance(raw.get(k), str) else None for k in ("email", "loginExpiresAt")}
        return {"state": state, "email": text["email"], "expires_at": text["loginExpiresAt"]}
