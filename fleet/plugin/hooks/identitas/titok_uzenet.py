"""A titok-kapu üzenetei (titok_kapu.py): a tiltás oka, a szabály és a találat, és a kiút.

    deny(reason)    PreToolUse deny; a `reason` a szabály és a találat („kulcsfájl-név: .env")
    warn(msgs)      figyelmeztetés: csak `additionalContext`, engedélyt NEM ad

12-17: a régi zárómondat („Ne keress kerülőutat") a jogos, szűkebb parancsot is tiltottnak
mutatta. Most kettéválik: a titkot megkerülni tilos (maszkolás, másolás, symlink, értelmező,
összefűzés), egy szűkebb parancs viszont, ami a titkot nem érinti, szabad és várt.
"""
import re

HELP = ("Nevet és helyet a `fleet secrets scan --agent <ágens>` ad (értéket soha); kulcsot átvinni csak "
        "tételes tulajdonosi jóváhagyással lehet: `fleet secrets approve` + `fleet secrets move`. Amit egy "
        "másik ágens kulcsával kell tenni, azt tőle kérd: `fleet ask <fogadó>`.")
NO_BYPASS = (" Ugyanezt a titkot más úton elérni TILOS (maszkolás, másolás, symlink, értelmező, összefűzés): "
             "a maszkolt kiírás is kiírás.")
NARROW = (" Ha a munkádhoz nem kell a titok, egy SZŰKEBB parancs, ami nem érinti (konkrét fájl, kizárás, "
          "másik mappa), szabad: az nem kerülőút.")

#: Heurisztikus (név- vagy mappa-alapú) tiltás: lehet téves. A téves tiltás kerülőútra tanít
#: (11-07: egy ágens string-összefűzéssel vágta ketté a mezőnevet) — ezért itt bejelentést kérünk.
SUSPECT = ("gyanús", "a mappában", "túl nagy mappa", "a kódban", "a mintában", "a szűrőben", "(glob)",
           "nem elemezhető", "leltárban (mappa")
REPORT = (" Ha ez TÉVES (a fájl/mappa nem titok): NE kerüld meg (összefűzés, másolás, más eszköz) — jelentsd "
          "a tulajdonosnak a pontos parancssal, hogy a kapu javuljon. Egy nem titkos fájl a leltárban "
          "`nem-titok` jelölést kaphat (PR-ral, emberi átnézéssel; átírása után újra `fleet secrets scan`).")

#: Az átirat-tiltás SZÁNDÉKOS (11-09): a ~/.claude*/projects/*.jsonl a session teljes szövege,
#: benne minden kiolvasott kulcs és más ágensek beszélgetése — a saját is. Az ok mellé a kiút kell.
TRANSCRIPT = (" Az átirat (~/.claude*/projects/**/*.jsonl, a saját sessioné is) szándékosan zárt: a teljes "
              "beszélgetést tartalmazza, benne minden valaha kiolvasott kulcsot. Amit a korábbi munkából "
              "keresel, azt itt találod: a session memóriája (~/.claude*/projects/<projekt>/memory/*.md), a "
              "motor naplója (<repó>/data/logs/anytime-tick.log), a repó docs/ és git log-ja.")

#: A híd eseménynaplója: a 👍 / válasz igazolására a szűrt olvasó való (szöveg és kulcs nélkül).
EVENTS = re.compile(r"events-[^\s:]*\.jsonl|telegram-inbox")
EVENTS_HELP = (" Egy Telegram-esemény (reakció, válasz, feladó, időpont) igazolásához a szűrt olvasót "
               "használd: `node ~/.config/<ágens>/sub-etha/delivery.mjs --events --chat <id> --since "
               "<ISO-idő>` — üzenetszöveget és kulcsot nem ír ki.")

VARIABLE = (" A kulcsot változóba tenni és a parancsnak átadni szabad (`T=$(…) parancs`, "
            "`curl -H \"Authorization: Bearer $T\"`); kiírni, fájlba vagy here-stringbe tenni nem.")


ENV_NAMES = (" A változók NEVE szabad: `awk 'BEGIN{for (k in ENVIRON) print k}'`; hogy egy be van-e állítva: "
             "`env | grep -q '^NÉV='`.")


def deny(reason):
    """`reason`: a szabály és a találat. A kiút a találat fajtája szerint."""
    hint = REPORT if any(s in reason for s in SUSPECT) else ""
    hint += TRANSCRIPT if "átirat" in reason else ""
    hint += EVENTS_HELP if EVENTS.search(reason) else ""
    hint += VARIABLE if "változó" in reason else ""
    hint += ENV_NAMES if reason.startswith("környezet kiírása") else ""
    text = "Titok-kapu: ez a hívás titkot nyitna meg. Szabály és találat: %s. %s%s%s%s" % (
        reason, HELP, NO_BYPASS, NARROW, hint)
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": text}}


def warn(msgs):
    if not msgs:
        return None
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                   "additionalContext": "Titok-kapu figyelmeztetés: " + " ".join(msgs)}}
