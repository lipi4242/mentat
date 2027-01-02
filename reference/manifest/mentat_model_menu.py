"""What the user can choose from (mentat_model.py menu | login). Reads only; no secret is ever printed.

    text(search)       the providers with their sign-in state, then the models of each
    login(provider)    opens the provider's own sign-in on this computer; the user signs in there, the
                       agent never sees a password or a code -> the line to act on
"""
import http.client
import json
import os
import pathlib
import shlex
import shutil
import subprocess
import sys
import tempfile
import webbrowser

from mentat_model_cfg import CLAUDE_MODELS, probe_env, read_key

HERE = pathlib.Path(__file__).resolve().parent
PROVIDERS = ("claude", "openrouter", "codex")
KEYS_PAGE = "https://openrouter.ai/settings/keys"
COMMANDS = {"claude": "claude auth login", "codex": "codex login"}
MAX_ROWS = 12


def _run(cmd):
    """From an empty folder, so this repo's own settings (an OpenRouter key) do not answer for the account."""
    with tempfile.TemporaryDirectory() as d:
        try:
            return subprocess.run(cmd, cwd=d, env=probe_env(), capture_output=True, text=True, timeout=30,
                                  stdin=subprocess.DEVNULL, encoding="utf-8", errors="replace")
        except (OSError, subprocess.TimeoutExpired):
            return None


def claude_signed_in():
    """True, False, or None when it cannot be told."""
    r = _run([os.environ.get("MENTAT_CLAUDE", "claude"), "auth", "status", "--json"])
    try:
        state = json.loads(r.stdout).get("loggedIn") if r else None
    except (ValueError, AttributeError):
        return None
    return state if isinstance(state, bool) else None


def codex_signed_in():
    """True, False, or None when Codex is not installed."""
    r = _run([os.environ.get("MENTAT_CODEX", "codex"), "login", "status"])
    return None if r is None else r.returncode == 0


def _catalog():
    """OpenRouter's public list, asked without a key (MENTAT_MODEL_CATALOG: a saved copy, for the tests)."""
    saved = os.environ.get("MENTAT_MODEL_CATALOG")
    try:
        if saved:
            rows = json.loads(pathlib.Path(saved).read_text(encoding="utf-8"))["data"]
        else:
            site = http.client.HTTPSConnection("openrouter.ai", timeout=15)
            site.request("GET", "/api/v1/models")
            rows = json.loads(site.getresponse().read())["data"]
        return {x["id"]: x for x in rows if "tools" in (x.get("supported_parameters") or [])}
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
        return {}


def _price(row):
    try:
        return "$%.2f in / $%.2f out per 1M tokens" % tuple(1e6 * float(row["pricing"][k]) for k in ("prompt", "completion"))
    except (KeyError, TypeError, ValueError):
        return "price unknown"


def text(search=""):
    say = {True: "signed in", False: "NOT signed in (login %s)", None: "cannot tell"}
    c, x = claude_signed_in(), codex_signed_in()
    out = ["", "PROVIDERS",
           "  claude      " + (say[c] % "claude" if c is False else say[c]),
           "  openrouter  " + ("key present" if read_key() else "NO key (login openrouter)"),
           "  codex       " + ("not installed" if x is None else say[x] % "codex" if x is False else say[x])
           + " - a Codex subscription works only in the Codex program, it cannot run this agent",
           "", "CLAUDE MODELS (by the Claude subscription)", "  claude      the default of this installation"]
    out += ["  %s" % m for m in CLAUDE_MODELS]
    doc, live = json.loads((HERE / "mentat-models.json").read_text(encoding="utf-8")), _catalog()
    out += ["", "OPENROUTER MODELS, measured (%s, 3 = as expected)" % doc["measured"]]
    out += ["  %s  %s  %s" % (m["id"], _price(live.get(m["id"], {})), m["note"]) for m in doc["models"]]
    out += ["OPENROUTER MODELS, measured and NOT recommended"] + ["  %s  %s" % (m["id"], m["note"]) for m in doc["not_recommended"]]
    known = {m["id"] for m in doc["models"] + doc["not_recommended"]}
    rest = [i for i in sorted(live) if i not in known and ":" not in i and search.lower() in i.lower()]
    if not live:
        out += ["OPENROUTER MODELS, not measured: the list cannot be reached now"]
    elif not search:
        out += ["OPENROUTER MODELS, NOT MEASURED: %d more; --search <name> lists them" % len(rest)]
    else:
        out += ["OPENROUTER MODELS, NOT MEASURED, matching %r (%d)" % (search, len(rest))]
        out += ["  %s  %s" % (i, _price(live[i])) for i in rest[:MAX_ROWS]]
        out += ["  ... %d more, a longer name narrows it" % (len(rest) - MAX_ROWS)] if len(rest) > MAX_ROWS else []
    return "\n".join(out)


def _window(command):
    """A terminal window of the user's own, with the provider's sign-in running in it."""
    if sys.platform == "darwin":
        f = pathlib.Path(tempfile.mkdtemp(prefix="mentat-login-")) / "belepes.command"
        f.write_bytes(("#!/bin/sh\n%s\n" % command).encode("utf-8"))
        f.chmod(0o700)
        cmd = [os.environ.get("MENTAT_OPEN", "open"), str(f)]
    elif os.name == "nt":
        cmd = ["cmd", "/c", "start", "", "cmd", "/k", command]
    else:
        term = shutil.which("x-terminal-emulator") if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY") else None
        cmd = [term, "-e", "sh", "-c", command] if term else None
    try:
        quiet = {k: subprocess.DEVNULL for k in ("stdin", "stdout", "stderr")}
        return bool(cmd) and subprocess.Popen(cmd, env=probe_env(), **quiet) is not None
    except OSError:
        return False


def login(provider):
    agent = os.environ.get("FLEET_AGENT")
    after = "; when the USER says it is done, run `menu` again and go on where you were"
    if provider == "openrouter":
        seen = not agent and webbrowser.open_new_tab(KEYS_PAGE)
        return ("NEXT  %s: a separate key with a spending limit for this agent; the USER copies it, then `key --clipboard`%s"
                % ("the key page is open in the browser" if seen else "the USER opens " + KEYS_PAGE, after))
    if agent:
        return ("NEXT  this agent runs on a server: the developer agent on the USER's computer starts the sign-in "
                "(`fleet login %s`), the USER only opens the link%s" % (agent, after) if provider == "claude" else
                "NEXT  Codex on a server belongs to the developer agent; it does not change this agent's model")
    command = COMMANDS[provider]
    found = shutil.which(provider)
    if found and os.name != "nt":   # the window's own PATH may be shorter
        command = command.replace(provider, shlex.quote(found), 1)
    if _window(command):
        return "NEXT  a terminal window opened with the sign-in; the USER finishes it in the browser" + after
    return "NEXT  no window could be opened: the USER runs `%s` in a terminal%s" % (command, after)
