"""A prompt-drift restartok nyoma: napló és első üzenet.

Napló (`~/.config/fleet/state/prompt-drift.log`): időpont · ágens · ok · változott fájlok · eredmény.

Az első üzenet (`drift_notice` az ágens állapotában) a restart után a pane-be
megy, ugyanazokkal az őrökkel, mint a tick (tick_gate_inject.send). Ha a pane
még foglalt (indul, fut a startup), a következő kör újrapróbálja, NOTICE_TTL_S-ig.

Összesítő: a restart, a várakozás és az elfogyott keret CSAK a naplóba megy. 12-23-ig ez is
Telegram-üzenet volt (két hét alatt 31 darab egy boxról), és a címzettnek egyikkel sem volt
teendője: a sikertelen restartot a postcheck és a karantén jelzi. A kulcs az események
azonosítóiból áll, így egy változatlan állapot nem ír 5 percenként új sort (alerts.REPEAT_S).

A jelzések (nincs restart) kulcsa boxonként a (fajta, fájl) párok halmaza, ágens és
drift-kezdet nélkül: a közös fájl egy bejegyzés, a billegés nem új (NOTICE_REPEAT_S-ig).
A hibás settings riaszt (teendő); a csak-jelzés CSAK a naplóba megy — 12-16: Telegramon
zaj volt, a címzettnek nem volt vele teendője.
"""
from __future__ import annotations
import hashlib
import time

from fleet import CONFIG_DIR, alerts, prompt_drift, requested_stop, uzenet
from fleet.prompt_drift_text import safe_name, shown

LOG_PATH = CONFIG_DIR / "state" / "prompt-drift.log"
NOTICE_TTL_S = 1800
NOTICE_REPEAT_S = 7 * 24 * 3600
_NOTICE = ("csak-jelzes", "hibas-settings")
_KINDS = {"resume_restart": "restart", "skip:drift-budget": "keret-elfogyott",
          "skip:drift-busy-long": "dolgozik-6h+", "skip:drift-untrusted": "csak-jelzes",
          "skip:drift-invalid-settings": "hibas-settings"}


def log_line(agent: str, why: str, files: list[str], result: str, now: float) -> None:
    ts = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(now))
    why = "".join(c if c.isprintable() and c != "\t" else " " for c in why)
    row = "\t".join([ts, safe_name(agent), why, ",".join(safe_name(f) for f in files) or "-", result])
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a") as f:
            f.write(row + "\n")
    except OSError:
        pass   # a journal-sor marad; a napló nem állíthatja meg a kört


def restart_logged(entry: dict, m: dict, result: str, now: float) -> None:
    files = shown(entry, m)
    log_line(entry["agent"], m.get("_reason") or prompt_drift.reason(entry, m), files, result, now)


def before_restart(entry: dict, m: dict, st: dict, now: float) -> None:
    """A restart ELŐTT: a kért jelölő elhasználva, az első üzenet sorban."""
    requested_stop.clear_restart(entry["agent"])
    st["drift_notice"] = {"text": prompt_drift.notice_text(entry, m), "until": now + NOTICE_TTL_S}


def event(entry: dict, action: str, reason: str, m: dict, st: dict, now: float) -> dict | None:
    """A kör egy összesítendő eseménye, vagy None (a rövid várakozás csak journal)."""
    kind = _KINDS.get(action)
    if kind is None:
        return None
    if kind == "restart":
        ident = f"{entry['agent']}:{int(now)}"
    elif kind in _NOTICE:   # ágens- és kezdet-független: a közös fájl egy jelzés
        ident = f"{kind}:{','.join(sorted(shown(entry, m)))}"
    elif kind == "keret-elfogyott":
        ident = f"{entry['agent']}:budget:{int(min(st.get('resume_restarts') or [now]))}"
    else:   # várakozás / nem megbízható / hibás: az epizód a drift kezdete
        ident = f"{entry['agent']}:{kind}:{int(st.get('prompt_drift_since') or 0)}"
    files = shown(entry, m)
    return {"agent": entry["agent"], "kind": kind, "reason": reason, "files": files,
            "result": m.get("_drift_result") or kind, "id": ident}


def summarize(events: list[dict], host: str | None, now: float, env_for) -> str | None:
    """Riasztás csak a hibás settingsből lesz (teendő); minden más napló."""
    notices = [e for e in events if e["kind"] in _NOTICE]
    rest = [e for e in events if e["kind"] not in _NOTICE]
    res = [rest and _summarize_rest(rest, now), _summarize_notices(notices, host, now, env_for)]
    return ",".join(r for r in res if r) or None


def _notice_key(events: list[dict]) -> str:
    pairs = sorted({f"{e['kind']}:{f}" for e in events for f in (e["files"] or ["-"])})
    return "prompt-drift:jelzes:" + hashlib.sha256("|".join(pairs).encode()).hexdigest()[:16]


def _summarize_notices(events: list[dict], host: str | None, now: float, env_for) -> str | None:
    quiet = [e for e in events if e["kind"] == "csak-jelzes"]
    loud = [e for e in events if e["kind"] != "csak-jelzes"]
    res = [_log_only(quiet, now)] if quiet else []
    if loud:
        text = uzenet.bad_settings(host or "?", sorted({e["agent"] for e in loud}), sorted({f for e in loud for f in e["files"]}))
        res.append(_send(_notice_key(loud), text, loud, now, env_for, NOTICE_REPEAT_S))
    return ",".join(res) or None


def _log_only(events: list[dict], now: float) -> str:
    """Csak napló, (fajta, fájl)-halmazonként NOTICE_REPEAT_S-enként egyszer."""
    if not alerts.stamp(_notice_key(events), now=now, repeat_s=NOTICE_REPEAT_S):
        return "dup"
    for e in events:
        log_line(e["agent"], e["reason"], e["files"], e["result"], now)
    return "log"


def _summarize_rest(events: list[dict], now: float) -> str:
    key = "prompt-drift:" + hashlib.sha256("|".join(sorted(e["id"] for e in events)).encode()).hexdigest()[:16]
    if not alerts.stamp(key, now=now):
        return "dup"
    for e in events:
        if e["kind"] != "restart":   # a restart sorát a végrehajtás már írta
            log_line(e["agent"], e["reason"], e["files"], e["result"], now)
    return "log"


def _send(key: str, text: str, events: list[dict], now: float, env_for, repeat_s: float) -> str:
    """A riasztás; a sorok a naplóba is (ha nem ismétlés)."""
    res = alerts.alert(key, text, agent_env_file=env_for(events[0]["agent"]), now=now, repeat_s=repeat_s)
    if res != "dup":
        for e in events:
            log_line(e["agent"], e["reason"], e["files"], e["result"], now)
    return res


def deliver_notice(entry: dict, st: dict, now: float, *, save, log, send=None) -> None:
    """A függő első üzenet beküldése; siker vagy lejárat után törlődik."""
    n = st.get("drift_notice")
    if not isinstance(n, dict):
        return
    a = entry["agent"]
    if now > float(n.get("until") or 0):
        st["drift_notice"] = None
        save(a, st)
        log(f"{a}: az újraindítás-üzenet {NOTICE_TTL_S // 60} percig nem ment be — elengedem")
        return
    if send is None:
        from fleet.tick_gate_inject import send
    ok, why = send(entry["session"], n.get("text") or "")
    if ok:
        st["drift_notice"] = None
        save(a, st)
        log(f"{a}: újraindítás-üzenet beküldve")
    else:
        log(f"{a}: újraindítás-üzenet még nem ment be ({why}) — a következő kör újrapróbálja")
