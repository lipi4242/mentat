"""`fleet drill break|status|restore` — a flotta-check élő próbájának elrontása és visszaállítása.

  fleet drill break send <próbaágens> [--apply]     alapból dry-run; DRILL-jelölő kell, menedzser soha
  fleet drill break repair --box [--apply]           a box javító-próbája piros (a javító végrehajtó letiltva)
  fleet drill status                                  a még vissza nem állított próbák
  fleet drill restore <id> | --all                    visszaállítás (ha a menedzser már javított: takarítás)
"""
from __future__ import annotations
import json
import time
from pathlib import Path


def cmd_break(a) -> int:
    from fleet import drill
    try:
        out = drill.brk(a.scenario, a.agent, home=Path.home(), apply=a.apply, box_ok=a.box)
    except drill.DrillRefused as e:
        print(f"drill: NEM — {e}")
        return 2
    print(f"{out['id']}: {out['undo']['says']}")
    print(f"nyugta: {out['receipt']} · visszaállítás: {out['restore_cmd']}" if out["applied"]
          else "DRY RUN: semmit nem írtam; élesben: --apply")
    return 0


def cmd_status(a) -> int:
    from fleet import drill
    rows = drill.active(Path.home())
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    for d in [] if a.json else rows:
        print(f"{d['id']}: {d['scenario']} → {d['target']}, {int((time.time() - d['at']) // 60)} perce · {d['restore_cmd']}")
    if not rows and not a.json:
        print("nincs aktív próba")
    return 0


def cmd_restore(a) -> int:
    from fleet import drill
    home = Path.home()
    ids = [d["id"] for d in drill.active(home)] if a.all else [a.id]
    if not ids or ids == [None]:
        print("drill: adj meg egy azonosítót, vagy --all")
        return 2
    rc = 0
    for did in ids:
        try:
            print(f"{did}: {drill.restore(did, home=home)['result']}")
        except (drill.DrillRefused, OSError) as e:
            print(f"{did}: HIBA — {e}")
            rc = 1
    return rc


def add_parser(sub) -> None:
    d = sub.add_parser("drill", help="flotta-check próba: szándékos, visszaállítható elrontás eldobható próbaágensen")
    ds = d.add_subparsers(dest="drill_cmd", required=True)
    x = ds.add_parser("break", help="elrontás (alapból dry-run)")
    x.add_argument("scenario", choices=("send", "repair"),
                   help="send: a próbaágens send.mjs-e félretéve · repair: a box javító-állapota írásvédett")
    x.add_argument("agent", nargs="?", help="a próbaágens (send); a DRILL-jelölő kell")
    x.add_argument("--box", action="store_true", help="box-szintű forgatókönyv (repair) jóváhagyása")
    x.add_argument("--apply", action="store_true", help="élesben elront (alapból csak kiírja, mit tenne)")
    x.set_defaults(fn=cmd_break)
    x = ds.add_parser("status", help="a még vissza nem állított próbák")
    x.add_argument("--json", action="store_true")
    x.set_defaults(fn=cmd_status)
    x = ds.add_parser("restore", help="visszaállítás")
    x.add_argument("id", nargs="?", help="a próba azonosítója (drill status)")
    x.add_argument("--all", action="store_true", help="minden még vissza nem állított próba")
    x.set_defaults(fn=cmd_restore)
