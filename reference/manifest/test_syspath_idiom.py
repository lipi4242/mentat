"""One sys.path idiom in the tools: our own folder goes FIRST, and no module of ours shadows the stdlib.

The tools run from a flat folder copied into the user's repo (.mentat/bin/), some as `python3 -I
<tool>`, some without -I. Each puts its own folder first with `sys.path.insert(0, <folder>)`: with
-I that insert is what puts it there, without -I Python already did (sys.path[0]) and the insert
keeps it so.

Why first, not at the end (this departs from the ticket's first reasoning): whoever can write into
.mentat/bin/ can rewrite the guard itself, so putting that folder first opens nothing new. The
threat is a same-named module planted in a user-writable site-packages: appended, our folder would
lose to it. The one risk of going first, one of our modules shadowing a stdlib module, is closed
by the second check: no module or package name in manifest/ or bekotes/ may be a stdlib name.
"""
import _tmp_run  # noqa: F401  (first: every temp folder of the run is removed at exit)
import pathlib
import re
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
DIRS = (HERE, HERE.parent / "bekotes")
# Any sys.path change other than insert(0, ...): append, extend, +=, a slice, a new list, insert(n).
OTHER = re.compile(r"sys\.path\.(?:append|extend)\(|sys\.path\s*\+=|sys\.path\[[^\]]*\]\s*=(?!=)"
                   r"|sys\.path\s*=(?!=)|sys\.path\.insert\((?!\s*0\s*,)")
# "dir/file.py": "why". Only temporary entries: a new one needs a reason and a review, and the
# test below fails as soon as an entry is no longer needed.
_OPEN = "still the append form: another open change edits this file; converted right after it"
EXCEPTIONS = {"manifest/mentat_bugreport.py": _OPEN, "manifest/mentat_bugreport_redact.py": _OPEN}
# Forbidden module names: the stdlib, written out because sys.stdlib_module_names only exists from
# 3.10 and shrinks as modules are removed (3.12, 3.13), plus the two that `site` imports itself.
STDLIB = frozenset("""
abc aifc annotationlib antigravity argparse array ast asynchat asyncio asyncore atexit audioop base64
bdb binascii binhex bisect builtins bz2 cProfile calendar cgi cgitb chunk cmath cmd code codecs codeop
collections colorsys compileall compression concurrent configparser contextlib contextvars copy copyreg
crypt csv ctypes curses dataclasses datetime dbm decimal difflib dis distutils doctest email encodings
ensurepip enum errno faulthandler fcntl filecmp fileinput fnmatch formatter fractions ftplib functools
gc genericpath getopt getpass gettext glob graphlib grp gzip hashlib heapq hmac html http idlelib
imaplib imghdr imp importlib inspect io ipaddress itertools json keyword lib2to3 linecache locale
logging lzma macpath mailbox mailcap marshal math mimetypes mmap modulefinder msilib msvcrt
multiprocessing netrc nis nntplib nt ntpath nturl2path numbers opcode operator optparse os ossaudiodev
parser pathlib pdb pickle pickletools pipes pkgutil platform plistlib poplib posix posixpath pprint
profile profiling pstats pty pwd py_compile pyclbr pydoc pydoc_data pyexpat queue quopri random re
readline reprlib resource rlcompleter runpy sched secrets select selectors shelve shlex shutil signal
site smtpd smtplib sndhdr socket socketserver spwd sqlite3 ssl stat statistics string stringprep struct
subprocess sunau symbol symtable sys sysconfig syslog tabnanny tarfile telnetlib tempfile termios
textwrap this threading time timeit tkinter token tokenize tomllib trace traceback tracemalloc tty
turtle turtledemo types typing unicodedata unittest urllib uu uuid venv warnings wave weakref webbrowser
winreg winsound wsgiref xdrlib xml xmlrpc zipapp zipfile zipimport zlib zoneinfo
""".split()) | frozenset(getattr(sys, "stdlib_module_names", ())) | {"sitecustomize", "usercustomize"}


def modules():
    for d in DIRS:
        for p in sorted(d.glob("*.py")):
            if not p.name.startswith("test_"):
                yield d, p


def offenders():
    found = []
    for d, p in modules():
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if OTHER.search(line.split("#", 1)[0]):
                found.append("%s/%s:%d" % (d.name, p.name, n))
    return found


class SysPathIdiom(unittest.TestCase):
    def test_every_tool_puts_its_folder_first(self):
        left = [o for o in offenders() if o.rsplit(":", 1)[0] not in EXCEPTIONS]
        self.assertEqual(left, [], "use sys.path.insert(0, <folder>), see this file's docstring")

    def test_every_exception_is_still_needed(self):
        live = {o.rsplit(":", 1)[0] for o in offenders()}
        self.assertEqual(sorted(set(EXCEPTIONS) - live), [])

    def test_the_pattern_sees_every_other_form(self):
        for bad in ("sys.path.append(x)", "sys.path.extend([x])", "sys.path += [x]", "sys.path[:0] = [x]",
                    "sys.path = [x] + sys.path", "sys.path.insert(1, x)", "sys.path.insert(len(sys.path), x)"):
            self.assertTrue(OTHER.search(bad), bad)
        for ok in ("sys.path.insert(0, x)", "sys.path.insert( 0 , x)", "if x not in sys.path:", "sys.path == y"):
            self.assertFalse(OTHER.search(ok), ok)


class NoStdlibNames(unittest.TestCase):
    def test_no_module_or_package_of_ours_has_a_stdlib_name(self):
        ours = [(d, p.stem) for d, p in modules()]
        ours += [(d, p.name) for d in DIRS for p in d.iterdir() if p.is_dir() and not p.name.startswith("__")]
        clash = sorted("%s/%s" % (d.name, n) for d, n in ours if n in STDLIB)
        self.assertEqual(clash, [])

    def test_the_list_knows_the_names_that_matter(self):
        for name in ("json", "secrets", "email", "string", "distutils", "imp", "cgi", "sitecustomize"):
            self.assertIn(name, STDLIB)


if __name__ == "__main__":
    unittest.main()
