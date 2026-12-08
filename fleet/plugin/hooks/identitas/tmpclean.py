"""Test helper: a temp folder that is removed when the test ends, even with a read-only tree
(an installed hook copy) inside it. A bare tempfile.mkdtemp() leaves the folder behind."""
import os
import shutil
import stat
import tempfile


def _unlock(func, path, exc):
    if issubclass(exc[0], FileNotFoundError):  # already removed by the test's own cleanup
        return
    parent = os.path.dirname(path)
    os.chmod(parent, os.stat(parent).st_mode | stat.S_IRWXU)
    if os.path.isdir(path) and not os.path.islink(path):
        os.chmod(path, os.stat(path).st_mode | stat.S_IRWXU)
        shutil.rmtree(path, onerror=_unlock)
    else:
        func(path)


def rm_rw(path):
    shutil.rmtree(path, onerror=_unlock)


def mkdtemp(test):
    path = tempfile.mkdtemp()
    test.addCleanup(rm_rw, path)
    return path
