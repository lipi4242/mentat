#!/usr/bin/env python3
"""Every text file and child process in the engine is read and written as UTF-8 by name:
without it Python takes the Windows code page, and "ő" is a crash or a wrong letter there.

Compatible with both pytest and direct execution (stdlib unittest).
"""
from __future__ import annotations

import ast
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))

import anytime_engine  # noqa: E402

#: released on its own, with the owner's yes: its line is fixed there
_APART = {"anytime_engine/setup.py"}
_TEXT = {"read_text": 0, "write_text": 1, "open": None, "fdopen": None}


def _binary(call: ast.Call) -> bool:
    values = [*call.args, *(k.value for k in call.keywords if k.arg == "mode")]
    return any(isinstance(v, ast.Constant) and isinstance(v.value, str) and "b" in v.value and len(v.value) < 4 for v in values)


def unnamed(tree: ast.AST) -> list[int]:
    """Lines of text input or output whose encoding is not named."""
    found = []
    for c in (n for n in ast.walk(tree) if isinstance(n, ast.Call)):
        name = c.func.attr if isinstance(c.func, ast.Attribute) else getattr(c.func, "id", "")
        owner = getattr(getattr(c.func, "value", None), "id", "")
        keys = {k.arg: k.value for k in c.keywords}
        child = getattr(keys.get("text"), "value", False) is True
        file = name in _TEXT and owner not in ("os", "private_io") or name == "fdopen"
        if "encoding" not in keys and (child or file and not _binary(c)):
            found.append(c.lineno)
    return found


class Utf8(unittest.TestCase):
    def test_every_text_read_and_write_names_its_encoding(self):
        bad = [f"{p.relative_to(SRC)}:{n}" for p in sorted(SRC.rglob("*.py")) if p.relative_to(SRC).as_posix() not in _APART
               for n in unnamed(ast.parse(p.read_text(encoding="utf-8")))]
        self.assertEqual(bad, [])

    def test_the_check_sees_each_shape(self):
        for code in ("p.read_text()", "p.write_text(x)", "open(p)", "open(p, 'a')", "os.fdopen(fd, 'w')", "run(c, text=True)"):
            self.assertEqual(unnamed(ast.parse(code)), [1], code)
        for code in ("p.read_text(encoding='utf-8')", "open(p, 'rb')", "os.open(p, f)", "private_io.write_text(p, x)", "run(c)"):
            self.assertEqual(unnamed(ast.parse(code)), [], code)

    def test_the_streams_speak_utf8_on_windows_only(self):
        for system, expected in (("nt", "utf-8"), ("posix", "cp1250")):
            s = io.TextIOWrapper(io.BytesIO(), encoding="cp1250")
            with mock.patch.multiple(sys, stdin=s, stdout=s, stderr=s):
                anytime_engine.utf8_streams(system)
            self.assertEqual(s.encoding, expected)


if __name__ == "__main__":
    unittest.main()
