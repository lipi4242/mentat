"""Sign of life without a model: beats while the session's own processes live, and ends on new
mail, so a harness that reports finished background commands wakes only the addressee."""
import os
import sqlite3
import subprocess
import time

BEAT = 10


def ancestors(pid=None):
    """Our process chain without init. An orphaned watcher sees it change; None: not measurable."""
    chain, pid = [], pid or os.getpid()
    while pid > 1:
        chain.append(pid)
        try:
            out = subprocess.run(["ps", "-o", "ppid=", "-p", str(pid)], text=True, capture_output=True)
            pid = int(out.stdout)
        except (OSError, ValueError):
            return None
    return chain


def watch(beat, keep=False, after=0, chain=ancestors, sleep=time.sleep):
    """`beat()` returns {"state", "unread", "newest"}. Returns why the watch ended. Mail up to
    number `after` was already announced and does not end it again."""
    start = chain()
    if start is None:
        raise ValueError("cannot see the process list, so a closed session would look alive")
    while True:
        # An unreadable chain is not proof of life: stop, and the session turns unknown by itself.
        if chain() != start:
            return {"ended": "session closed"}
        try:
            seen = beat()
        except sqlite3.OperationalError:
            seen = None  # busy board: the next beat tries again
        if seen and seen["state"] == "offline":
            return {"ended": "offline"}
        if seen and seen["unread"] and seen["newest"] > after and not keep:
            return {"ended": "new mail", "unread": seen["unread"], "newest": seen["newest"]}
        sleep(BEAT)
