"""Programonként egy állapotkérdés: (`ok` | `out` | `unknown`, szolgáltatók). Ismeretlen válaszból nem lesz „out”."""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
import contextlib
import json
import os
import re
import signal
import subprocess

from fleet import home_windows

TIMEOUT_S = 20
#: a Pi nem sorolja fel a belépéseit, csak egy megnevezett szolgáltatóra felel
PI_PROVIDERS = {
    "anthropic": "Anthropic", "openai": "OpenAI", "openai-codex": "ChatGPT (Codex)", "google": "Google Gemini",
    "github-copilot": "GitHub Copilot", "openrouter": "OpenRouter", "opencode": "OpenCode Zen",
    "opencode-go": "OpenCode Go", "xai": "xAI", "mistral": "Mistral", "deepseek": "DeepSeek", "groq": "Groq",
    "zai": "ZAI", "kimi-coding": "Kimi",
}
_HOW = {"oauth": "fiókkal", "api_key": "kulccsal"}
_CODEX = (("ChatGPT", "ChatGPT"), ("an API key", "API-kulcs"), ("Amazon Bedrock", "Amazon Bedrock"))


def run(cmd: list[str], home) -> tuple[int, str, str]:
    """(kilépési kód, kimenet, hibakimenet). Időtúllépésnél a teljes folyamatcsoport leáll."""
    proc = subprocess.Popen(cmd, cwd=home, env={**os.environ, "HOME": str(home)}, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace",
                            start_new_session=True)
    try:
        out, err = proc.communicate(timeout=TIMEOUT_S)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(OSError, subprocess.TimeoutExpired):
            if os.name == "nt":
                home_windows.stop(proc.pid)
            else:
                os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        return -1, "", ""
    return proc.returncode, out, err


def codex(call):
    code, out, err = call("login", "status")
    text = out + "\n" + err
    found = re.search(r"^Logged in using (.*)$", text, re.M)
    if code == 0 and found:
        return "ok", [name for start, name in _CODEX if found[1].startswith(start)]
    return ("out" if code == 1 and re.search(r"^Not logged in", text, re.M) else "unknown"), []


def pi(call):
    def check(provider):
        _, out, _ = call("auth", "check", "--provider", provider, "--json", "--no-refresh")
        try:
            row = json.loads(out)
            return row["status"], row.get("reason"), row.get("authType")
        except (ValueError, KeyError, TypeError, AttributeError):
            return None, None, None
    with ThreadPoolExecutor(6) as pool:
        rows = dict(zip(PI_PROVIDERS, pool.map(check, PI_PROVIDERS)))
    ready = [PI_PROVIDERS[p] + (f" ({_HOW[how]})" if how in _HOW else "")
             for p, (status, _, how) in rows.items() if status == "ready"]
    if ready:
        return "ok", ready
    clear = all(s == "not_ready" for s, _, _ in rows.values())
    return ("out" if clear and any(r == "credentials_not_configured" for _, r, _ in rows.values()) else "unknown"), []


def opencode(call):
    # --standalone nélkül a parancs elindítaná, és futva hagyná az OpenCode háttérszolgáltatását
    code, out, _ = call("auth", "list", "--standalone", "--format", "json")
    rows = json.loads(out) if code == 0 else None
    if not isinstance(rows, list):
        return "unknown", []
    names = []
    for row in rows:
        name, links = row["name"], row["connections"]
        # a kapcsolat neve cím is lehet, ezért csak a szolgáltatóé megy ki
        if links and isinstance(name, str) and len(name) <= 40 and "@" not in name:
            env = all(link["type"] == "env" for link in links)
            names.append(name + (" (kulcs a környezetből)" if env else ""))
    return ("ok" if names else "unknown" if rows else "out"), names


PROBES = {"codex": codex, "pi": pi, "opencode": opencode}
