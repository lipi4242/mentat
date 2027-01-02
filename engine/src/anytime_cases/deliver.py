"""The cases pack's executor — renders, sends, and marks only what was confirmed.

    python3 -m anytime_engine.tick hourly --exec 'python3 -m anytime_cases.deliver'
    python3 -m anytime_engine.tick review --dry-run --now 2026-12-10T08:00 \\
        | python3 -m anytime_cases.deliver --preview     # the text, nothing sent
    python3 -m anytime_cases.deliver --find-chat [--save] # Telegram chat id -> .env

`anytime_engine.setup` records it as components.engine.exec, so a tick without
--exec runs it. The plan comes on stdin (or --plan FILE). Channel: mentat.json
components.engine.delivery.channel — `file` (default: <dir>/<date>.md, dir
default data/outbox) or `telegram` (telegram.py; held in quiet hours, quiet.py).
An active outward hold (anytime_engine.hold) turns a run into --preview. Exit 1 when a send was not
confirmed: that tick does not land, and the message stays owed.
Other concerns in the plan are not this executor's; they are named on stderr.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

from anytime_engine import config, engine_manifest, hold, private_io, tick

from . import acceptance, delivery, findchat, quiet, telegram
from .messages import listed as _listed, messages as _messages

OWN = ("cases_morning", "cases_deadline")


def _settings() -> dict[str, Any]:
    return dict(engine_manifest.section().get("delivery") or {})


def _send(root: Path, cfg: dict[str, Any], day: str, text: str) -> None:
    if cfg.get("channel", "file") == "telegram":
        return telegram.send(root, text)
    out = root / str(cfg.get("dir") or "data/outbox") / f"{date.fromisoformat(day)}.md"
    if not out.parent.exists():   # personal messages: a `git add -A` must not publish them
        out.parent.mkdir(parents=True)
        (out.parent / ".gitignore").write_text("*\n", encoding="utf-8")
    with private_io.open_append(out) as fh:
        fh.write(text + "\n")
    if text not in out.read_text(encoding="utf-8"):
        raise telegram.SendError(f"{out}: written text not found on read-back")


def _mark(name: str) -> None:
    with contextlib.redirect_stdout(sys.stderr):
        tick.main(["--mark", name])


def run(plan: dict[str, Any], *, preview: bool = False) -> int:
    root = config.repo_root().resolve()
    cfg = _settings()
    day = str(plan.get("timestamp", ""))[:10]
    done, failed, covered = delivery.delivered(), 0, set()
    held = None if preview else hold.active(root=root)
    if held:   # a manual run while a developer builds into this agent: show, never send
        print(f"[deliver] {hold.banner(held)} — csak előnézet, semmi nem megy ki",
              file=sys.stderr)
        preview = True
    if (not preview and cfg.get("channel") == "telegram" and plan.get("timestamp")
            and quiet.is_quiet(engine_manifest.section().get("quiet_hours"),
                               datetime.fromisoformat(plan["timestamp"]))):
        print("[deliver] quiet hours: nothing sent, nothing marked — it goes out after "
              "the window", file=sys.stderr)
        return 0
    for action in sorted(plan.get("actions") or [],   # the morning first
                         key=lambda a: a.get("concern") != "cases_morning"):
        if action.get("concern") not in OWN:
            print(f"[deliver] not a cases action, left alone: {action.get('concern')}",
                  file=sys.stderr)
            continue
        for mark, text, items, what, part in _messages(action, day, cfg.get("lang"), covered):
            if preview:
                print(text or f"({mark}: nothing new to send)")
                if text:
                    print("\n".join(acceptance.preview_lines(root, cfg.get("lang"), text, items, part)))
            elif mark not in done:
                try:
                    if text and not acceptance.allowed(
                            root, cfg.get("lang"), mark, text, items, what, part, done,
                            lambda note: _send(root, cfg, day, note), _mark):
                        continue
                    if text:
                        _send(root, cfg, day, text)
                except telegram.SendError as e:
                    print(f"[deliver] NOT sent ({mark}): {e}", file=sys.stderr)
                    failed += 1
                    continue
                _mark(mark)
            if action["concern"] == "cases_morning" and mark.startswith(
                    delivery.mark_name("cases_morning:")):
                covered |= _listed(action)   # said (or already said earlier today)
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python3 -m anytime_cases.deliver")
    p.add_argument("--plan", help="plan JSON file (default: stdin)")
    p.add_argument("--preview", action="store_true", help="print the messages; send nothing")
    p.add_argument("--find-chat", action="store_true", help="list chats from the bridge events log")
    p.add_argument("--save", action="store_true", help="with --find-chat: write the admitted chat to .env")
    p.add_argument("--chat", help="with --find-chat --save: with several admitted chats: the one to save")
    args = p.parse_args(argv)
    root = config.repo_root().resolve()
    if args.find_chat:
        return findchat.run(root, save=args.save, chat=args.chat)
    if args.plan:
        text = Path(args.plan).read_text(encoding="utf-8")
    else:
        text = "" if sys.stdin.isatty() else sys.stdin.read()
        if not text.strip() and os.environ.get("ANYTIME_PLAN_PATH"):
            text = Path(os.environ["ANYTIME_PLAN_PATH"]).read_text(encoding="utf-8")
    return run(json.loads(text or "{}"), preview=args.preview)


if __name__ == "__main__":
    raise SystemExit(main())
