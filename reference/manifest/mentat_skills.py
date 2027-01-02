#!/usr/bin/env python3
"""The brain's skills as native Claude Code skills: .claude/skills/<name>/SKILL.md, the USER's language.

    python3 mentat_skills.py --lang hu|en [--repo .]   # install or update; mentat_scaffold.py calls it

The source is the release's skills/<name>/SKILL.<lang>.md, and the skill's own <file>.<lang>.md files
that go beside it (backlog: verbs, ac-form): in an installed brain the copy the curl
step put in .mentat/bin/skills/ (checked against release.json by mentat_verify.py before anything
runs), in the dev tree the release's own skills/. No network. .mentat/state/skills.json records the
sha256 each skill was installed with: an untouched skill is replaced by a newer release, a skill the
USER edited is kept, and the run says where the new version is and how to see the difference.
Without .mentat/ (a bare scaffold) nothing is recorded, so a differing skill is always kept.
"""
import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows: a pipe is the ANSI code page, not UTF-8
    getattr(_s, "reconfigure", lambda **k: None)(encoding="utf-8", errors="replace")

HERE = pathlib.Path(__file__).resolve().parent
SKILLS = ("develop", "subagent", "status-mentat", "backlog", "model-mentat", "bug-report", "terv")
RENAMED = {"model": "model-mentat", "status": "status-mentat"}  # Claude Code has a /model and a /status of its own, and those win
STATE = pathlib.Path(".mentat") / "state" / "skills.json"
MOVED = "skill:  a %s új neve: %s; a régit %s"
KEPT = "a %s kézzel módosult, nem írtam felül; az új változat: %s (eltérés: diff -u %s %s)"


def source_dir():
    for d in (HERE / "skills", HERE.parent.parent / "skills"):
        if d.is_dir():
            return d
    return None


def rel(name):
    return pathlib.Path(".claude") / "skills" / name / "SKILL.md"


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _state(root):
    try:
        got = json.loads((root / STATE).read_text(encoding="utf-8"))
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def _put(root, state, log, key, new_path, where):
    """Write one file unless the USER edited it since we installed it (then keep it and say so)."""
    new, dst = new_path.read_bytes(), root / where
    if dst.is_file():
        have = _sha(dst.read_bytes())
        if have == _sha(new):
            state[key] = have
            return
        if have != state.get(key):  # not what we installed: the USER's own text
            log.append(KEPT % (where, new_path, where, new_path))
            return
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(new)
    state[key] = _sha(new)
    log.append("skill:  %s" % where)


def _retire(root, state, log):
    """A renamed skill leaves its old folder, unless the USER edited it (then it stays, and we say so)."""
    for old, new in RENAMED.items():
        have, was = root / rel(old), state.pop(old, None)
        if was and have.is_file() and (root / rel(new)).is_file():
            mine = _sha(have.read_bytes()) != was
            if not mine:
                have.unlink()
                if not any(have.parent.iterdir()):
                    have.parent.rmdir()
            log.append(MOVED % (rel(old).as_posix(), new, "te módosítottad, ezért meghagytam" if mine else "töröltem"))


def retired(root):
    """The old paths that are gone from the folder but still in git: the same commit removes them."""
    gone = [r for r in (rel(n).as_posix() for n in RENAMED) if not (root / r).exists()]
    try:
        got = subprocess.run(["git", "-C", str(root), "ls-files", "--", *gone], capture_output=True, text=True, encoding="utf-8")
    except OSError:
        return []
    return got.stdout.splitlines() if gone else []


def siblings(src, name, lang):
    """The skill's own files that go beside its SKILL.md (backlog: verbs, ac-form)."""
    return [f for f in sorted(src.joinpath(name).glob("*.%s.md" % lang)) if not f.name.startswith("SKILL.")]


def written(lang, src=None):
    """Every path install() may write, for the scaffold's own-files commit."""
    src = pathlib.Path(src) if src else source_dir()
    sib = [(rel(n).parent / f.name).as_posix() for n in SKILLS for f in siblings(src, n, lang)] if src else []
    return [rel(n).as_posix() for n in SKILLS] + sib


def install(root, lang, src=None):
    """Write the missing or untouched skills; keep an edited one and say so. Returns the log lines."""
    root, src = pathlib.Path(root), pathlib.Path(src) if src else source_dir()
    if src is None:
        return ["WARNING the skills are not next to the tools - rerun step 1, they are not installed"]
    state, log = _state(root), []
    for name in SKILLS:
        new_path = src / name / ("SKILL.%s.md" % lang)
        if not new_path.is_file():
            log.append("WARNING %s is missing - the %s skill is not installed" % (new_path, name))
            continue
        _put(root, state, log, name, new_path, rel(name))
        for f in siblings(src, name, lang):
            _put(root, state, log, "%s/%s" % (name, f.name), f, rel(name).parent / f.name)
    _retire(root, state, log)
    if (root / ".mentat").is_dir():  # an installed brain; a bare scaffold gets no state folder
        (root / STATE).parent.mkdir(exist_ok=True)
        (root / STATE).write_bytes((json.dumps(state, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    return log


def missing(root):
    return [str(rel(n)) for n in SKILLS if not (pathlib.Path(root) / rel(n)).is_file()]


def main(argv=None):
    p = argparse.ArgumentParser(prog="mentat_skills.py")
    p.add_argument("--lang", required=True, choices=["hu", "en"])
    p.add_argument("--repo", default=".")
    a = p.parse_args(argv)
    print("\n".join(install(pathlib.Path(a.repo), a.lang)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
