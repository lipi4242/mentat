"""Mi kerül a titok-leltárba (titok_leltar.py) — POZITÍV bizonyítékkal, a fájlmód egyedül soha.

    classify(p) -> "titok" | "atnezendo" | None

11-07 (11-07): a régi szabály minden 0600/0700-as fájlt titoknak vett. A motor mkstemp-pel ír
(→ 0600), a szkriptek gyakran 0700-asok, így a leltárba került a motor állapota, a review-state,
a travel-budget, egy útiterv, a `jobs/todo_poll.py` — és a titok-kapu megtagadta a futtatásukat.
A #48 csak a data/state/*.json-t vette ki (tünet). Most titok az, aminek
- a NEVE az (STRONG: *.env, *.pem, id_*, service-account, credentials; WORD: *key*, *token*,
  *secret*, *credential*, *passw* — kódon és SQL-en kívül),
- a TARTALMA az: privátkulcs-blokk, vagy titok-jellegű nevű kulcs/mező nem triviális értékkel
  (env, JSON, kódban literál `API_KEY = "…"`).
A privát, de bizonyíték nélküli fájl „átnézendő": a leltár kiírja, a kapu NEM tiltja. A unitok
`EnvironmentFile=` fájljai feltétel nélkül titkok (titok_leltar.scan veszi fel őket).
12-17: `nem_titok()` — a repó `nem-titok.txt`-jében PR-ral jelölt fájl kikerül a titkok közül, ha most
szabályos, ≤4 KiB, nem erős nevű, és se bizonyíték, se kulcs-alakú szó (≥20 jel, betű+szám) nincs benne.
"""
from __future__ import annotations
import re
import subprocess
from pathlib import Path

from fleet import titok_formatum as F

STRONG = re.compile(r"^(\.env.*|.*\.env(\..*)?|.*\.(pem|key|p12|pfx)|id_[a-z0-9]+|.*service[-_]?account.*\.json|"
                    r"\.?credentials.*)$", re.I)
WORD = re.compile(r"key|token|secret|credential|passw", re.I)
CODE_EXT = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".md", ".rst", ".sh", ".go", ".rs", ".rb",
            ".java", ".html", ".css", ".txt", ".lock", ".sql"}
CODE_SECRET = re.compile(r"""^[ \t]*(?:export[ \t]+)?[A-Za-z_]{0,80}?(?:key|token|secret|passw|credential)[A-Za-z_]{0,80}"""
                         r"""[ \t]*[:=]\s{0,80}["'][^"'\s$]{8,}["']""", re.I | re.M)
#: A futásidejű állapot lease-azonosítója, nem hitelesítő (heartbeat `owner_token`).
DECL = "nem-titok.txt"
TOKENISH = re.compile(rb"[A-Za-z0-9_+/=-]{20,}")
LEASE_FIELDS = {"owner_token", "lease_token"}
MIN_VALUE = 8


def _shebang(p: Path) -> bool:
    try:
        with open(p, "rb") as f:
            return f.read(2) == b"#!"
    except OSError:
        return False


def _secret_kv(data: dict) -> bool:
    """Titok-jellegű nevű kulcs, nem triviális szöveges értékkel (a lease-azonosító nem az)."""
    return any(F.SECRET_FIELD.search(str(k)) and k not in LEASE_FIELDS and isinstance(v, str)
               and len(v.strip()) >= MIN_VALUE and " " not in v.strip() for k, v in data.items())


def evidence(p: Path) -> tuple[bool, str]:
    """(van-e bizonyíték, formátum-osztály): privát kulcs, vagy titok-nevű kulcs/mező értékkel.
    Érték nem jön ki a függvényből."""
    try:
        raw = p.read_bytes()[:F.MAX]
    except OSError:
        return False, "olvashatatlan"
    cls, data = F.kind(raw)
    if cls == "pem":
        return True, cls
    if cls in ("env", "json") and isinstance(data, dict) and (_secret_kv(data) or "private_key" in data):
        return True, cls
    return bool(CODE_SECRET.search(raw.decode("utf-8", "replace"))), cls


