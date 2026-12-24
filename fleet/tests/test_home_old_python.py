"""A Home, a közös tábla és a védelem telepítője a Mac saját Pythonján (3.9) is elindul.

Az `X | None` annotáció 3.9-en csak a `from __future__ import annotations` mellett nem hiba; egyetlen
modul nélküle az egész csomagot elviszi, mert a `fleet/__init__.py`-t mindegyik betölti.
"""
import ast
from pathlib import Path
import unittest

SRC = Path(__file__).resolve().parents[1] / "src" / "fleet"
STARTS = ("home_reader", "home_service", "home_publish", "harness_install", "pair")


def tree(name):
    path = SRC / (name + ".py")
    return ast.parse(path.read_text(encoding="utf-8")) if path.is_file() else None


def loaded(name, seen):
    """A modul és minden, amit a csomagból betölt."""
    found = tree(name)
    if name in seen or found is None:
        return seen
    seen.add(name)
    for n in ast.walk(found):
        if isinstance(n, ast.ImportFrom) and (n.module or "").split(".")[0] == "fleet":
            for x in [n.module.partition(".")[2]] if "." in n.module else [a.name for a in n.names]:
                loaded(x, seen)
    return seen


def breaks(found):
    """Van-e kiértékelt `|` egy annotációban."""
    if any(isinstance(n, ast.ImportFrom) and n.module == "__future__" for n in found.body):
        return False
    marks = [a for n in ast.walk(found) for a in (getattr(n, "annotation", None), getattr(n, "returns", None)) if a]
    return any(isinstance(b, ast.BinOp) and isinstance(b.op, ast.BitOr) for a in marks for b in ast.walk(a))


class OldPython(unittest.TestCase):
    def test_nothing_the_page_loads_needs_a_newer_python(self):
        names = {"__init__"}
        for start in STARTS:
            loaded(start, names)
        self.assertIn("home_model", names)
        self.assertEqual(sorted(n for n in names if breaks(tree(n))), [])

    def test_the_check_sees_the_fault(self):
        self.assertTrue(breaks(ast.parse("def f(a: int | None): pass")))
        self.assertFalse(breaks(ast.parse("from __future__ import annotations\ndef f(a: int | None): pass")))


if __name__ == "__main__":
    unittest.main()
