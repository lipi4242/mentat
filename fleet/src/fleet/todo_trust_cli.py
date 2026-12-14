"""`fleet todo-trust check|set` — a todo bizalmi lista ellenőrzése és beállítása ezen a boxon.

  fleet todo-trust check [--json] [--receipt]     csak olvas; --receipt: box-nyugta a mérésről
  fleet todo-trust set <handle> --trust p_a [--trust p_b] [--apply] [--json]
                                                  alapból dry-run; --apply: mentés, írás, próba, nyugta
Kilépési kód: check → 0 minden ágens ok · 1 van hiányzó/rossz; set → 0 kész, 1 a próba nem zöld.
"""
from __future__ import annotations
import json
import time
from pathlib import Path


def _host_agents() -> list[dict]:
    from fleet.registry import agents_for_host, load_agents, local_host
    host = local_host()
    if host is None:
        raise SystemExit("todo-trust: ez a gép nincs a boxes.json-ban (és nincs FLEET_HOST)")
    return agents_for_host(host, load_agents())


def cmd_check(a) -> int:
    from fleet import todo_trust
    home = Path.home()
    rows = todo_trust.check(_host_agents(), home=home)
    bad = [r for r in rows if r["status"] not in ("ok", "no-todo")]
    if a.receipt:
        from fleet.registry import local_host
        rdir = home / ".config" / "fleet" / "receipts"
        rdir.mkdir(parents=True, exist_ok=True)
        p = rdir / f"todo-trust-check-{time.strftime('%Y%m%d-%H%M%S')}.json"
        p.write_text(json.dumps({"at": time.time(), "host": local_host(), "agents": rows,
                                 "ok": not bad}, ensure_ascii=False, indent=2))
        print(f"nyugta: {p}")
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        for r in rows:
            print(f"{r['agent']} ({r['handle']}): {r['status']} — lista: {r['list'] or '—'}"
                  + (f" [{r['source']}]" if r.get("source") else "") + (f"; próba: {r['probe']}" if r["probe"] else ""))
    return 1 if bad else 0


def cmd_set(a) -> int:
    from fleet import todo_trust
    try:
        out = todo_trust.set_list(a.handle, a.trust, home=Path.home(), apply=a.apply)
    except ValueError as e:
        print(f"todo-trust: {e}")
        return 2
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"{out['handle']}: {out['before'] or '— (nincs sor)'} → {out['after']}  ({out['file']})")
        if not out["applied"]:
            print("DRY RUN: semmit nem írtam; élesben: --apply")
        else:
            print(f"próba: {out['probe']} · nyugta: {out['receipt']} · visszaállítás: {out['rollback']}")
    return 0 if not out["applied"] or out["probe"] == "screened" else 1


def add_parser(sub) -> None:
    t = sub.add_parser("todo-trust", help="a todo bizalmi lista (~/.config/todo/trusted): check, set")
    ts = t.add_subparsers(dest="todo_trust_cmd", required=True)
    x = ts.add_parser("check", help="ágensenként: lista, forrás, idegen-próba (csak olvas)")
    x.add_argument("--json", action="store_true")
    x.add_argument("--receipt", action="store_true", help="box-nyugta a ~/.config/fleet/receipts/ alá")
    x.set_defaults(fn=cmd_check)
    x = ts.add_parser("set", help="egy handle listája (alapból dry-run)")
    x.add_argument("handle", help="az ágens todo-handle-je (a ~/.config/todo/handles szerint)")
    x.add_argument("--trust", action="append", required=True, metavar="P_ID",
                   help="megbízható létrehozó (tulajdonos, saját PM); ismételhető; az ágens maga mindig rajta van")
    x.add_argument("--apply", action="store_true", help="élesben: mentés, írás, próba, nyugta")
    x.add_argument("--json", action="store_true")
    x.set_defaults(fn=cmd_set)
