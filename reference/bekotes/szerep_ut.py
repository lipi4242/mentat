"""One path, compared the same way everywhere: written, resolved, lowercased (szerep_kint and the gates)."""
import os

from szerep_bash import NT, win_path


def _fs(p):
    """The path with "/" separators on every OS (Windows: C:/Users/x), ~ expanded."""
    return win_path(os.path.expanduser(win_path(str(p), NT)), NT)


def forms(p):
    """Written and resolved form, case kept: what an ALLOW matches (Codex: no lowercase identity)."""
    p = _fs(p)
    return {win_path(os.path.normpath(p), NT), win_path(os.path.realpath(p), NT)}


def under(f, base):
    return f == base or f.startswith(base.rstrip("/") + "/")


def real(p):
    """Resolved and lowercased: what a DENY matches (conservative on case-insensitive disks)."""
    return win_path(os.path.realpath(_fs(p)), NT).lower()


def exact(p):
    return win_path(os.path.realpath(_fs(p)), NT)
