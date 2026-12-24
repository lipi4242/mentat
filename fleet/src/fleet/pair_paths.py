"""Repository paths of a reservation: comparing them, and finding unreserved changes."""
import json
import os
import subprocess
import unicodedata


def private(info, system=os.name):
    """Only this account can open it. Windows reports neither owner nor mode: there the
    protection is the account's own folder, so keep the repository inside it."""
    return system == "nt" or (info.st_uid == os.getuid() and not info.st_mode & 0o077)


def folded(path):
    """Compare case- and Unicode-insensitively, by name only: another checkout may hold links."""
    return unicodedata.normalize("NFD", path.casefold()).rstrip("/") + "/"


def stored(row):
    return json.loads(row["paths"])


def normalized(root, path):
    if (not path or path.startswith("/") or "\\" in path or
            any(ord(c) < 32 for c in path)):
        raise ValueError("relative repository path required")
    current = root
    for part in path.split("/"):
        if part.casefold() in ("", ".", "..", ".git"):
            raise ValueError("invalid path component")
        current /= part
        if current.is_symlink():
            raise ValueError("reserve link-free paths only")
    return folded(path)


def covers(parent, child):
    return child.startswith(parent)


def check_changes(root, paths):
    # Disable rename detection so both endpoints need coverage.
    commands = (["diff", "--no-renames", "--name-only", "-z", "HEAD"],
                ["ls-files", "--others", "--exclude-standard", "-z"])
    for args in commands:
        for name in subprocess.check_output(["git", *args], cwd=root).decode().split("\0"):
            if name and not any(covers(p, normalized(root, name)) for p in paths):
                raise ValueError("unreserved change: " + name)
