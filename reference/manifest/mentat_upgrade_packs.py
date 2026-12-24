"""What of the USER's own code the new engine would refuse, read from the files alone (nothing imported).

retired_imports: their files that import an engine module the new engine no longer has (a warning).
refused_packs: their own concern packs whose declared engine range stops below the new version. One
refused pack stops the whole tick, so the upgrade asks for the wider range first.
"""
import ast
import os
import pathlib
import re

RETIRED = ("calendar_reconcile",)  # engine modules a re-sync removes (engine/release/sync-to.sh)
SHIPPED = {"anytime_cases", "anytime_todo", "anytime_bekotes", "anytime_calendar"}  # the sync moves these


def retired_imports(root, skip):
    """Files outside the engine that import a module the new engine no longer has."""
    out = []
    for d, dirs, names in os.walk(root):
        dirs[:] = [x for x in dirs if x not in skip]
        for n in names:
            if n.endswith((".py", ".sh")):
                p = pathlib.Path(d) / n
                text = p.read_text(encoding="utf-8", errors="replace")
                if any(re.search(r"anytime_engine[.\s].*%s|%s.*anytime_engine" % (m, m), text) for m in RETIRED):
                    out.append(p.relative_to(root).as_posix())
    return sorted(out)


def _range(init):
    """The literal ANYTIME_PLUGIN["engine"] of a pack, or None (computed or missing: the engine judges it)."""
    try:
        for node in ast.parse(init.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "ANYTIME_PLUGIN":
                spec = ast.literal_eval(node.value).get("engine")
                return spec if isinstance(spec, str) else None
    except (OSError, ValueError, SyntaxError, AttributeError):
        pass
    return None


def _parts(v):
    return tuple(int(x) for x in (v.split(".") + ["0", "0"])[:3])


def refused_packs(root, packs, version):
    """[(file, declared range)] of the USER's own packs that stop below `version`."""
    out = []
    for pack in packs:
        if pack in SHIPPED:
            continue
        init = pathlib.Path(root).joinpath(*pack.split("."), "__init__.py")
        spec = _range(init) or ""
        if any(_parts(v) <= _parts(version) for v in re.findall(r"<\s*(\d+(?:\.\d+){1,2})", spec)):
            out.append((init.relative_to(root).as_posix(), spec))
    return out


def problem(root, packs, version):
    """The blocker text, or None. The wider range also loads with the engine they have now."""
    bad = refused_packs(root, packs, version)
    if not bad:
        return None
    major, minor, _ = _parts(version)
    return ("your own concern pack does not accept engine %s, and one refused pack stops every tick: %s — widen "
            'its "engine" range to "<%d.%d", check that the pack still works, commit it, then run plan again'
            % (version, ", ".join("%s (%s)" % b for b in bad), major, minor + 1))
