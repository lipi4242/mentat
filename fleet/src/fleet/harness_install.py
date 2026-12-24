"""A Mentat két bővítménye a Pi-be és az OpenCode-ba, minden projektre: a jelentő és a védelem.

    python3 -m fleet.harness_install pi opencode [--remove | --check]

Két saját mappát ír vagy töröl (`mentat`: jelentés a Home-nak, `mentat-gates`: a biztonsági kapuk teljes
másolata), azon a helyen, ahonnan a program magától betölti; más bővítményhez és beállításhoz nem nyúl.
A már nyitott ablakok a következő indításkor kezdenek jelenteni, a védelem is akkor él bennük.
A --check a telepített másolatot a valódi programban próbálja ki (harness_check.py).
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

from fleet import PLUGIN_DIR, harness_check

SOURCE = Path(__file__).parent / "harness"
TARGET = {"pi": ".pi/agent/extensions/mentat", "opencode": ".config/opencode/plugins/mentat"}
GATES = "mentat-gates"
OWN = {"mentat": "mentat-report", GATES: GATES}  # mappa → a package.json neve: erről ismerjük meg a sajátunkat
WINDOWS = "Windowson a Pi és az OpenCode védelme még nem működik, ezért nem telepítem: minden műveletüket letiltaná."
MOVED = {"pi": ("PI_CODING_AGENT_DIR",), "opencode": ("XDG_CONFIG_HOME", "OPENCODE_CONFIG_DIR")}


def folders(home: Path, harness: str) -> list[Path]:
    report = home / TARGET[harness]
    return [report, report.with_name(GATES)]


def ours(folder: Path) -> bool:
    try:
        return json.loads((folder / "package.json").read_text(encoding="utf-8"))["name"] == OWN[folder.name]
    except (OSError, ValueError, KeyError, TypeError):
        return False


def _gates(folder: Path) -> None:
    """A kapuk önálló másolata: az adapter, a hooks.json és a szabályok, a tesztek nélkül."""
    skip = shutil.ignore_patterns("test", "test_*", "tmpclean.py", "__pycache__", "*.md")
    shutil.copytree(PLUGIN_DIR / "harness", folder / "harness", ignore=skip)
    shutil.copytree(PLUGIN_DIR / "hooks" / "identitas", folder / "hooks" / "identitas", ignore=skip)
    shutil.copy(PLUGIN_DIR / "hooks" / "hooks.json", folder / "hooks" / "hooks.json")
    (folder / "package.json").write_text(json.dumps({
        "name": GATES, "private": True, "type": "module", "exports": {"./server": "./harness/opencode/index.js"},
        "pi": {"extensions": ["./harness/pi/index.js"]}}, indent=2) + "\n", encoding="utf-8")


def _build(folder: Path) -> list[Path]:
    new = [folder / "mentat", folder / GATES]
    shutil.copytree(SOURCE, new[0])
    new[1].mkdir()
    _gates(new[1])
    return new


def _content(folder: Path) -> dict[str, bytes]:
    return {str(f.relative_to(folder)): f.read_bytes() for f in folder.rglob("*") if f.is_file() and "__pycache__" not in f.parts}


def state(home: Path, harness: str) -> str:
    """`none`: nincs telepítve; `old`: hiányos, vagy nem ennek a Mentatnak a másolata; `fresh`: egyezik vele."""
    both = folders(home, harness)
    if not any(f.exists() for f in both):
        return "none"
    with tempfile.TemporaryDirectory(prefix="mentat-") as tmp:
        return "fresh" if all(_content(a) == _content(b) for a, b in zip(_build(Path(tmp)), both)) else "old"


def works(system: str = os.name) -> bool:
    """A kapuk `/bin/sh`-val indulnak. Windowson ilyen nincs, és az a kapu, amelyik nem indul el, mindent letilt."""
    return system != "nt"


def apply(home: Path, harness: str, remove: bool = False) -> list[Path]:
    if not remove and not works():
        raise SystemExit(WINDOWS)
    both = folders(home, harness)
    for folder in both:  # előbb mindkettő, hogy félbe ne maradjon
        if folder.is_symlink() or (folder.exists() and not ours(folder)):
            raise SystemExit("Nem nyúlok hozzá, mert nem a Mentaté: %s" % folder)
    if remove:
        for folder in both:
            shutil.rmtree(folder, ignore_errors=False) if folder.exists() else None
        return both
    parent = both[0].parent
    parent.mkdir(parents=True, exist_ok=True)
    # a bővítménymappa MELLETT készül el, és kész állapotban kerül a helyére: fél másolatot a program nem tölt be
    with tempfile.TemporaryDirectory(prefix=".mentat-", dir=parent.parent) as tmp:
        for fresh, folder in zip(_build(Path(tmp)), both):
            if folder.exists():
                folder.rename(Path(tmp) / ("regi-" + folder.name))
            fresh.rename(folder)
    return both


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("harness", nargs="+", choices=sorted(TARGET))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--remove", action="store_true")
    mode.add_argument("--check", action="store_true")
    a = parser.parse_args(argv)
    home, ok = Path.home(), True
    for harness in dict.fromkeys(a.harness):
        if a.check:
            on, why = harness_check.check(home, harness, folders(home, harness)[1])
            print("%s: a védelem %s (%s)" % (harness, {True: "BE van kapcsolva", False: "NINCS bekapcsolva"}.get(
                on, "állapota ISMERETLEN"), why))
            if state(home, harness) == "old":
                print("  Régebbi másolat, mint ez a Mentat. Futtasd újra --check nélkül.")
                on = False
            ok = ok and on is True
        else:
            for folder in apply(home, harness, a.remove):
                print("%s: %s" % ("Eltávolítva" if a.remove else "Telepítve", folder))
        for var in MOVED[harness]:
            if os.environ.get(var) and not a.remove:
                print("  Figyelem: itt a %s máshová mutat (%s); ami ebből a környezetből indul, az nem ezt a "
                      "telepítést tölti be." % (var, os.environ[var]))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
