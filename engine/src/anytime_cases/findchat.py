"""`deliver --find-chat [--save --chat ID]` — which chat may receive the summaries.

The bridge writes its events log before the allowlist is applied, so the log
holds strangers too. With an allowlist (TELEGRAM_ALLOWLIST_IDS, comma/space
separated, or TELEGRAM_GROUP_ID) only those chats are listed and saveable.
Without one nothing vouches for any chat: `--save` needs an explicit `--chat`. `--save`: with exactly one admitted chat it saves that one, otherwise it needs
`--chat ID` naming a listed chat (exit 2 when it must ask).
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
from pathlib import Path

from . import telegram


def allowed_ids(root: Path) -> set[str]:
    ids = set(re.split(r"[\s,]+", telegram.secret(root, "TELEGRAM_ALLOWLIST_IDS") or ""))
    ids.add(telegram.secret(root, "TELEGRAM_GROUP_ID") or "")
    return {i for i in ids if i}


def save_chat(root: Path, chat_id: str) -> None:
    """TELEGRAM_CHAT_ID into .env: tmp file (0600) + fsync + atomic rename."""
    env = root / ".env"
    lines = env.read_text(encoding="utf-8").splitlines() if env.exists() else []
    lines = [ln for ln in lines if not ln.strip().startswith("TELEGRAM_CHAT_ID=")]
    fd, tmp = tempfile.mkstemp(dir=root, prefix=".env.")
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines + [f"TELEGRAM_CHAT_ID={chat_id}"]) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, env)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def run(root: Path, *, save: bool, chat: str | None) -> int:
    try:
        chats = telegram.find_chats(root)
    except telegram.SendError as e:
        print(f"find-chat: {e}", file=sys.stderr)
        return 1
    allowed = allowed_ids(root)
    if allowed:
        chats = [c for c in chats if c[0] in allowed]
    for cid, name in chats:
        print(f"{cid}\t{name}")
    if not chats:
        print("no allowlisted chat yet: message the bot from an allowed chat, then run "
              "this again", file=sys.stderr)
        return 1
    if not save:
        return 0
    if chat is None and allowed and len(chats) == 1:
        chat = chats[0][0]   # the documented `--find-chat --save`: exactly one admitted chat
    if chat is None:   # no allowlist (nothing vouches for any chat) or several: the human picks
        why = "several admitted chats" if allowed else "no allowlist configured"
        print(f"--save needs an explicit chat ({why}), nothing saved. Run one of:",
              file=sys.stderr)
        for cid, _ in chats:
            print(f"  python3 -m anytime_cases.deliver --find-chat --save --chat {cid}",
                  file=sys.stderr)
        return 2
    if chat not in {c[0] for c in chats}:
        print("--save: --chat is not one of the listed (admitted) chats", file=sys.stderr)
        return 1
    save_chat(root, chat)
    print("TELEGRAM_CHAT_ID saved to .env")
    return 0
