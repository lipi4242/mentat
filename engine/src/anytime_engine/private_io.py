"""private_io — runtime files that hold personal context are owner-only (0600).

last-plan.json carries the full planned context (calendar, mail, money), the
summary and receipts name what was looked at. A default umask (022) would make
them world-readable on a shared box. Both helpers also fix the mode of a file
an older engine already wrote.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import IO

MODE = 0o600


def _chmod(path: Path) -> None:
    try:
        os.chmod(path, MODE)
    except OSError:   # e.g. a filesystem without modes: best effort
        pass


def write_text(path: Path, text: str) -> None:
    """Atomic replace: a 0600 tmp file in the same directory, renamed over `path`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.unlink(missing_ok=True)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, MODE)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    _chmod(tmp)
    os.replace(tmp, path)


def open_append(path: Path) -> IO[str]:
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, MODE)
    _chmod(path)
    return os.fdopen(fd, "a", encoding="utf-8")
