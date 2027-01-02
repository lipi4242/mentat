"""The switch behind mentat_model.py: settings.local.json + .mentat/model.env, a live probe, a full way back.

    use(root, model, force, no_probe)   a Claude alias (opus…), `claude` (the default), or an OpenRouter model id
    off(root)                           the default Claude model again
    current(root) -> (model, provider)  what this repo's agent is set to
"""
import json
import os
import pathlib
import subprocess

from mentat_model_cfg import (CLAUDE_MODELS, KEY_FILE, OWNED, ensure_ignored, load_settings, not_a_name, probe_env,
                              read_key, save_settings, schedule_restart, settings_path)
from mentat_model_menu import claude_signed_in

HERE = pathlib.Path(__file__).resolve().parent
ENDPOINT = "https://openrouter.ai/api"
ALIASES = ("ANTHROPIC_MODEL", "ANTHROPIC_DEFAULT_OPUS_MODEL", "ANTHROPIC_DEFAULT_SONNET_MODEL",
           "ANTHROPIC_DEFAULT_HAIKU_MODEL", "ANTHROPIC_SMALL_FAST_MODEL", "CLAUDE_CODE_SUBAGENT_MODEL")


def recommended():
    return json.loads((HERE / "mentat-models.json").read_text(encoding="utf-8"))["models"]


def current(root):
    s = load_settings(root)
    env = s.get("env", {})
    if env.get("ANTHROPIC_BASE_URL") == ENDPOINT:
        return env.get("ANTHROPIC_MODEL"), "OpenRouter"
    return s.get("model"), "Claude"


def probe(root, model):
    """One tiny real call in this repo: the answer must come from `model` and nothing else."""
    claude = os.environ.get("MENTAT_CLAUDE", "claude")
    try:
        r = subprocess.run([claude, "-p", "Reply with just: ok", "--output-format", "json"], cwd=root, env=probe_env(),
                           capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL, encoding="utf-8", errors="replace")
        d = json.loads(r.stdout.strip().splitlines()[-1])
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired) as e:
        return "the probe did not run (%s)" % type(e).__name__
    used = sorted((d.get("modelUsage") or {}).keys())
    if d.get("is_error"):
        return "the probe failed: %s" % str(d.get("result", ""))[:200]
    if used != [model] and not (model in CLAUDE_MODELS and any(model in u for u in used)):
        return "the probe answered from %s, not %s" % (", ".join(used) or "nothing", model)
    return None


def restart_hint():
    """The USER never types a command: an always-on agent restarts itself out-of-band."""
    agent = os.environ.get("FLEET_AGENT")
    if not agent:
        return "NEXT  tell the USER: close this session and open a new one in this folder"
    if os.environ.get("MENTAT_NO_RESTART"):
        return "NEXT  restart skipped (MENTAT_NO_RESTART)"
    return schedule_restart(agent)


def _restore(path, before):
    if before is None:
        path.unlink(missing_ok=True)
    else:
        path.write_bytes(before)


def _without_ours(root):
    """The settings without what an earlier switch wrote; the user's own keys stay."""
    s = load_settings(root)
    env = {k: v for k, v in s.pop("env", {}).items() if k not in OWNED}
    if env:
        s["env"] = env
    if model_env(root).exists() and s.get("model") in CLAUDE_MODELS:
        s.pop("model")
    return s


def model_env(root):
    return root / ".mentat" / "model.env"


def _refusal(model, force):
    if model in CLAUDE_MODELS:
        return None if force or claude_signed_in() is not False else "Claude is not signed in here: `login claude` first"
    ids = [m["id"] for m in recommended()]
    if model in ids:
        return None
    return not_a_name(model) or (None if force else "%s is not a measured model (%s); add --force to use it anyway"
                                 % (model, ", ".join(ids)))


def use(root, model, force=False, no_probe=False):
    if model == "claude":
        return off(root, force)
    claude = model in CLAUDE_MODELS
    refused = _refusal(model, force)
    key = None if refused or claude else read_key()
    if not (key or refused or claude):
        print("MISSING the OpenRouter key: run `python3 .mentat/bin/mentat_model.py key` first (%s)" % KEY_FILE)
        return 2
    problem = refused or ensure_ignored(root)
    if problem:
        print("REFUSED %s" % problem)
        return 2
    files = (settings_path(root), model_env(root))
    before = [p.read_bytes() if p.exists() else None for p in files]
    s = _without_ours(root)
    if claude:
        s["model"] = model
    else:
        s.setdefault("env", {}).update({"ANTHROPIC_BASE_URL": ENDPOINT, "ANTHROPIC_AUTH_TOKEN": key,
                                        "ANTHROPIC_API_KEY": "", **{a: model for a in ALIASES}})
    save_settings(root, s)
    files[1].parent.mkdir(exist_ok=True)
    files[1].write_bytes(("MENTAT_MODEL=%s\n" % model).encode("utf-8"))
    err = None if no_probe else probe(root, model)
    if err:
        for p, old in zip(files, before):
            _restore(p, old)
        print("ROLLED BACK %s - this agent stays on its previous model" % err)
        return 1
    print("OK    this agent now runs on %s via %s%s" % (model, "Claude" if claude else "OpenRouter",
                                                        "" if no_probe else " (probe answered)"))
    if not claude:
        print("DATA  everything this agent reads (brain, files, conversation) now goes to OpenRouter and the "
              "provider it routes to; set openrouter.ai Settings > Privacy: zero-data-retention endpoints only, "
              "no providers that train on inputs")
    print(restart_hint())
    return 0


def off(root, force=False):
    refused = _refusal("opus", force)   # back to an account that cannot answer would leave the agent mute
    if refused:
        print("REFUSED %s" % refused)
        return 2
    s = _without_ours(root)
    if s:
        save_settings(root, s)
    else:
        settings_path(root).unlink(missing_ok=True)
    model_env(root).unlink(missing_ok=True)
    print("OK    this agent runs on Claude again (the shared Claude login was never changed)")
    print(restart_hint())
    return 0
