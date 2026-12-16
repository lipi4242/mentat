"""A case's brain_ref is server data: it may only name a note (.md, no hidden segment) inside the repo.

An absolute path, a `..` segment, a `~` or drive prefix, or a symlink that
resolves outside the repo is not a brain file; the caller falls back to the
server's own context. Without this, whoever can write a case could make the
agent read any file it can access."""
import re
from pathlib import Path

import mentat_rules as rules


def _plain(parts):
    """A note: ends in .md, and no path segment is hidden (.env, .secrets/, .claude/)."""
    return bool(parts) and parts[-1].endswith(".md") and not any(p.startswith(".") for p in parts)


def resolve(root, ref):
    """The existing brain note `ref` names inside `root`, else None."""
    if not rules.path_inside_repo(ref) or not _plain(re.split(r"[\\/]+", ref)):
        return None
    path = Path(root) / ref
    try:
        real = path.resolve().relative_to(Path(root).resolve())   # symlinks followed, must stay inside
        if _plain(real.parts) and path.is_file():
            return path
    except (OSError, RuntimeError, ValueError):
        pass
    return None
