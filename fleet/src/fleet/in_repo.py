"""Almappás ágens a fő flotta-repóban (`fleet new-agent --in-repo`).

A fő repó gyökerében csak a generált, semleges CLAUDE.md él (`fleet map render --root`); minden
ágens egy almappa. A Claude Code felfelé haladva betölti a gyökér-fájlt, a testvérmappákét nem.
A boxra sparse-checkout viszi ki: a gyökér-CLAUDE.md és a saját mappa, semmi más (a gyökér
`.claude/` sem). Ágensmappán belül nem lehet worktree, mert megörökli a personát.
"""
from __future__ import annotations
import re
from pathlib import Path

from fleet import fleet_root
from fleet.names import is_valid_agent_name
from fleet.txn import run_cmd

_SUBDIR = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
AGENT_MARKERS = ("AGENTS.md", ".claude/fleet.json")


def toplevel(path: Path, run=run_cmd) -> Path | None:
    """A git munkafa gyökere, ha a mappa (vagy almappa) egy git repón belül van."""
    r = run(["git", "-C", str(path), "rev-parse", "--show-toplevel"])
    return Path(r.stdout.strip()).resolve() if r.returncode == 0 and r.stdout.strip() else None


def sparse_patterns(subdir: str) -> list[str]:
    return ["/CLAUDE.md", f"/{subdir}/"]


def sparse_clone(src: str, dest: Path, subdir: str, run=run_cmd) -> dict:
    """Klón, amelyben csak a gyökér-CLAUDE.md és az `subdir` mappa van kint (non-cone sparse)."""
    if not _SUBDIR.match(subdir or "") or subdir == ".git":
        return {"ok": False, "error": f"nem érvényes almappa: {subdir!r} (egy szintű mappanév kell)"}
    dest = Path(dest)
    steps = [["git", "clone", "-q", "--no-checkout", src, str(dest)],
             ["git", "-C", str(dest), "sparse-checkout", "set", "--no-cone", *sparse_patterns(subdir)],
             ["git", "-C", str(dest), "checkout", "-q"]]
    for cmd in steps:
        r = run(cmd)
        if r.returncode != 0:
            return {"ok": False, "error": f"{' '.join(cmd[:4])}: {(r.stderr or r.stdout).strip()[:300]}"}
    return {"ok": True, "dest": str(dest), "patterns": sparse_patterns(subdir)}


def _postcheck(main: Path, name: str, fmap: dict | None) -> list[tuple[str, bool, str]]:
    agent = main / name
    out = [("a mappa a fő repóban", toplevel(agent) == main.resolve(), str(agent))]
    for rel in (".claude/fleet.json", ".claude/rules/fleet.md"):
        out.append((rel, (agent / rel).is_file(), str(agent / rel)))
    text = (main / "CLAUDE.md").read_text(encoding="utf-8") if (main / "CLAUDE.md").is_file() else ""
    ok = fmap is not None and fleet_root.parse_hash(text) == fleet_root.source_hash(fmap)
    return out + [("a gyökér-CLAUDE.md a térképből generált", ok, "fleet map check --root" if fmap is not None
                   else "a flottatérkép nem olvasható (FLEET_REGISTRY)")]


def new_agent(main: Path, name: str, *, fmap: dict | None = None, join_fn=None, run=run_cmd) -> dict:
    """Az ágens a fő repó `name` almappájába kerül, és belép a flottába. Nem commitol, a registryhez
    nem nyúl; a meglévő ágensek mappái érintetlenek."""
    main = Path(main).resolve()
    if not is_valid_agent_name(name):
        return {"ok": False, "error": f"nem érvényes ágensnév: {name!r}"}
    if toplevel(main, run) != main:
        return {"ok": False, "error": f"a fő repó nem git repó gyökere: {main}"}
    text = (main / "CLAUDE.md").read_text(encoding="utf-8") if (main / "CLAUDE.md").is_file() else ""
    if fleet_root.parse_hash(text) is None:
        return {"ok": False, "error": f"a gyökérben nincs generált CLAUDE.md; előbb: fleet map render --root --repo {main}"}
    agent = main / name
    if agent.exists():
        return {"ok": False, "error": f"a mappa már létezik: {agent}"}
    if join_fn is None:
        from fleet.join import join as join_fn
    agent.mkdir()
    try:
        joined = join_fn(agent, agent=name)
    except Exception as e:  # a join tranzakciós; az üres mappát mi takarítjuk
        if not any(agent.iterdir()):
            agent.rmdir()
        return {"ok": False, "error": f"join: {e}"}
    if fmap is None:
        from fleet.fleet_place_cli import _load
        try:
            fmap = _load()[0]
        except (OSError, ValueError):
            fmap = None
    checks = _postcheck(main, name, fmap)
    return {"ok": all(ok for _, ok, _ in checks), "agent": name, "path": str(agent), "join": joined, "postcheck": checks}


def worktrees_inside_agents(root: Path, run=run_cmd) -> list[Path]:
    """A fő repó azon worktree-i, amelyek egy ágensmappán belül vannak (a gyökér maga nem ágens)."""
    root = Path(root).resolve()
    r = run(["git", "-C", str(root), "worktree", "list", "--porcelain"])
    if r.returncode != 0:
        return []
    out = []
    for line in r.stdout.splitlines():
        if not line.startswith("worktree "):
            continue
        wt = Path(line[9:]).resolve()
        if wt == root or root not in wt.parents:
            continue
        for d in wt.parents:
            if d == root:
                break
            if any((d / m).exists() for m in AGENT_MARKERS):
                out.append(wt)
                break
    return out
