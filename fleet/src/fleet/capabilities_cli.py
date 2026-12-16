"""`fleet capabilities collect|find` — a képességfa parancsai (a cli.py-ból mozgatva, capabilities.py mellé)."""
from __future__ import annotations
import json


def cmd_capabilities(a) -> int:
    from fleet import capabilities as caps
    if a.sub == "collect":
        out = caps.collect()
        print(json.dumps(out, ensure_ascii=False, indent=1) if a.json else
              "\n".join("%s: %s" % (k, v.get("error") or "%d tétel, %d kiszűrve" % (len(v["capabilities"]), v["dropped"]))
                        for k, v in out.items()) or "nincs ágens ezen a boxon")
        return 0
    try:
        res = caps.find(a.as_agent, a.query)
    except caps.Refused as e:
        print(json.dumps({"schema": 1, "error": str(e)}) if a.json else "fleet: %s" % e)
        return 2
    print(json.dumps(res, ensure_ascii=False) if a.json else
          "\n".join("%s · %s [%s] %s" % (r["agent"], r["id"], r["availability"], "; ".join(r["intent"]))
                    for r in res["results"]) or "nincs találat")
    return 0


def add_parser(sub) -> None:
    c = sub.add_parser("capabilities", help="képességfa: a box ágenseinek jóváhagyott exportja (collect) és keresés (find --as)")
    cs = c.add_subparsers(dest="sub", required=True)
    x = cs.add_parser("collect", help="a box minden ágensének jóváhagyott képesség-exportja")
    x.add_argument("--json", action="store_true"); x.set_defaults(fn=cmd_capabilities)
    x = cs.add_parser("find", help="keresés a képességek között egy ágens nevében (--as)")
    x.add_argument("--as", dest="as_agent", required=True, help="a kérdező ágens (ennek a boxnak az ágense); a saját képességeit nem kapja vissza")
    x.add_argument("--json", action="store_true")
    x.add_argument("query", help="mit keres (szavak; a legjobb 5 találat)"); x.set_defaults(fn=cmd_capabilities)
