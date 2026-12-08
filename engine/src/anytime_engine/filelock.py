"""filelock — one exclusive file lock for POSIX (fcntl.flock) and Windows (msvcrt.locking).

    with open(path, "a") as fh:
        if filelock.lock(fh, wait=False):   # False: another process holds it
            try: ...
            finally: filelock.unlock(fh)

Same meaning on both: exclusive, whole-file in practice, and closing the file
releases it. `fcntl` is imported here only, so importing the engine never needs it.
"""
from __future__ import annotations

import os
import time

try:
    import fcntl
except ImportError:      # Windows
    fcntl = None
    import msvcrt

_POLL = 0.05


def _win(fh, mode: int) -> None:
    os.lseek(fh.fileno(), 0, os.SEEK_SET)      # msvcrt locks from the current position
    msvcrt.locking(fh.fileno(), mode, 1)


def lock(fh, wait: bool = True) -> bool:
    """Take the exclusive lock. With wait=False return False when it is held elsewhere."""
    if fcntl is not None:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        except BlockingIOError:
            return False
        return True
    while True:      # LK_LOCK gives up after ~10 s; poll the non-blocking mode instead
        try:
            _win(fh, msvcrt.LK_NBLCK)
            return True
        except OSError:
            if not wait:
                return False
            time.sleep(_POLL)


def unlock(fh) -> None:
    if fcntl is not None:
        fcntl.flock(fh, fcntl.LOCK_UN)
    else:
        _win(fh, msvcrt.LK_UNLCK)
