"""A titok-eszközök (`fleet secrets`) helyei. Írni a titok_iras dirfd-láncos függvényeivel kell.

    base()                 ~/.mentat/titkok/ (leltar.json, nyugtak.jsonl, nyugta-so, jovahagyas/<id>.json)
    receipt_salt()         a nyugta-lenyomat (HMAC) boxonkénti sója: első használatkor készül, 0600
    agent_roots(agent)     ahol egy ágens titkai laknak: repó, ~/.config/<a>/, ~/.claude-<a>/, <repó>/.mentat/
    unit_env_files(agent)  a systemd --user unitok `EnvironmentFile=` sorai, amik az ágenshez tartoznak

A ~/.mentat/ a kapu védett útja (security/eszkozok/identitas/vedett_ut.py): az ágens Write/Edit
eszköze nem írhatja, csak ez a kód.
"""
from __future__ import annotations
import os
import re
import secrets
import stat
from pathlib import Path

from fleet import RegistryNotConfigured


def base(home: Path | None = None) -> Path:
    return Path(home or Path.home()) / ".mentat" / "titkok"


def inventory_path(home: Path | None = None) -> Path:
    return base(home) / "leltar.json"


def receipts_path(home: Path | None = None) -> Path:
    return base(home) / "nyugtak.jsonl"


def receipt_salt_path(home: Path | None = None) -> Path:
    return base(home) / "nyugta-so"


def _read_salt(home: Path, p: Path) -> bytes:
    """A dirfd-láncon olvas (titok_iras._parent): symlinkre cserélt szülőmappán át idegen sót nem fogad el."""
    from fleet import titok_iras as W  # körkörös import: a titok_iras ezt a modult importálja
    with W._parent(home, p) as (dfd, name):
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0), dir_fd=dfd)  # symlink: ELOOP
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_mode & 0o077 or st.st_uid != os.getuid():
            raise OSError(f"a nyugta-só nem saját, 0600-as szabályos fájl: {p}")
        data = os.read(fd, 4096)
    finally:
        os.close(fd)
    if len(data) < 32:
        raise OSError(f"a nyugta-só sérült (rövid): {p}")
    return data


def receipt_salt(home: Path | None = None) -> bytes:
    """A só: ha nincs, 32 véletlen bájt kerül a helyére egyben (titok_iras.create_new: dirfd-lánc,
    ideiglenes 0600-as fájl + link; két párhuzamos első használatból egy nyer, félkész sót senki nem olvas).
    Hibás vagy idegen só, vagy symlinkre cserélt mappa az úton: OSError, csendes újragenerálás nincs
    (az a régi nyugtákat elárvítaná)."""
    from fleet import titok_iras as W
    home = Path(home or Path.home())
    p = receipt_salt_path(home)
    try:
        return _read_salt(home, p)
    except FileNotFoundError:
        W.create_new(home, p, secrets.token_bytes(32))
        return _read_salt(home, p)


def approvals_dir(home: Path | None = None) -> Path:
    return base(home) / "jovahagyas"


def agent_repo(agent: str, home: Path | None = None) -> Path | None:
    """A registry `workdir`-je; registry nélkül ~/<ágens>, ha létezik."""
    h = Path(home or Path.home())
    try:
        from fleet import registry as reg
        e = reg.get_agent(agent)
    except (RegistryNotConfigured, OSError, ValueError):
        e = None
    if e and e.get("workdir"):
        return Path(str(e["workdir"]).replace("%h", str(h)))
    guess = h / agent
    return guess if guess.is_dir() else None


def agent_roots(agent: str, repo: Path | None = None, home: Path | None = None) -> list[tuple[str, Path]]:
    h = Path(home or Path.home())
    repo = repo or agent_repo(agent, h)
    out = [("repó", repo)] if repo else []
    out += [("config", h / ".config" / agent), ("claude", h / f".claude-{agent}")]
    out += [("mentat", repo / ".mentat")] if repo else []
    return [(k, p) for k, p in out if p.is_dir()]


ENVFILE = re.compile(r"^\s*EnvironmentFile\s*=\s*-?(.+?)\s*$")


def unit_env_files(agent: str, home: Path | None = None) -> list[Path]:
    h = Path(home or Path.home())
    udir = h / ".config" / "systemd" / "user"
    files = [p for p in udir.glob(f"{agent}*.service")] + list(udir.glob(f"{agent}*.service.d/*.conf"))
    out = []
    for u in sorted(files):
        try:
            text = u.read_text(errors="replace")
        except OSError:
            continue
        for line in text.splitlines():
            m = ENVFILE.match(line)
            if m:
                out.append(Path(m.group(1).replace("%h", str(h)).replace("${HOME}", str(h))))
    return sorted(set(out))


def claude_roots(home: Path) -> list[Path]:
    """Minden ~/.claude* gyökér egyszer; a symlinkelt a valódi helyén, a HOME-on kívüli soha."""
    dirs, out = [p for p in home.glob(".claude*") if p.is_dir()], {home / ".claude"}
    for p in sorted(dirs, key=Path.is_symlink):
        if p.resolve() not in {q.resolve() for q in out} and p.resolve().is_relative_to(home.resolve()):
            out.add(p.resolve() if p.is_symlink() else p)
    cfg = os.environ.get("CLAUDE_CONFIG_DIR")
    if cfg and Path(cfg).resolve().is_relative_to(home.resolve()):  # a megadott HOME-on kívülre soha
        out.add(Path(cfg))
    return sorted(out)
