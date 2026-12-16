"""`fleet map …`: validate (itt), show, audit, move-check, render, check — a parser és a kis elosztók
a cli.py-ból mozgatva ide, a térkép-modulok mellé. `validate` kilépése: 0 nincs hiba · 1 van ·
2 nincs/olvashatatlan fájl."""
from __future__ import annotations
import json

from fleet import fleet_map, registry, registry_dir


def cmd_map(a) -> int:
    d = registry_dir()
    try:
        fmap = fleet_map.load(d)
    except (OSError, ValueError) as e:
        print(json.dumps({"schema": 1, "error": str(e)}) if a.json else f"fleet: {e}")
        return 2
    findings = fleet_map.validate(fmap, registry.load_agents(d / "agents.json"))
    errors = [f for f in findings if f.severity == "error"]
    if a.json:
        print(json.dumps({"schema": 1, "ok": not errors, "findings": [f.as_dict() for f in findings]},
                         ensure_ascii=False, indent=1))
    else:
        for f in findings:
            print(f"{'HIBA' if f.severity == 'error' else 'FIGYELEM'} [{f.code}] {f.message}")
        print("fleet map: rendben" if not errors else f"fleet map: {len(errors)} hiba")
    return 1 if errors else 0


def cmd_map_show(a) -> int:
    from fleet.fleet_map_show import cmd_map_show as run
    return run(a)


def cmd_map_audit(a) -> int:
    from fleet.audit_cli import cmd_audit
    return cmd_audit(a)


def cmd_map_move_check(a) -> int:
    from fleet.move_check_cli import cmd_move_check
    return cmd_move_check(a)


def cmd_map_render(a) -> int:
    if a.root:
        from fleet.fleet_root_cli import render
        return render(a)
    if not a.agent:
        print("fleet: ágens kell (vagy --root)")
        return 1
    from fleet.fleet_place_cli import cmd_render
    return cmd_render(a)


def cmd_map_check(a) -> int:
    if a.root:
        from fleet.fleet_root_cli import check
        return check(a)
    from fleet.fleet_place_cli import cmd_check
    return cmd_check(a)


def add_parser(sub) -> None:
    m = sub.add_parser("map", help="flottatérkép (fleet-map.json): validate, show")
    ms = m.add_subparsers(dest="sub", required=True)
    x = ms.add_parser("validate", help="a térkép sémája és egyezése a registryvel (0 rendben · 1 hiba · 2 nincs fájl)")
    x.add_argument("--json", action="store_true"); x.set_defaults(fn=cmd_map)
    x = ms.add_parser("show", help="a térkép táblában: ágens, szerep, gazda, kinek jelent, box, repók, felelősség")
    x.add_argument("--json", action="store_true"); x.set_defaults(fn=cmd_map_show)
    x = ms.add_parser("audit", help="karbantartási kör: séma, egyezés, blokkok, gyökér, kóbor fájlok")
    x.add_argument("--json", action="store_true")
    x.add_argument("--root", metavar="REPO", help="a fő flotta-repó gyökere (a gyökér-CLAUDE.md ellenőrzéséhez)")
    x.add_argument("--mac-home", action="store_true", help="a repók szülőkönyvtárainak CLAUDE.md-it és rules-át is nézi")
    x.add_argument("--state", metavar="FÁJL", help="a gyorsítótár-fájl (alap: $XDG_STATE_HOME/fleet/map-audit.json)")
    x.add_argument("--no-cache", action="store_true", help="mindent újramér, és a gyorsítótárat nem írja")
    x.add_argument("--todo", action="store_true", help="a leletekből backlog-tételek (mentat-todo item new; ugyanaz a lelet nem duplikál)")
    x.add_argument("--project", help="--todo: a backlog-projekt (alap: fleet)")
    x.add_argument("--pm", help="--todo: a feladatok PM-je (handle)")
    x.set_defaults(fn=cmd_map_audit)
    x = ms.add_parser("move-check", help="bizonyítja, hogy egy fájl átrendezése csak mozgatás volt")
    x.add_argument("old", help="a fájl régi változata"); x.add_argument("new", help="a fájl új változata")
    x.add_argument("--dups", metavar="LISTA.md", help="a duplikátum-lista: a törölt ismétlődő sorok és hol maradtak meg")
    x.add_argument("--json", action="store_true"); x.set_defaults(fn=cmd_map_move_check)
    x = ms.add_parser("render", help="a fleet-place blokk az ágens AGENTS.md-jébe (--root: a gyökér-CLAUDE.md)")
    x.add_argument("agent", nargs="?")
    x.add_argument("--root", action="store_true", help="a gyökér-CLAUDE.md blokkja az ágensé helyett")
    x.add_argument("--repo", default=".", help="a repó, amelynek a fájlját írja (alap: .)")
    x.add_argument("--mode", choices=("inherited", "standalone"), default="standalone",
                   help="inherited: csak a saját sorok (a gyökér öröklődik) · standalone: minden sor")
    x.set_defaults(fn=cmd_map_render)
    x = ms.add_parser("check", help="a blokk hash-e egyezik-e a térképpel (--root: a gyökér-CLAUDE.md)")
    x.add_argument("agent", nargs="?")
    x.add_argument("--root", action="store_true", help="a gyökér-CLAUDE.md blokkja az ágensé helyett")
    x.add_argument("--repo", default=".", help="a repó, amelynek a fájlját nézi (alap: .)")
    x.set_defaults(fn=cmd_map_check)