def classify(p: Path) -> str | None:
    name = re.sub(r"\.(bak|prev|old|orig)([.-].*)?$", "", p.name)
    if name.endswith((".example", ".sample", ".template", ".pub")):
        return None
    try:
        private = (p.stat().st_mode & 0o077) == 0
    except OSError:
        return None
    if STRONG.match(name):
        return "titok"
    code = Path(name).suffix.lower() in CODE_EXT or _shebang(p)
    if not code and WORD.search(name):
        return "titok"
    hidden_cfg = p.parent.name in (".mentat", ".thufir") or p.parent.parent.name == ".config"
    if not (private or hidden_cfg):
        return None
    hit, cls = evidence(p)
    if hit:
        return "titok"
    return "atnezendo" if private and not code and cls in ("ismeretlen", "olvashatatlan") else None


def _reject(p: Path, why: str, home: Path, units: list) -> str | None:
    rp, h = p.resolve(), home.resolve()  # a hely a feloldott úton (symlinkelt szülőmappa se vigyen ki)
    rel = rp.parts[len(h.parts)] if rp.is_relative_to(h) and len(rp.parts) > len(h.parts) else ""
    if not why:
        return "indoklás nélkül"
    if p.is_symlink() or not p.is_file():
        return "nem szabályos fájl (vagy symlink)"
    if rel in (".ssh", ".mentat") or rel.startswith(".claude") or rp in units or STRONG.match(rp.name):
        return "védett hely, unit-kulcsfájl vagy erős kulcsfájl-név"
    raw = p.read_bytes()[:4097]
    if len(raw) > 4096 or evidence(p)[0]:
        return "túl nagy, vagy titok-bizonyíték van benne"
    if any(re.search(rb"[A-Za-z]", w) and re.search(rb"[0-9]", w) for w in TOKENISH.findall(raw)):
        return "kulcs-alakú szó van benne"
    return None


def _decl(repo: Path | None) -> list[str]:
    """A nyilatkozat a távoli fő ág szerint (origin/HEAD, main, master): csak ami PR-ral bekerült, az
    számít; a munkapéldány helyi átírása nem (egy ágens maga ne jelölhesse nem-titoknak a kulcsát)."""
    for ref in ("origin/HEAD", "origin/main", "origin/master") if repo else ():
        try:
            r = subprocess.run(["git", "-C", str(repo), "show", f"{ref}:{DECL}"], capture_output=True, text=True,
                               timeout=10)
        except (OSError, subprocess.SubprocessError):
            return []
        if r.returncode == 0:
            return r.stdout.splitlines()
    return []


def nem_titok(a: str, repo: Path | None, home: Path, units: list) -> tuple[list, list]:
    """A repó `nem-titok.txt`-je (PR-ral átnézve): (felvett sorok dev+inode-dal, elutasítottak okkal)."""
    ok, bad = [], []
    for line in (x.strip() for x in _decl(repo)):
        if not line or line.startswith("#"):
            continue
        raw, _, why = (x.strip() for x in line.partition("#"))
        p = home / raw[2:] if raw.startswith("~/") else repo / raw
        bad_path = raw.startswith("/") or ".." in Path(raw).parts
        st0 = None if bad_path or not p.is_file() else p.stat()
        err = "abszolút vagy ..-os út" if bad_path else _reject(p, why, home, [Path(u).resolve() for u in units])
        st = None if err else p.stat()
        if not err and (st0 is None or st0.st_ctime_ns != st.st_ctime_ns):  # vizsgálat közben írták
            err = "a vizsgálat közben változott"
        if err:
            bad.append({"agent": a, "shown": raw, "reason": err})
        else:
            ok.append({"path": str(p.resolve()), "dev": st.st_dev, "ino": st.st_ino, "size": st.st_size,
                       "ctime_ns": st.st_ctime_ns, "agent": a, "why": why, "shown": raw})
    return ok, bad
