"""Box-szintű login-ítélet fiókonként: a box összes ágense egy credentialből dolgozik.

Egy boxon a `shared` fiók minden ágense ugyanazt a `~/.claude/.credentials.json`-t használja (a
többi fiók a `~/.claude-<fiók>/`-ét), ezért egy lejárat a fiók összes ágensét egyszerre viszi. Az
ágensenkénti auth-jel (authsig: transzkript + pane) csak az első elbukott üzenet UTÁN szól, tétlen
ágensnél soha. Itt két forrásból lesz egy ítélet fiókonként:

  1. a credential `claudeAiOauth.refreshTokenExpiresAt` mezője (epoch ms): ez a login élettartama.
     Ha elmúlt: lejárt, bejövő üzenet nélkül is; ha WARN_DAYS-en belül jön: előrejelzés. Az
     `expiresAt` (a hozzáférési token, órák) NEM lejárat: a claude magától frissíti.
  2. az ágensek auth-jelei: ha bármelyik `expired`, a fiók lejárt.

A fájlból CSAK a lejárati mezőt és azt olvassuk, van-e benne login — tokent soha nem adunk vissza.
Hiányzó fájl = nem tudjuk (a Macen a Keychain tárolja), nem lejárat. Ha a fiók egy ágense
env-tokennel (CLAUDE_CODE_OAUTH_TOKEN a claude-auth.env-ben / env-fájlban) fut, a credential-fájl
nem róla szól: ilyenkor csak az ágensek jele dönt.
"""
from __future__ import annotations
import json
import os
from pathlib import Path

from fleet.registry import SHARED_ACCOUNT

WARN_DAYS = float(os.environ.get("FLEET_AUTH_WARN_DAYS", "3"))


def cred_path(account: str, home: Path) -> Path:
    return home / (".claude" if account == SHARED_ACCOUNT else f".claude-{account}") / ".credentials.json"


def cred_state(account: str, home: Path) -> dict:
    """{'login': True|False|None, 'expires_s': float|None}. None = nem tudjuk (nincs fájl, félig írt)."""
    p = cred_path(account, home)
    try:
        raw, mtime = json.loads(p.read_text()), p.stat().st_mtime
    except (OSError, ValueError):
        return {"login": None, "expires_s": None}
    if not isinstance(raw, dict):
        return {"login": None, "expires_s": None}
    oauth = raw.get("claudeAiOauth")
    if not isinstance(oauth, dict) or not oauth.get("accessToken"):
        return {"login": False, "expires_s": None}
    exp = oauth.get("refreshTokenExpiresAt")
    ok = isinstance(exp, (int, float)) and not isinstance(exp, bool) and exp > 0
    return {"login": True, "expires_s": (exp / 1000.0 if exp > 1e11 else float(exp)) if ok else None,
            "written_s": mtime}


def uses_env_token(entry: dict, home: Path) -> bool:
    from fleet.claude_auth import TOKEN_VAR, auth_file, env_file, read_env_value
    try:
        return bool(read_env_value(auth_file(entry, home), TOKEN_VAR) or read_env_value(env_file(entry, home), TOKEN_VAR))
    except (KeyError, TypeError):
        return False


def verdict(agents: list[tuple[dict, dict]], cred: dict | None, now: float,
            warn_s: float | None = None) -> dict:
    """Pure. agents: [(entry, auth-jel dict)]; cred: cred_state(), vagy None, ha nem a fájl dönt.
    → {'state': ok|expiring|expired|unknown, 'since_s', 'expires_s', 'why'}."""
    warn_s = WARN_DAYS * 86400 if warn_s is None else warn_s
    exp = (cred or {}).get("expires_s")
    fresh = (cred or {}).get("written_s") if exp is not None and exp > now else None
    dead = [(e["agent"], (s.get("data") or {}).get("since_s") or 0) for e, s in agents if s.get("state") == "expired"]
    # a hiba UTÁN újraírt, élő credential (fleet login / sikeres frissítés) felülírja a tétlen ágens
    # régi hibáját (a pane-jelé az első észlelés ideje: box_auth_alert._stamp_pane)
    dead = [(a, t) for a, t in dead if not (fresh and t and t < fresh)]
    if dead:
        since = min((t for _, t in dead if t), default=0) or None
        return {"state": "expired", "since_s": since, "expires_s": exp,
                "why": f"{', '.join(a for a, _ in dead)}: a Claude „Login expired”-et ad"}
    if cred and cred.get("login") is False:
        return {"state": "expired", "since_s": None, "expires_s": None, "why": "a credentialben nincs login"}
    if exp is not None and exp <= now:
        return {"state": "expired", "since_s": exp, "expires_s": exp, "why": "a credential login-ideje lejárt"}
    if exp is not None and exp - now <= warn_s:
        return {"state": "expiring", "since_s": None, "expires_s": exp, "why": "a login hamarosan lejár"}
    if exp is not None or any(s.get("state") == "ok" for _, s in agents):
        return {"state": "ok", "since_s": None, "expires_s": exp, "why": ""}
    return {"state": "unknown", "since_s": None, "expires_s": None, "why": "nincs credential-lejárat és ágens-válasz"}


def by_account(pairs: list[tuple[dict, dict]], home: Path, now: float) -> dict[str, tuple[list[str], dict]]:
    """fiók → (ágensnevek, verdict). pairs: [(entry, measure)]."""
    from fleet.registry import is_dormant
    groups: dict[str, list[tuple[dict, dict]]] = {}
    for e, m in pairs:
        if is_dormant(e):
            continue                      # az alvó ágens régi transzkriptje nem a mostani login
        auth = (m.get("signals") or {}).get("auth") or {}
        groups.setdefault(e.get("claude_account") or SHARED_ACCOUNT, []).append((e, auth))
    out = {}
    for acc, items in sorted(groups.items()):
        file_judges = not any(uses_env_token(e, home) for e, _ in items)
        cred = cred_state(acc, home) if file_judges else None
        out[acc] = (sorted(e["agent"] for e, _ in items), verdict(items, cred, now))
    return out
