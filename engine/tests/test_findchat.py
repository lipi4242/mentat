#!/usr/bin/env python3
"""--find-chat lists and saves only allowlisted chats; --save needs an explicit --chat."""
from __future__ import annotations

import contextlib
import io
import json
import os
import stat
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from _telegram_base import Base  # noqa: E402
try:
    from anytime_cases import findchat  # noqa: E402
except ImportError:  # pack not vendored into this repo
    raise unittest.SkipTest("anytime_cases pack not present")

ALLOWED, STRANGER = 7, 666


class TestFindChat(Base):
    def setUp(self):
        super().setUp()
        self._keep = {k: os.environ.pop(k, None)
                      for k in ("TELEGRAM_ALLOWLIST_IDS", "TELEGRAM_GROUP_ID")}
        os.environ["BRIDGE_STATE_DIR"] = str(self.root / "bridge")
        d = self.root / "bridge" / "telegram-inbox"
        d.mkdir(parents=True)
        day = datetime.now(timezone.utc).date().isoformat()
        ups = [{"update_id": 1, "message": {"chat": {"id": ALLOWED, "first_name": "Ann"}}},
               {"update_id": 2, "message": {"chat": {"id": STRANGER,
                                                      "first_name": "Eve\x1b[2K\rX"}}}]
        (d / f"events-{day}.jsonl").write_text("\n".join(json.dumps(u) for u in ups) + "\n")

    def tearDown(self):
        for k, v in self._keep.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        super().tearDown()

    def _run(self, **kw):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = findchat.run(self.root, **kw)
        return code, out.getvalue(), err.getvalue()

    def _allow(self):
        os.environ["TELEGRAM_ALLOWLIST_IDS"] = f"{ALLOWED}, 99"

    def test_stranger_is_not_listed(self):
        self._allow()
        code, out, _ = self._run(save=False, chat=None)
        self.assertEqual(code, 0)
        self.assertIn(f"{ALLOWED}\tAnn", out)
        self.assertNotIn(str(STRANGER), out)

    def test_control_characters_in_a_name_are_not_printed(self):
        _, out, _ = self._run(save=False, chat=None)   # no allowlist: read-only, all listed
        self.assertIn(str(STRANGER), out)
        self.assertNotIn("\x1b", out)
        self.assertNotIn("\r", out)

    def test_save_without_chat_saves_the_single_admitted_chat(self):
        self._allow()   # the stranger is in the log too, but is not admitted
        code, _, _ = self._run(save=True, chat=None)
        self.assertEqual(code, 0)
        self.assertIn(f"TELEGRAM_CHAT_ID={ALLOWED}\n", (self.root / ".env").read_text())

    def test_save_without_chat_and_several_admitted_saves_nothing(self):
        os.environ["TELEGRAM_ALLOWLIST_IDS"] = f"{ALLOWED},{STRANGER}"
        before = (self.root / ".env").read_text()
        code, out, err = self._run(save=True, chat=None)
        self.assertEqual(code, 2)
        self.assertIn("--chat", err)
        self.assertEqual((self.root / ".env").read_text(), before)

    def test_only_a_stranger_in_the_log_is_never_saved(self):
        os.environ["TELEGRAM_ALLOWLIST_IDS"] = "12345"
        before = (self.root / ".env").read_text()
        code, _, _ = self._run(save=True, chat=None)
        self.assertEqual(code, 1)
        self.assertEqual((self.root / ".env").read_text(), before)

    def test_save_of_a_stranger_is_refused(self):
        self._allow()
        before = (self.root / ".env").read_text()
        code, _, _ = self._run(save=True, chat=str(STRANGER))
        self.assertEqual(code, 1)
        self.assertEqual((self.root / ".env").read_text(), before)

    def test_no_allowlist_and_no_chat_saves_nothing_and_prints_commands(self):
        before = (self.root / ".env").read_text()
        code, _, err = self._run(save=True, chat=None)
        self.assertEqual(code, 2)
        self.assertIn(f"--save --chat {ALLOWED}", err)
        self.assertIn(f"--save --chat {STRANGER}", err)
        self.assertEqual((self.root / ".env").read_text(), before)

    def test_no_allowlist_with_explicit_listed_chat_saves(self):
        code, _, _ = self._run(save=True, chat=str(ALLOWED))
        self.assertEqual(code, 0)
        self.assertIn(f"TELEGRAM_CHAT_ID={ALLOWED}\n", (self.root / ".env").read_text())

    def test_no_allowlist_with_unlisted_chat_is_refused(self):
        before = (self.root / ".env").read_text()
        code, _, _ = self._run(save=True, chat="31337")
        self.assertEqual(code, 1)
        self.assertEqual((self.root / ".env").read_text(), before)

    def test_save_of_a_listed_chat_is_atomic_0600_and_keeps_other_lines(self):
        self._allow()
        code, _, _ = self._run(save=True, chat=str(ALLOWED))
        self.assertEqual(code, 0)
        env = self.root / ".env"
        text = env.read_text()
        self.assertIn(f"TELEGRAM_CHAT_ID={ALLOWED}\n", text)
        self.assertNotIn("TELEGRAM_CHAT_ID=42", text)
        self.assertIn("TELEGRAM_BOT_TOKEN=", text)
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(env.stat().st_mode), 0o600)
        self.assertEqual([p.name for p in self.root.iterdir() if p.name.startswith(".env.")], [])

    def test_group_id_counts_as_allowed(self):
        os.environ["TELEGRAM_GROUP_ID"] = str(ALLOWED)
        code, out, _ = self._run(save=False, chat=None)
        self.assertEqual(code, 0)
        self.assertNotIn(str(STRANGER), out)


if __name__ == "__main__":
    unittest.main()
