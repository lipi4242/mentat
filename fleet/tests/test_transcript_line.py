"""A quoted tick marker is not a tick: it must not make a dead schedule look fresh."""
from __future__ import annotations
import _hermetic  # noqa: F401  (first import: HOME -> tmp, see tests/_hermetic.py)
import json
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import pytest  # noqa: F401  (repo convention: run under both unittest and pytest)

from fleet import liveness

NOW = time.time()


def line(kind, content, age):
    at = datetime.fromtimestamp(NOW - age, timezone.utc).isoformat().replace("+00:00", "Z")
    return json.dumps({"type": kind, "message": {"content": content}, "timestamp": at}, separators=(",", ":"), ensure_ascii=False)


class Marker(unittest.TestCase):
    def test_only_the_tick_itself_counts(self):
        rows = [line("user", "/rili:tick", 7200), line("assistant", [{"type": "text", "text": "a /rili:tick fut"}], 60),
                line("user", [{"type": "tool_result", "content": "/rili:tick"}], 50),
                line("user", "[Telegram inbound | X id=1]: mi az a /rili:tick?", 40)]
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / ".claude/projects/p/sid.jsonl"
            f.parent.mkdir(parents=True)
            f.write_text("\n".join(rows) + "\n", encoding="utf-8")
            with mock.patch.object(Path, "home", lambda: Path(d)):
                self.assertAlmostEqual(liveness.marker_age_s("sid", "/rili:tick", NOW), 7200, delta=2)


if __name__ == "__main__":
    unittest.main()
