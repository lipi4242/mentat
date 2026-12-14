"""A Telegram-képesség valódi próbája: él-e a bot tokenje, és látja-e a bot a tulajdonos chatjét.

    probe(entry, home, files, wrapped, cwd, now=None) -> (állapot, sor)   állapot: ok | red | unknown

A `send.mjs --dry-run` csak a token alakját nézi: visszavont token, kirúgott bot vagy supergroup-
migráció mellett is zöld. Ez a lépés két NEM-küldő Bot API-hívást tesz: `getMe` (érvényes-e a
token) és `getChat` (a TELEGRAM_GROUP_CHAT_ID chat elérhető-e). Üzenet nem megy ki, a híd
long-pollját (getUpdates) nem zavarja. Ugyanabban a tiszta környezetben fut, mint a dry-run (a unit
env-fájljai, a hívó shellje nélkül); a token a gyerekfolyamatban marad, a kimenetbe csak a saját
sorunk és a Telegram hibaleírása kerül.

Ítélet: a Telegram elutasítja (401/403/400…) → red; hálózati hiba, időtúllépés, 429/5xx → unknown
(nem mérhető, de nem zöld). Gyorsítótár: ágensenként legfeljebb CACHE_S-enként hív, az env-fájlok
változása (út, méret, mtime) érvényteleníti; az `unknown` nem kerül a tárba.
"""
from __future__ import annotations
import json
import os
import time
from pathlib import Path

from fleet import CONFIG_DIR

CACHE_S = 600
STATE = CONFIG_DIR / "state" / "kepesseg-tg.json"
# A tesztek (és egy proxys box) ezt állítják; a unit env-jében lévő SUBETHA_TELEGRAM_API elsőbbséget kap,
# mert a híd és a send.mjs is azt használja.
API_ENV = "FLEET_TELEGRAM_API"
DEFAULT_API = "https://api.telegram.org"

CHILD = r'''
import json, os, sys, urllib.error, urllib.parse, urllib.request
base = (os.environ.get("SUBETHA_TELEGRAM_API") or sys.argv[1]).rstrip("/")
tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN", ""), os.environ.get("TELEGRAM_GROUP_CHAT_ID", "")
if not tok or not chat:
    print("tg-proba HIBA: nincs TELEGRAM_BOT_TOKEN vagy TELEGRAM_GROUP_CHAT_ID a unit env-jében"); sys.exit(1)
for method, q in (("getMe", {}), ("getChat", {"chat_id": chat})):
    url = "%s/bot%s/%s?%s" % (base, tok, method, urllib.parse.urlencode(q))
    try:
        with urllib.request.urlopen(url, timeout=8) as r:
            body, code = json.loads(r.read() or b"{}"), r.status
    except urllib.error.HTTPError as e:
        code = e.code
        try:
            body = json.loads(e.read() or b"{}")
        except ValueError:
            body = {}
    except Exception as e:
        print("tg-proba NEM MERHETO: %s %s" % (method, type(e).__name__)); sys.exit(2)
    body = body if isinstance(body, dict) else {}
    if not body.get("ok"):
        desc = str(body.get("description") or "")[:120].replace(tok, "***")
        print("tg-proba %s: %s %s %s" % ("NEM MERHETO" if code == 429 or code >= 500 else "HIBA", method, code, desc))
        sys.exit(2 if code == 429 or code >= 500 else 1)
print("tg-proba OK")
'''


def _key(files: list[Path]) -> list:
    out = []
    for f in files:
        try:
            st = f.stat()
            out.append([str(f), st.st_size, st.st_mtime_ns])
        except OSError:
            out.append([str(f), None, None])
    return out


def _load() -> dict:
    try:
        d = json.loads(STATE.read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(agent: str, rec: dict) -> None:
    st = _load()
    st[agent] = rec
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st, indent=1, ensure_ascii=False))


def _line(out: str) -> str:
    lines = [ln.strip() for ln in (out or "").splitlines() if ln.strip().startswith("tg-proba ")]
    return lines[-1][:200] if lines else "tg-proba: nincs ismert kimenet"


def probe(entry: dict, home: Path, files: list[Path], wrapped, cwd: Path, now: float | None = None):
    """`wrapped(script, argv) -> (CompletedProcess | None, hiba)`: a kepesseg tiszta környezetű futtatója."""
    now = time.time() if now is None else now
    agent, key = entry["agent"], _key(files)
    hit = _load().get(agent)
    if isinstance(hit, dict) and hit.get("key") == key and 0 <= now - hit.get("at", 0) < CACHE_S:
        return hit["state"], hit["line"]
    r, err = wrapped(["python3", "-I", "-c", CHILD, os.environ.get(API_ENV) or DEFAULT_API])
    if err:
        return "unknown", f"Telegram-próba: {err}"
    state = {0: "ok", 1: "red"}.get(r.returncode, "unknown")
    line = _line((r.stdout or "") + (r.stderr or ""))
    if state != "unknown":
        _save(agent, {"at": now, "key": key, "state": state, "line": line})
    return state, line
