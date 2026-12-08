"""`fleet secrets …` — titok-leltár, tételes jóváhagyás, mozgatás, audit, titok-kapu. Értéket egyik
alparancs sem ír ki.

    scan --agent A [--agent B]     leltár (~/.mentat/titkok/leltar.json) + táblázat. A kaput NEM teszi fel
                                   (11-07; --install-hook: igen). Ha a kapu már él, az új leltárral is
                                   lefut az essentials-próba; piros ágensnél a régi leltár marad (--force).
                                   Az összeolvasztás-módot nem kapcsolja (csak plan-merge / merge-mode on)
    approve --item OP:NÉV:HONNAN:HOVA:MIÉRT (put: put:NÉV:stdin:HOVA:MIÉRT) … --owner-text "<a tulajdonos szó szerinti igenje>"
    move|copy --name K --from X --to Y --approval ID
    put --name K --to Y --approval ID   az érték CSAK stdin-ről (`<kiadó> | ssh box 'fleet secrets put …'`)
    audit [--repo DIR …]           kiszivárgott-e leltárban lévő érték (átiratok, repó, git-történet)
    hook install [--force]|status  a titok-kapu telepítése (essentials-próba + kanári előtte) / ellenőrzése
    merge-mode on|off|status       az ágens-határ összeolvasztás-módja (hatar_mod.py)
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

from fleet import titok_jovahagy as J


def cmd_scan(a) -> int:
    from fleet import titok_hely as H, titok_leltar as L, titok_telepit as T
    repos = dict(r.split("=", 1) for r in a.repo or [] if "=" in r)
    try:
        inv = L.scan(a.agent, repos={k: Path(v).expanduser() for k, v in repos.items()})
    except OSError as e:  # fail-closed: a só nélkül nincs lenyomat, a régi leltár marad
        print(f"fleet secrets: nincs leltár ({e})", file=sys.stderr)
        return 2
    path = H.inventory_path()
    if getattr(a, "dry_run", False):
        print(json.dumps(inv, ensure_ascii=False, indent=1) if a.json else L.table(inv))
        print(f"--dry-run: a leltár ({path}) NEM íródott; élesben az élő titok-kapu azonnal ezt olvasná",
              file=sys.stderr)
        return 0
    old = path.read_bytes() if path.exists() else None
    L.save(inv)
    hook, force = getattr(a, "install_hook", False), getattr(a, "force", False)
    live = (T.code_dir(Path.home()) / "current" / "titok_kapu.py").is_file()  # a kapu él: a leltárt azonnal olvassa
    if live and _leltar_breaks(old, path, force):
        return 2
    print(json.dumps(inv, ensure_ascii=False, indent=1) if a.json else L.table(inv))
    print(f"leltár: {path} (0600)", file=sys.stderr)
    if len(set(a.agent)) >= 2:  # 11-07: a scan az összeolvasztás-módot SOSEM kapcsolja (Rilí tickje bukna)
        print("összeolvasztás-mód: a scan nem kapcsolja; merge-hez `fleet plan-merge` vagy "
              "`fleet secrets merge-mode on`", file=sys.stderr)
    if not hook:  # 11-07: a scan boxszinten semmit nem kapcsol be
        print("titok-kapu: a scan nem telepít; telepítés: `fleet secrets hook install`", file=sys.stderr)
        return 0
    try:
        for note in T.install(force=force):
            print(note, file=sys.stderr)
    except T.SelfTestFailed as e:
        print(f"fleet secrets: {e}", file=sys.stderr)
        return 2
    return 0


def _leltar_breaks(old: bytes | None, path: Path, force: bool) -> bool:
    """Az élő kapu az új leltárt azonnal olvassa: ha egy ágens alapfunkcióját tiltaná, a régi marad."""
    from fleet import essentials as E, titok_iras as W
    res = E.probe(E.local_agents(), Path.home())
    if not E.blocking(res):
        return False
    text = E.format_probe(res)
    if force:
        print(f"!!! --force: az új leltár ezekkel a HIBÁKKAL él:\n{text}", file=sys.stderr)
        return False
    if old is None:
        path.unlink(missing_ok=True)
    else:
        W.write_secret(Path.home(), path, old)
    print(f"fleet secrets: az új leltár ágens-alapfunkciót tiltana — a RÉGI leltár maradt:\n{text}", file=sys.stderr)
    return True


def cmd_approve(a) -> int:
    try:
        items = [J.parse_item(x) for x in a.item]
        aid = J.create(items, a.owner_text, a.ttl, a.id, owner_msg=a.owner_msg)
    except J.Refused as e:
        print(f"fleet secrets: {e}", file=sys.stderr)
        return 2
    print(aid)
    print(f"jóváhagyás: {len(items)} tétel, {a.ttl} percig, egyszer használható. "
          "v1: ezt a fájlt az ágens is megírhatja — a tulajdonos igenje a csatornán a bizonyíték"
          + ("." if a.owner_msg else "; --owner-msg nélkül az audit önbevallásként jelzi."), file=sys.stderr)
    return 0


def cmd_move(a) -> int:
    from fleet import titok_mozgat as M
    try:
        r = M.run(a.secrets_cmd, a.name, a.src, a.dst, a.approval)
    except J.Refused as e:
        print(f"fleet secrets: {e}", file=sys.stderr)
        return 2
    except M.ReceiptFailed as e:
        print(f"fleet secrets: {e}", file=sys.stderr)
        return 1
    except OSError as e:
        print(f"fleet secrets: fájlhiba ({type(e).__name__}); semmi nem mozdult a nyugta szerint", file=sys.stderr)
        return 1
    print(f"{r['op']} {r['name']}: {r['from']} → {r['to']} (hmac {r['hmac'][:16]}, nyugta: ~/.mentat/titkok/nyugtak.jsonl)")
    return 0


def cmd_audit(a) -> int:
    from fleet import titok_audit as A
    res = A.audit([Path(r).expanduser() for r in a.repo or []])
    if not res.get("error"):
        res["onbevallas"] = J.self_declared()
    print(json.dumps(res, ensure_ascii=False, indent=1) if a.json else A.report(res))
    return 2 if res.get("error") else (1 if res["leletek"] else 0)


def cmd_hook(a) -> int:
    from fleet import titok_telepit as T
    from fleet import hatar_mod
    try:
        for note in T.install(force=getattr(a, "force", False), dry_run=getattr(a, "dry_run", False)) \
                if a.action == "install" else []:
            print(note)
    except T.SelfTestFailed as e:
        print(f"fleet secrets: {e}", file=sys.stderr)
        return 2
    home = Path.home()
    probs = [p for r in T.roots(home) for p in T.problems(r, home, required=True)]
    if (T.code_dir(home) / "current").exists():
        probs += [f"titok-kapu önteszt: {x}" for x in T.selftest(home)]
    if probs and not T.in_use(home):
        probs.insert(0, "titok-kapu: NINCS telepítve ezen a boxon (sem kód, sem leltár)")
    print("\n".join(probs) if probs else "titok-kapu: minden Claude-gyökérben fent (onFailure: block)")
    print(hatar_mod.status())
    return 1 if probs else 0


def add_parser(sub) -> None:
    s = sub.add_parser("secrets", help="titok-leltár, tételes jóváhagyás, mozgatás, audit, titok-kapu "
                                       "(értéket sosem ír ki)")
    ss = s.add_subparsers(dest="secrets_cmd", required=True)
    x = ss.add_parser("scan", help="titokfájlok neve, helye, formátuma, kulcsnevei — érték nélkül. Mellékhatás: "
                                   "a leltárt az élő titok-kapu AZONNAL olvassa (minden ágensre). A kaput nem "
                                   "telepíti (csak --install-hook), az összeolvasztás-módot nem kapcsolja")
    x.add_argument("--dry-run", action="store_true", help="csak a táblázat, a leltár nem íródik")
    x.add_argument("--agent", action="append", required=True)
    x.add_argument("--repo", action="append", metavar="ÁGENS=DIR", help="ha a registry nem tudja a repót")
    x.add_argument("--json", action="store_true")
    x.add_argument("--install-hook", action="store_true",
                   help="a leltár után a titok-kaput is telepítse (essentials-próbával, kanárival)")
    x.add_argument("--no-hook", action="store_true", help=argparse.SUPPRESS)  # régi kapcsoló: ma az alap
    x.add_argument("--force", action="store_true", help="piros essentials mellett is (a listát kiírja)")
    x.set_defaults(fn=cmd_scan)
    x = ss.add_parser("approve", help="tételes tulajdonosi jóváhagyás (≤60 perc, egyszer használható)")
    x.add_argument("--item", action="append", required=True, metavar="OP:NÉV:HONNAN:HOVA:MIÉRT")
    x.add_argument("--owner-text", required=True,
                   help="a tulajdonos szó szerinti igenje — naplózott önbevallás, nem hitelesítés")
    x.add_argument("--owner-msg", metavar="MSG_ID", help="a tulajdonos igenjét hordozó csatorna-üzenet azonosítója")
    x.add_argument("--ttl", type=int, default=J.MAX_TTL_MIN, metavar="PERC")
    x.add_argument("--id")
    x.set_defaults(fn=cmd_approve)
    for op in J.OPS:
        x = ss.add_parser(op, help=f"egy kulcs ({op}) jóváhagyással; érték nem kerül ki")
        x.add_argument("--name", required=True, help="kulcsnév, vagy '*' = az egész fájl")
        x.add_argument("--from", dest="src", required=True, metavar="ÁGENS|ÚT")
        x.add_argument("--to", dest="dst", required=True, metavar="ÁGENS|ÚT")
        x.add_argument("--approval", required=True)
        x.set_defaults(fn=cmd_move)
    from fleet import titok_put
    titok_put.add_parser(ss)
    x = ss.add_parser("audit", help="leltárban lévő érték az átiratokban / a repóban / git-történetben")
    x.add_argument("--repo", action="append")
    x.add_argument("--json", action="store_true")
    x.set_defaults(fn=cmd_audit)
    x = ss.add_parser("hook", help="a titok-kapu telepítése a box minden Claude-gyökerébe / ellenőrzése. Mellékhatás: "
                                   "a Claude Code a hookot a FUTÓ sessionökben is azonnal betölti; előtte "
                                   "essentials-próba (minden ágens) és kanári")
    x.add_argument("action", choices=("install", "status"))
    x.add_argument("--force", action="store_true",
                   help="piros essentials-próba mellett is telepít — a hibalistát hangosan kiírja")
    x.add_argument("--dry-run", action="store_true",
                   help="önteszt + essentials-próba a jelölt kódon; settings.json-t nem ír")
    x.set_defaults(fn=cmd_hook)
    from fleet import hatar_mod
    hatar_mod.add_parser(ss)
