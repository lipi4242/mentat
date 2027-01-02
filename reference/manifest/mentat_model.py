#!/usr/bin/env python3
"""Which model this agent runs on: a Claude model (default) or an open model via OpenRouter.

    python3 mentat_model.py menu [--search TEXT]      # what runs now, the providers (signed in or not), their models
    python3 mentat_model.py login claude|openrouter|codex   # opens the provider's own sign-in for the user
    python3 mentat_model.py key [--clipboard]         # OpenRouter key: stdin or the clipboard -> 0600 file
    python3 mentat_model.py use <model>               # switch THIS repo's agent, live probe, rollback on failure
    python3 mentat_model.py use claude                # back to the default Claude model (same as `off`)
    python3 mentat_model.py list | status             # the measured models | the current one

Only this repo's `.claude/settings.local.json` (git-ignored, 0600) and `.mentat/model.env` change;
the shared Claude login (~/.claude) is never touched, so other agents here stay on Claude.
"""
import argparse
import pathlib
import sys
for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: a pipe is the ANSI code page, not UTF-8
    getattr(_s, "reconfigure", lambda **k: None)(encoding="utf-8", errors="replace")

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mentat_model_menu as menu  # noqa: E402
import mentat_model_use as switch  # noqa: E402
from mentat_model_cfg import KEY_FILE, read_key, write_key  # noqa: E402


def now(root):
    model, provider = switch.current(root)
    return "%s via %s" % (model, provider) if model else "Claude (default)"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo", default=".")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("list", "status", "off"):
        sub.add_parser(name)
    m = sub.add_parser("menu")
    m.add_argument("--search", default="", help="also list the OpenRouter models whose name contains this")
    sub.add_parser("login").add_argument("provider", choices=menu.PROVIDERS)
    k = sub.add_parser("key")
    k.add_argument("--clipboard", action="store_true", help="read from the clipboard instead of stdin")
    u = sub.add_parser("use")
    u.add_argument("model")
    u.add_argument("--force", action="store_true", help="allow a model that is not in the measured list")
    u.add_argument("--no-probe", action="store_true")
    a = p.parse_args(argv)
    root = pathlib.Path(a.repo).resolve()
    if a.cmd == "menu":
        print("NOW   %s\n%s" % (now(root), menu.text(a.search)))
    elif a.cmd == "login":
        print(menu.login(a.provider))
    elif a.cmd == "list":
        for x in switch.recommended():
            print("%-36s %s" % (x["id"], x["note"]))
    elif a.cmd == "status":
        print("MODEL %s" % now(root))
        print("KEY   %s" % ("present" if read_key() else "missing (%s)" % KEY_FILE))
    elif a.cmd == "key":
        return write_key(a.clipboard)
    elif a.cmd == "off":
        return switch.off(root)
    else:
        return switch.use(root, a.model, a.force, a.no_probe)
    return 0


if __name__ == "__main__":
    sys.exit(main())
