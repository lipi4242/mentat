"""A PATH for the bug-report tests that has git and no `gh`. /usr/bin is not such a PATH: on most Linux
machines gh lives there, and a test then talks to GitHub with the user's own login."""
import os
import pathlib
import shutil
import tempfile


def path():
    if os.name == "nt":  # a symlink needs extra rights there, and gh has its own folder
        return os.path.dirname(shutil.which("git"))
    folder = pathlib.Path(tempfile.mkdtemp())
    (folder / "git").symlink_to(shutil.which("git"))
    return str(folder)


def env(**extra):
    """The caller's environment without gh and without a GitHub token."""
    out = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN")}
    return dict(out, PATH=path(), **extra)
