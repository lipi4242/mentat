"""`fleet new-agent <név> --in-repo <fő repó>`: almappás ágens a fő flotta-repóban (fleet.in_repo).
Az új repós ágens útja nem változik: azt a new-agent skill írja le, ez a parancs csak az almappás utat
végzi. Kilépés: 0 kész és a postcheck zöld · 1 elutasítva vagy piros postcheck."""
from __future__ import annotations
from pathlib import Path

from fleet import in_repo


def run(a) -> int:
    if not a.in_repo:
        print("fleet: a new-agent parancs csak --in-repo <fő repó> kapcsolóval fut; "
              "az önálló repós ágens útja a new-agent skill (/fleet:new-agent).")
        return 1
    r = in_repo.new_agent(Path(a.in_repo), a.agent)
    if "error" in r:
        print(f"fleet: {r['error']}")
        return 1
    print(f"{r['path']}: {r['agent']} belépett a flottába (nincs commitolva)")
    for what, ok, detail in r["postcheck"]:
        print(f"postcheck {'ok ' if ok else 'HIBA'} {what} — {detail}")
    if r["ok"]:
        print("következő: commit a fő repóban, aztán registry-PR (workdir: <fő repó>/%s) és a boxon "
              "sparse-checkout: csak a gyökér-CLAUDE.md és ez a mappa" % r["agent"])
    return 0 if r["ok"] else 1
