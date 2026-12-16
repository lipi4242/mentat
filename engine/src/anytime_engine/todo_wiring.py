"""todo wiring check — is the todo configured but its pack not loaded? (status)

The todo pack stays silent until TODO_API and a handle are set. If they are set
while `anytime_todo` is not among the loaded packs, the agent's todos are never
read: a quiet failure. `warning()` names it and the fix; it never prints a
value of the settings (the token least of all).
"""
from __future__ import annotations

import os
from pathlib import Path

PACK = "anytime_todo"
FIX = ("run `sync-to.sh --pack todo` (vendors the pack and lists it in components.engine.plugins), "
       "or, in a forked reducer, wire the adapter shown in todo-pack.md")


def loaded_packs(manifest_plugins: list[str]) -> list[str]:
    env = [p.strip() for p in os.environ.get("ANYTIME_PLUGINS", "").split(",") if p.strip()]
    return env or list(manifest_plugins)


def configured(root: Path) -> bool:
    """TODO_API and a handle are both resolvable (the pack's own rules when it is
    importable, else the environment and mentat.json)."""
    try:
        from anytime_todo import settings
        return settings.load(root) is not None
    except Exception:  # noqa: BLE001 — pack absent or unreadable: judge from the environment
        pass
    if not os.environ.get("TODO_API"):
        return False
    if os.environ.get("TODO_HANDLE"):
        return True
    from . import engine_manifest as em
    try:
        return bool(em.section(root).get("todo_handle"))
    except Exception:  # noqa: BLE001
        return False


def warning(root: Path, manifest_plugins: list[str]) -> str | None:
    if PACK in loaded_packs(manifest_plugins) or not configured(root):
        return None
    return f"todo: configured (TODO_API + handle) but the pack '{PACK}' is not loaded: {FIX}"
