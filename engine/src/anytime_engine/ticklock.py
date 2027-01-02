"""ticklock — keeps two ticks apart with a Python lock, where flock(1) is not available.

    with ticklock.held() as got:
        if not got: ...   # another tick holds it: skip, do not wait

Every real tick holds it while it works. `tick --lock` (the macOS LaunchAgent and cron line,
Windows) and `tick --once` skip when it is taken; a plain tick (systemd, the Linux cron line)
runs anyway, so a review is never lost to an hourly tick. The Linux cron line also keeps
`flock -n` on data/state/tick.lock, its own file.
"""
from __future__ import annotations

import contextlib
from pathlib import Path
from typing import Iterator

from . import config, filelock


def path() -> Path:
    return config.repo_root() / "data" / "state" / "tick.run.lock"


@contextlib.contextmanager
def held() -> Iterator[bool]:
    """Non-blocking: yields True with the lock held, False when another process has it."""
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        if not filelock.lock(f, wait=False):
            yield False
            return
        try:
            yield True
        finally:
            filelock.unlock(f)
